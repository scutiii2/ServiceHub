"""ServiceHub: one admin page that lists registered model/tool services and shows each admin UI in an iframe.

Registry and admin credentials live in SQLite. Health = GET <url>/health. /s/<id>/... reverse-proxies to the service
so the browser only talks to the hub (one port, no mixed content, no frame-header problems).
"""
import asyncio
import os
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.background import BackgroundTask

if __package__:
    from .docker_control import PORT, DockerControl
    from .monitor import Monitor, tone_of
    from .state import State, valid_password
else:
    from docker_control import PORT, DockerControl
    from monitor import Monitor, tone_of
    from state import State, valid_password

DATA_FILE = Path(os.environ.get("HUB_DATA", "data/services.json"))
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
DOCKER_HOST = os.environ.get("HUB_DOCKER_HOST", "host.docker.internal")  # how this container reaches ports published on the host
PROBE_TIMEOUT = 3.0
HEALTH_TIMEOUT = 6.0  # MiniCPM /health takes ~2 s while Ollama is down
PROXY_TIMEOUT = 600.0  # image builds and large files answer late
HOP = {"connection", "keep-alive", "transfer-encoding", "te", "upgrade", "proxy-authorization",
       "proxy-authenticate", "trailers", "host", "content-length"}


class ServiceIn(BaseModel):
    name: str
    url: str  # base URL of the service, e.g. http://192.168.1.10:29202
    admin_path: str = "/admin/"
    direct: bool = False  # True = iframe straight to the URL instead of through the hub proxy
    open_url: str = ""  # address the BROWSER uses (new tab, direct frame); empty = same as url. The hub probes `url` from its container.
    new_tab: bool = False  # True = never frame it: the page only gets an "Open in new tab" link (for pages that refuse framing)

    @field_validator("url", "open_url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        parts = urlsplit(v)
        if v and (parts.scheme not in ("http", "https") or not parts.netloc):
            raise ValueError("url must be http(s)://host[:port]")
        return v

    @field_validator("admin_path")
    @classmethod
    def _path(cls, v: str) -> str:
        return "/" + v.strip().lstrip("/")

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name required")
        return v


def service_port(svc: dict) -> int:
    parts = urlsplit(svc["url"])
    return parts.port or (443 if parts.scheme == "https" else 80)


class Registry:
    """Transactional service registry, imported once from the old JSON path."""

    def __init__(self, path: Path):
        self.state = State(path)

    def load(self) -> list[dict]:
        return self.state.services()

    async def add(self, svc: ServiceIn) -> dict:
        item = {"id": uuid.uuid4().hex[:8], **svc.model_dump()}
        await asyncio.to_thread(self.state.update_services, lambda items: items.append(item))
        return item

    async def update(self, sid: str, svc: ServiceIn) -> dict:
        item = {"id": sid, **svc.model_dump()}

        def change(items):
            for index, old in enumerate(items):
                if old["id"] == sid:
                    items[index] = item
                    return
            raise HTTPException(404, "unknown service")

        await asyncio.to_thread(self.state.update_services, change)
        return item

    async def remove(self, sid: str) -> None:
        def change(items):
            for index, item in enumerate(items):
                if item["id"] == sid:
                    del items[index]
                    return
            raise HTTPException(404, "unknown service")

        await asyncio.to_thread(self.state.update_services, change)

    def get(self, sid: str) -> dict:
        for item in self.load():
            if item["id"] == sid:
                return item
        raise HTTPException(404, "unknown service")


class SetupIn(BaseModel):
    code: str
    password: str


class AlertsIn(BaseModel):
    link: str | None = None  # None keeps the saved address, "" turns alerts off
    minutes: int = Field(5, ge=1, le=1440)
    degraded: bool = False

    @field_validator("link")
    @classmethod
    def _link(cls, v: str | None) -> str | None:
        v = v and v.strip()
        if v and (urlsplit(v).scheme not in ("http", "https") or not urlsplit(v).netloc):
            raise ValueError("Enter an address that starts with http:// or https://.")
        return v


def create_app(registry: Registry | None = None, client: httpx.AsyncClient | None = None,
               control: DockerControl | None = None, watch: bool = True) -> FastAPI:
    reg = registry or Registry(DATA_FILE)
    state = reg.state
    ctl = control or DockerControl()
    http = client or httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=HEALTH_TIMEOUT), follow_redirects=False)
    password_gate = asyncio.Lock()

    async def look() -> list[dict]:
        """Every service with its health and its containers."""
        items = await asyncio.to_thread(reg.load)
        rows, infos = await asyncio.gather(
            asyncio.gather(*(health(s) for s in items)),
            ctl.infos(sorted({service_port(s) for s in items})),
        )
        none = {"kind": None, "state": None, "members": [], "project": None, "containers": []}
        return [{**r, **infos.get(service_port(r), none)} for r in rows]

    monitor = Monitor(state, look, ctl.sample, http)

    async def check_password(request: Request) -> None:
        if password_gate.locked():
            raise HTTPException(429, "Another password check is running. Try again.")
        async with password_gate:
            if await asyncio.to_thread(state.needs_setup):
                raise HTTPException(403, "Set up the admin password first.")
            if not await asyncio.to_thread(state.check_password, request.headers.get("x-hub-password", "")):
                await asyncio.sleep(1)
                raise HTTPException(401, "wrong password")

    @asynccontextmanager
    async def lifespan(_app):
        await asyncio.to_thread(state.initialize)
        if code := await asyncio.to_thread(state.issue_code):
            print(f"ServiceHub setup code: {code}", flush=True)
        watching = asyncio.create_task(monitor.run()) if watch else None
        try:
            yield
        finally:
            if watching:
                watching.cancel()
                await asyncio.gather(watching, return_exceptions=True)
            if client is None:
                await http.aclose()

    app = FastAPI(title="ServiceHub", docs_url=None, redoc_url=None, lifespan=lifespan)

    async def health(svc: dict) -> dict:
        try:
            r = await http.get(svc["url"] + "/health", timeout=HEALTH_TIMEOUT)
            return {**svc, "up": r.status_code < 500}
        except httpx.HTTPError:
            return {**svc, "up": False}

    @app.get("/api/services")
    async def list_services():
        rows, known = await asyncio.gather(look(), asyncio.to_thread(state.current))

        def since(row: dict) -> int | None:
            last = known.get(row["id"])
            return last["since"] if last and last["seen"] and last["tone"] == tone_of(row) else None  # the monitor may not know a new state yet

        return [{**r, "since": since(r)} for r in rows]

    @app.get("/api/history")
    async def history():
        return await asyncio.to_thread(state.history)

    @app.get("/api/services/{sid}/logs")
    async def logs(sid: str, container: str, request: Request, lines: int = Query(300, ge=1, le=2000)):
        await check_password(request)
        return {"text": await ctl.logs(service_port(await asyncio.to_thread(reg.get, sid)), container, lines)}

    @app.get("/api/alerts")
    async def alerts():
        """The address stays here: it can hold a token, and this route is open."""
        saved = await asyncio.to_thread(state.alerts)
        return {"on": bool(saved["link"]), "minutes": saved["minutes"], "degraded": saved["degraded"]}

    @app.put("/api/alerts", status_code=204)
    async def save_alerts(data: AlertsIn, request: Request):
        await check_password(request)
        saved = await asyncio.to_thread(state.alerts)
        link = saved["link"] if data.link is None else data.link
        if link and not await monitor.send(link, "ServiceHub alerts are on."):
            raise HTTPException(502, "The test message did not arrive. Nothing was saved.")
        await asyncio.to_thread(state.save_alerts, {"link": link, "minutes": data.minutes, "degraded": data.degraded})

    @app.get("/api/discover")
    async def discover():
        """Containers on this Docker host that publish a port, with a /health probe, ready to add."""
        found = await ctl.discover()
        have = {service_port(x) for x in await asyncio.to_thread(reg.load)}

        async def probe(c: dict) -> dict:
            url = f"http://{DOCKER_HOST}:{c['port']}"
            healthy = False
            if c["state"] == "running":
                try:
                    healthy = (await http.get(url + "/health", timeout=PROBE_TIMEOUT)).status_code == 200
                except httpx.HTTPError:
                    pass
            return {**c, "url": url, "healthy": healthy, "added": c["port"] in have}

        rows = await asyncio.gather(*(probe(c) for c in found))
        return sorted(rows, key=lambda r: (r["added"], not r["healthy"], r["name"]))

    @app.get("/api/config")
    async def config():
        return {"control_enabled": not await asyncio.to_thread(state.needs_setup)}

    @app.post("/api/setup", status_code=204)
    async def setup(data: SetupIn):
        if not valid_password(data.password):
            raise HTTPException(422, "Use 12–128 printable ASCII characters without spaces.")
        if len(data.code) != 32:
            raise HTTPException(401, "Invalid or expired setup code.")
        if password_gate.locked():
            raise HTTPException(429, "Another password check is running. Try again.")
        async with password_gate:
            if not await asyncio.to_thread(state.setup, data.code, data.password):
                raise HTTPException(401, "Invalid or expired setup code.")

    @app.post("/api/services/{sid}/{action}")
    async def control_service(sid: str, action: str, request: Request):
        if action not in DockerControl.ACTIONS:
            raise HTTPException(404, "unknown action")
        await check_password(request)
        svc = await asyncio.to_thread(reg.get, sid)
        info = await ctl.act(service_port(svc), action)
        done = {"start": "started", "stop": "stopped", "restart": "restarted"}[action]
        await asyncio.to_thread(state.add_event, sid, "fail" if action == "stop" else "ok", f"{svc['name']} {done} from the hub")
        return info

    @app.post("/api/services", status_code=201)
    async def add_service(svc: ServiceIn):
        return await reg.add(svc)

    @app.put("/api/services/{sid}")
    async def edit_service(sid: str, svc: ServiceIn):
        return await reg.update(sid, svc)

    @app.delete("/api/services/{sid}", status_code=204)
    async def delete_service(sid: str):
        await reg.remove(sid)
        await asyncio.to_thread(state.forget, sid)

    @app.get("/health")
    @app.get("/healthz", include_in_schema=False)
    async def healthz():
        return {"ok": True}

    @app.api_route("/s/{sid}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
    async def proxy(sid: str, path: str, request: Request):
        base = (await asyncio.to_thread(reg.get, sid))["url"]
        target = f"{base}/{path}"
        if request.url.query:
            target += "?" + request.url.query
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP | {"origin", "referer", "x-hub-password"}}
        try:
            up = await http.send(
                http.build_request(request.method, target, headers=headers, content=request.stream(),
                                   timeout=httpx.Timeout(PROXY_TIMEOUT, connect=HEALTH_TIMEOUT)),
                stream=True,
            )
        except httpx.HTTPError as e:
            raise HTTPException(502, f"service unreachable: {e.__class__.__name__}")
        out = {k: v for k, v in up.headers.items() if k.lower() not in HOP | {"x-frame-options"}}
        loc = out.get("location")
        if loc and loc.startswith(base):  # keep redirects inside the proxy
            out["location"] = f"/s/{sid}" + loc[len(base):]
        elif loc and loc.startswith("/") and not re.match(r"^/s/", loc):
            out["location"] = f"/s/{sid}{loc}"
        return StreamingResponse(up.aiter_raw(), status_code=up.status_code, headers=out,
                                 background=BackgroundTask(up.aclose))

    @app.get("/")
    async def index():
        return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/setup")
    async def setup_page():
        return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-store",
                            "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"})

    app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets", check_dir=False))
    return app


async def reset_password() -> None:
    state = State(DATA_FILE)
    await asyncio.to_thread(state.initialize)
    code = await asyncio.to_thread(state.issue_code, reset=True)
    print(f"ServiceHub setup code: {code}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("command", nargs="?", choices=("reset-password",))
    if parser.parse_args().command == "reset-password":
        asyncio.run(reset_password())
    else:
        uvicorn.run(create_app(), host="0.0.0.0", port=PORT)
