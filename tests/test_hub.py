import re

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Response

from app import PORT, DockerControl, Registry, create_app
from monitor import tone_of

PASSWORD = "hub-admin-pass"

# Fake upstream service: /health, /admin/ (html), /echo (POST body), redirect.
upstream = FastAPI()


@upstream.get("/health")
async def _h():
    return {"ok": True}


@upstream.get("/admin/")
async def _a():
    return Response("<h1>admin</h1>", media_type="text/html", headers={"X-Frame-Options": "DENY"})


@upstream.post("/echo")
async def _e(body: dict):
    return body


@upstream.get("/go")
async def _g():
    return Response(status_code=302, headers={"location": "/admin/"})


class FakeControl(DockerControl):
    """In-memory containers keyed by published port: no Docker needed."""

    def __init__(self):
        self.state = {1: ("compose", "running")}

    def _info(self, port):
        kind, state = self.state.get(port, ("missing", "missing"))
        return {"kind": kind, "state": state, "members": ["web"] if kind != "missing" else [],
                "project": "proj" if kind == "compose" else None}

    async def discover(self):
        return [{"name": "proj", "port": 1, **self._info(1)}, {"name": "solo", "port": 7, "kind": "container",
                "state": "exited", "members": ["solo"], "project": None}]

    async def infos(self, ports):
        return {p: self._info(p) for p in ports}

    async def logs(self, port, name, lines):
        return f"{port} {name} {lines}"

    async def act(self, port, action):
        if port not in self.state:
            raise HTTPException(404, "missing")
        self.state[port] = (self.state[port][0], {"start": "running", "stop": "exited", "restart": "running"}[action])
        return self._info(port)


@upstream.post("/alerts-topic")
async def _t():
    return {}


@pytest.fixture
async def hub(tmp_path):
    # One client routed to the fake upstream in-process; the hub uses it for health and proxying.
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=upstream))
    registry = Registry(tmp_path / "s.json")
    app = create_app(registry, client, FakeControl(), watch=False)
    async with app.router.lifespan_context(app):
        state = registry.state
        assert state.setup(state.issue_code(), PASSWORD)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://hub") as c:
            yield c


async def test_register_health_proxy(hub):
    r = await hub.post("/api/services", json={"name": "Up", "url": "http://svc:1/"})
    assert r.status_code == 201
    sid = r.json()["id"]
    await hub.post("/api/services", json={"name": "Down", "url": "http://svc:1"})

    r = await hub.get("/api/services")
    assert [s["up"] for s in r.json()] == [True, True]  # fake upstream answers every host

    r = await hub.get(f"/s/{sid}/admin/")
    assert r.text == "<h1>admin</h1>" and "x-frame-options" not in r.headers

    r = await hub.post(f"/s/{sid}/echo", json={"a": 1})
    assert r.json() == {"a": 1}

    r = await hub.get(f"/s/{sid}/go")
    assert r.headers["location"] == f"/s/{sid}/admin/"


async def test_a_slow_service_gets_more_time_than_a_health_check(tmp_path):
    limits = {}

    async def answer(request):
        limits[request.url.path] = request.extensions["timeout"]
        return httpx.Response(200, stream=httpx.ByteStream(b"{}"))

    registry = Registry(tmp_path / "services.json")
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
        app = create_app(registry, client, FakeControl(), watch=False)
        async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://hub") as hub:
            sid = (await hub.post("/api/services", json={"name": "Slow", "url": "http://slow"})).json()["id"]
            assert (await hub.post(f"/s/{sid}/build")).status_code == 200
    assert limits["/build"]["read"] == 600
    assert limits["/build"]["connect"] < 10


async def test_validation_and_delete(hub):
    assert (await hub.post("/api/services", json={"name": "x", "url": "ftp://x"})).status_code == 422
    sid = (await hub.post("/api/services", json={"name": "x", "url": "http://x:1"})).json()["id"]
    assert (await hub.delete(f"/api/services/{sid}")).status_code == 204
    assert (await hub.delete(f"/api/services/{sid}")).status_code == 404
    assert (await hub.get(f"/s/{sid}/admin/")).status_code == 404


PW = {"X-Hub-Password": PASSWORD}


async def test_container_control_needs_password(hub):
    sid = (await hub.post("/api/services", json={"name": "c", "url": "http://x:1"})).json()["id"]
    other = (await hub.post("/api/services", json={"name": "p", "url": "http://x:2"})).json()["id"]  # no container
    rows = (await hub.get("/api/services")).json()  # listing, opening and adding need no password
    assert [(r["kind"], r["state"]) for r in rows] == [("compose", "running"), ("missing", "missing")]

    assert (await hub.post(f"/api/services/{sid}/stop")).status_code == 401
    assert (await hub.post(f"/api/services/{sid}/stop", headers={"X-Hub-Password": "bad"})).status_code == 401
    assert (await hub.get("/api/services")).json()[0]["state"] == "running"

    assert (await hub.post(f"/api/services/{sid}/stop", headers=PW)).json()["state"] == "exited"
    assert (await hub.post(f"/api/services/{sid}/restart", headers=PW)).json()["state"] == "running"
    assert (await hub.post(f"/api/services/{sid}/explode", headers=PW)).status_code == 404
    assert (await hub.post(f"/api/services/{other}/start", headers=PW)).status_code == 404


async def test_control_is_closed_until_the_setup_code_is_used(tmp_path, capsys):
    app = create_app(Registry(tmp_path / "s.json"), httpx.AsyncClient(), FakeControl(), watch=False)
    async with app.router.lifespan_context(app):
        code = capsys.readouterr().out.split("setup code: ")[1].split()[0]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://hub") as c:
            sid = (await c.post("/api/services", json={"name": "c", "url": "http://x:1"})).json()["id"]
            assert (await c.get("/api/config")).json() == {"control_enabled": False}
            assert (await c.post(f"/api/services/{sid}/stop", headers=PW)).status_code == 403

            assert (await c.post("/api/setup", json={"code": "x" * len(code), "password": PASSWORD})).status_code == 401
            assert (await c.post("/api/setup", json={"code": code, "password": "short"})).status_code == 422
            assert (await c.post("/api/setup", json={"code": code, "password": PASSWORD})).status_code == 204
            assert (await c.post("/api/setup", json={"code": code, "password": "another-pass-1"})).status_code == 401
            assert (await c.post(f"/api/services/{sid}/stop", headers=PW)).json()["state"] == "exited"
    assert PASSWORD.encode() not in (tmp_path / "s.json.sqlite3").read_bytes()


def test_old_json_registry_is_imported_once_and_reset_clears_the_password(tmp_path):
    old = tmp_path / "s.json"
    old.write_text('[{"id": "a", "name": "n", "url": "http://x:1"}]', "utf-8")
    state = Registry(old).state
    state.initialize()
    assert [s["id"] for s in state.services()] == ["a"]

    old.write_text("[]", "utf-8")
    state.initialize()
    assert [s["id"] for s in state.services()] == ["a"]

    assert state.setup(state.issue_code(), PASSWORD)
    assert state.check_password(PASSWORD) and state.issue_code() is None
    assert state.issue_code(reset=True)
    assert state.needs_setup() and not state.check_password(PASSWORD)


class FakeContainer:
    def __init__(self, name, ports=(), project=None, status="running"):
        self.name, self.status = name, status
        self.labels = {DockerControl.PROJECT: project} if project else {}
        self.attrs = {"HostConfig": {"PortBindings": {f"{p}/tcp": [{"HostIp": "", "HostPort": str(p)}] for p in ports}}}


def test_match_finds_container_or_compose_by_published_port():
    lb = FakeContainer("svc_lb", [29200], "svc")
    api = FakeContainer("svc_api_1", project="svc")
    ollama = FakeContainer("svc_ollama", project="svc", status="exited")
    solo = FakeContainer("solo", [29300])
    allc = [lb, api, ollama, solo, FakeContainer("other", [29400], "other")]

    kind, members = DockerControl._match(allc, 29200)
    assert kind == "compose" and {c.name for c in members} == {"svc_lb", "svc_api_1", "svc_ollama"}
    assert DockerControl._info(kind, members)["state"] == "partial"
    assert DockerControl._match(allc, 29300) == ("container", [solo])
    assert DockerControl._match(allc, 1) == ("missing", [])


async def test_edit_service(hub):
    sid = (await hub.post("/api/services", json={"name": "a", "url": "http://x:1"})).json()["id"]
    r = await hub.put(f"/api/services/{sid}", json={"name": "b", "url": "http://y:2/", "admin_path": "ui", "direct": True})
    assert r.json() == {"id": sid, "name": "b", "url": "http://y:2", "admin_path": "/ui", "direct": True, "new_tab": False, "open_url": ""}
    assert (await hub.get("/api/services")).json()[0]["name"] == "b"
    assert (await hub.put(f"/api/services/{sid}", json={"name": "b", "url": "nope"})).status_code == 422
    assert (await hub.put("/api/services/missing", json={"name": "b", "url": "http://y:2"})).status_code == 404


async def test_a_service_can_open_in_a_new_tab_instead_of_the_frame(hub):
    # Pages that refuse to be framed (frame-ancestors 'none') are linked, not embedded.
    made = (await hub.post("/api/services", json={"name": "a", "url": "http://x:1", "new_tab": True})).json()
    assert made["new_tab"] is True
    assert next(s for s in (await hub.get("/api/services")).json() if s["id"] == made["id"])["new_tab"] is True
    plain = (await hub.post("/api/services", json={"name": "b", "url": "http://x:2"})).json()
    assert plain["new_tab"] is False


async def test_open_url_is_the_address_the_browser_uses(hub):
    # The hub probes `url` from its container; the browser may only reach another name for the same service.
    made = (await hub.post("/api/services", json={"name": "a", "url": "http://host.docker.internal:1", "open_url": "http://box.local:1/"})).json()
    assert made["url"] == "http://host.docker.internal:1" and made["open_url"] == "http://box.local:1"
    assert (await hub.post("/api/services", json={"name": "b", "url": "http://x:1"})).json()["open_url"] == ""
    assert (await hub.post("/api/services", json={"name": "c", "url": "http://x:1", "open_url": "nope"})).status_code == 422


async def test_discover_lists_unadded_first_and_marks_added(hub):
    rows = (await hub.get("/api/discover")).json()
    assert [(r["name"], r["added"], r["healthy"], r["url"]) for r in rows] == [
        ("proj", False, True, "http://host.docker.internal:1"), ("solo", False, False, "http://host.docker.internal:7")]
    await hub.post("/api/services", json={"name": "proj", "url": "http://host.docker.internal:1"})
    rows = (await hub.get("/api/discover")).json()
    assert [(r["name"], r["added"]) for r in rows] == [("solo", False), ("proj", True)]


def test_candidates_group_compose_and_skip_loopback_and_hub_port():
    lb = FakeContainer("svc_lb", [29200], "svc")
    api = FakeContainer("svc_api_1", project="svc")
    solo = FakeContainer("solo", [29300])
    local = FakeContainer("localonly", [5432])
    local.attrs["HostConfig"]["PortBindings"]["5432/tcp"][0]["HostIp"] = "127.0.0.1"
    hub_self = FakeContainer("servicehub", [PORT])
    got = DockerControl._candidates([lb, api, solo, local, hub_self])
    assert sorted((c["name"], c["port"], c["kind"]) for c in got) == [("solo", 29300, "container"), ("svc", 29200, "compose")]


async def test_pages_come_with_their_files_and_setup_refuses_frames(hub):
    page = await hub.get("/")
    assert page.headers["cache-control"] == "no-cache"  # a new version names new asset files
    script = re.search(r'src="\./(assets/[^"]+\.js)"', page.text)[1]
    assert (await hub.get("/" + script)).status_code == 200
    setup = await hub.get("/setup")
    assert setup.text == page.text and setup.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in setup.headers["content-security-policy"]


async def test_logs_need_the_password(hub):
    sid = (await hub.post("/api/services", json={"name": "c", "url": "http://x:1"})).json()["id"]
    assert (await hub.get(f"/api/services/{sid}/logs?container=web")).status_code == 401
    assert (await hub.get(f"/api/services/{sid}/logs?container=web&lines=5", headers=PW)).json() == {"text": "1 web 5"}
    assert (await hub.get(f"/api/services/{sid}/logs?container=web&lines=0", headers=PW)).status_code == 422


async def test_alert_address_is_tested_kept_secret_and_needs_the_password(hub, tmp_path):
    link = "http://ntfy.local/alerts-topic"
    assert (await hub.put("/api/alerts", json={"link": link})).status_code == 401
    assert (await hub.put("/api/alerts", json={"link": "ftp://x"}, headers=PW)).status_code == 422
    assert (await hub.put("/api/alerts", json={"link": "http://ntfy.local/missing"}, headers=PW)).status_code == 502
    assert (await hub.get("/api/alerts")).json() == {"on": False, "minutes": 5, "degraded": False}

    assert (await hub.put("/api/alerts", json={"link": link, "minutes": 9}, headers=PW)).status_code == 204
    assert (await hub.put("/api/alerts", json={"degraded": True}, headers=PW)).status_code == 204  # keeps the address
    assert (await hub.get("/api/alerts")).json() == {"on": True, "minutes": 5, "degraded": True}
    assert b"alerts-topic" not in (tmp_path / "s.json.sqlite3").read_bytes()

    assert (await hub.put("/api/alerts", json={"link": ""}, headers=PW)).status_code == 204
    assert (await hub.get("/api/alerts")).json()["on"] is False


async def test_a_service_shows_its_start_time_only_when_the_hub_saw_it(hub, tmp_path):
    sid = (await hub.post("/api/services", json={"name": "d", "url": "http://x:1"})).json()["id"]
    state = Registry(tmp_path / "s.json").state
    tone = tone_of((await hub.get("/api/services")).json()[0])
    for text, since in (("", None), ("d changed", 500)):
        state.record({sid: tone}, [(sid, tone, text)], 500)
        assert (await hub.get("/api/services")).json()[0]["since"] == since
