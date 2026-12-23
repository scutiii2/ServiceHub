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
from docker.errors import DockerException
import docker
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator
from starlette.background import BackgroundTask

if __package__:
    from .state import State, valid_password
else:
    from state import State, valid_password

DATA_FILE = Path(os.environ.get("HUB_DATA", "data/services.json"))
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
PORT = int(os.environ.get("HUB_PORT", "29880"))
DOCKER_HOST = os.environ.get("HUB_DOCKER_HOST", "host.docker.internal")  # how this container reaches ports published on the host
PROBE_TIMEOUT = 3.0
HEALTH_TIMEOUT = 6.0  # MiniCPM /health takes ~2 s while Ollama is down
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


class DockerControl:
    """Start/stop/restart containers through the mounted Docker socket, like Citadel's server_manager.

    Nothing is configured per service: the container is found from the service URL's port, i.e. the
    container that publishes that host port. If it belongs to a compose project, the whole project is
    the target (replicas and their load balancer move together). Ports are unique per service in this
    workspace, so a port identifies one service; a service on another machine reusing a local port would
    be matched wrongly. The SDK is blocking, so every call runs in a worker thread.
    """

    ACTIONS = ("start", "stop", "restart")
    PROJECT = "com.docker.compose.project"

    def _client(self) -> docker.DockerClient:
        try:
            return docker.from_env()
        except DockerException as e:
            raise HTTPException(503, f"Docker unreachable (mount /var/run/docker.sock): {e}")

    @classmethod
    def _match(cls, allc: list, port: int) -> tuple[str, list]:
        """('container', [c]) for the container publishing `port`, ('compose', project members) if it has one."""
        hit = [c for c in allc
               if any(b.get("HostPort") == str(port) for bs in (c.attrs["HostConfig"].get("PortBindings") or {}).values()
                      for b in bs or [])]
        if not hit:
            return "missing", []
        project = hit[0].labels.get(cls.PROJECT)
        if project:
            return "compose", [c for c in allc if c.labels.get(cls.PROJECT) == project]
        return "container", hit[:1]

    @staticmethod
    def _info(kind: str, containers: list) -> dict:
        states = {c.status for c in containers}
        state = "missing" if not states else states.pop() if len(states) == 1 else "partial"
        project = containers[0].labels.get(DockerControl.PROJECT) if kind == "compose" else None
        return {"kind": kind, "state": state, "members": sorted(c.name for c in containers), "project": project}

    def _infos(self, ports: list[int]) -> dict[int, dict]:
        try:
            allc = self._client().containers.list(all=True)  # one Docker call serves every service
            return {p: self._info(*self._match(allc, p)) for p in ports}
        except (HTTPException, DockerException):
            return {p: {"kind": "unknown", "state": "unknown", "members": [], "project": None} for p in ports}

    @classmethod
    def _candidates(cls, allc: list) -> list[dict]:
        """One entry per (compose project or container, published host port) that the host's network can reach."""
        seen: dict[tuple, dict] = {}
        for c in allc:
            project = c.labels.get(cls.PROJECT)
            for bindings in (c.attrs["HostConfig"].get("PortBindings") or {}).values():
                for b in bindings or []:
                    port = int(b["HostPort"]) if b.get("HostPort", "").isdigit() else 0
                    if not port or port == PORT or b.get("HostIp", "") not in ("", "0.0.0.0", "::"):
                        continue  # loopback-only or unpublished ports are not reachable from another container
                    key = (project or c.name, port)
                    if key not in seen:
                        kind, members = cls._match(allc, port)
                        seen[key] = {"name": project or c.name, "port": port, **cls._info(kind, members)}
        return list(seen.values())

    def _discover(self) -> list[dict]:
        return self._candidates(self._client().containers.list(all=True))

    async def discover(self) -> list[dict]:
        try:
            return await asyncio.to_thread(self._discover)
        except DockerException as e:
            raise HTTPException(503, f"Docker unreachable: {e}")

    def _act(self, port: int, action: str) -> dict:
        client = self._client()
        try:
            kind, containers = self._match(client.containers.list(all=True), port)
            if not containers:
                raise HTTPException(404, f"no Docker container publishes port {port}")
            for c in containers:
                getattr(c, action)()
                c.reload()
        except DockerException as e:
            raise HTTPException(502, f"docker {action} failed: {e}")
        return self._info(kind, containers)

    async def infos(self, ports: list[int]) -> dict[int, dict]:
        return await asyncio.to_thread(self._infos, ports) if ports else {}

    async def act(self, port: int, action: str) -> dict:
        return await asyncio.to_thread(self._act, port, action)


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


def create_app(registry: Registry | None = None, client: httpx.AsyncClient | None = None,
               control: DockerControl | None = None) -> FastAPI:
    reg = registry or Registry(DATA_FILE)
    state = reg.state
    ctl = control or DockerControl()
    http = client or httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=HEALTH_TIMEOUT), follow_redirects=False)
    password_gate = asyncio.Lock()

    @asynccontextmanager
    async def lifespan(_app):
        await asyncio.to_thread(state.initialize)
        if code := await asyncio.to_thread(state.issue_code):
            print(f"ServiceHub setup code: {code}", flush=True)
        try:
            yield
        finally:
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
        items = await asyncio.to_thread(reg.load)
        rows, infos = await asyncio.gather(
            asyncio.gather(*(health(s) for s in items)),
            ctl.infos(sorted({service_port(s) for s in items})),
        )
        none = {"kind": None, "state": None, "members": [], "project": None}
        return [{**r, **infos.get(service_port(r), none)} for r in rows]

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
        if password_gate.locked():
            raise HTTPException(429, "Another password check is running. Try again.")
        async with password_gate:
            if await asyncio.to_thread(state.needs_setup):
                raise HTTPException(403, "Set up the admin password first.")
            if not await asyncio.to_thread(state.check_password, request.headers.get("x-hub-password", "")):
                await asyncio.sleep(1)
                raise HTTPException(401, "wrong password")
        return await ctl.act(service_port(await asyncio.to_thread(reg.get, sid)), action)

    @app.post("/api/services", status_code=201)
    async def add_service(svc: ServiceIn):
        return await reg.add(svc)

    @app.put("/api/services/{sid}")
    async def edit_service(sid: str, svc: ServiceIn):
        return await reg.update(sid, svc)

    @app.delete("/api/services/{sid}", status_code=204)
    async def delete_service(sid: str):
        await reg.remove(sid)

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
                http.build_request(request.method, target, headers=headers, content=request.stream()),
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
