import httpx
import pytest
from fastapi import HTTPException

from docker_control import DockerControl
from monitor import Monitor
from state import SLOT, State

T = SLOT * 1000


class World:
    """A hub without a server: one service whose state the test sets, and the messages it sent."""

    def __init__(self, path):
        self.up, self.docker, self.sent, self.reachable = True, "running", [], True
        self.state = State(path / "s.json")
        self.state.initialize()
        http = httpx.AsyncClient(transport=httpx.MockTransport(self.receive))
        self.monitor = Monitor(self.state, self.look, self.sample, http)

    def receive(self, request):
        if not self.reachable:
            raise httpx.ConnectError("down")
        self.sent.append(request.content.decode())
        return httpx.Response(200)

    async def look(self):
        return [{"id": "a", "name": "Bard", "up": self.up, "kind": "compose", "state": self.docker}]

    async def sample(self):
        pass


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


async def test_a_change_counts_when_two_checks_in_a_row_see_it(world):
    await world.monitor.check(T)
    world.up = False
    await world.monitor.check(T + 30)
    world.up = True
    await world.monitor.check(T + 60)
    assert world.state.history(T)["events"] == []  # one missed check is no event

    world.up = False
    await world.monitor.check(T + 90)
    await world.monitor.check(T + 120)
    world.up, world.docker = True, "partial"
    await world.monitor.check(T + 150)
    await world.monitor.check(T + 180)
    assert [(e["tone"], e["at"]) for e in world.state.history(T)["events"]] == [("part", T + 180), ("fail", T + 120)]
    assert world.state.current()["a"]["since"] == T + 180


async def test_the_start_of_a_state_is_known_only_when_the_hub_saw_it(world):
    with world.state.connect(write=True) as db:  # a database from before the column
        db.execute("ALTER TABLE current DROP COLUMN seen")
        db.execute("INSERT INTO current (service, tone, since) VALUES ('a', 'fail', ?)", (T - 60,))
    world.state.initialize()
    world.state.initialize()
    assert world.state.current()["a"]["seen"] is False
    for step in (0, 30):
        await world.monitor.check(T + step)
    assert world.state.current()["a"] == {"tone": "ok", "since": T + 30, "alerted": False, "seen": True}


async def test_history_keeps_a_day_and_leaves_gaps_empty(world):
    await world.monitor.check(T)
    world.up = False
    await world.monitor.check(T + 2 * SLOT)
    seen = world.state.history(T + 2 * SLOT)
    assert seen["services"]["a"]["day"][-3:] == ["ok", None, "fail"] and len(seen["services"]["a"]["day"]) == 48
    assert seen["services"]["a"]["uptime"] == 50.0

    await world.monitor.check(T + 100 * SLOT)
    assert world.state.history(T + 100 * SLOT)["services"]["a"]["day"] == [None] * 47 + ["fail"]

    world.state.forget("a")
    assert world.state.history(T + 100 * SLOT)["services"] == {}


async def test_one_alert_when_it_is_down_long_enough_and_one_when_it_is_back(world):
    world.state.save_alerts({"link": "http://ntfy/x", "minutes": 1, "degraded": False})
    world.up = False
    await world.monitor.check(T)
    await world.monitor.check(T + 30)
    assert world.sent == []
    world.reachable = False
    await world.monitor.check(T + 60)
    world.reachable = True
    await world.monitor.check(T + 90)  # the failed message is tried again
    await world.monitor.check(T + 120)
    assert world.sent == ["Bard does not answer"]
    world.up = True
    for step in (150, 180, 210):
        await world.monitor.check(T + step)
    assert world.sent == ["Bard does not answer", "Bard answers again"]


async def test_degraded_alerts_only_when_asked_and_down_alerts_again(world):
    world.docker = "partial"
    world.state.save_alerts({"link": "http://ntfy/x", "minutes": 1, "degraded": False})
    await world.monitor.check(T)
    await world.monitor.check(T + 90)
    assert world.sent == []
    world.state.save_alerts({"link": "http://ntfy/x", "minutes": 1, "degraded": True})
    await world.monitor.check(T + 120)
    world.up = False
    for step in (150, 180, 240):
        await world.monitor.check(T + step)
    assert world.sent == ["Bard is degraded", "Bard does not answer"]


def test_usage_is_the_share_since_the_last_sample_without_the_file_cache():
    stats = {"cpu_stats": {"cpu_usage": {"total_usage": 300}, "system_cpu_usage": 2000, "online_cpus": 4},
             "memory_stats": {"usage": 1000, "stats": {"inactive_file": 400}}}
    now, first = DockerControl._measure(stats, None)
    assert now == (300, 2000) and first == {"cpu": None, "mem": 600}
    assert DockerControl._measure(stats, (200, 1000))[1]["cpu"] == 40.0
    assert DockerControl._measure(stats, (900, 1000))[1]["cpu"] is None  # the container restarted
    assert DockerControl._measure({}, now)[1] == {"cpu": None, "mem": None}


def test_logs_only_of_containers_of_the_service():
    class Box:
        status = "running"

        def __init__(self, name, port=None):
            self.name, self.labels = name, {}
            self.attrs = {"HostConfig": {"PortBindings": {"1/tcp": [{"HostPort": str(port)}]} if port else {}}}

        def logs(self, tail, timestamps):
            return f"{self.name} {tail}".encode()

    class Client:
        class containers:
            @staticmethod
            def list(all):
                return [Box("web", 29400), Box("other", 29401)]

    control = DockerControl()
    control._client = lambda: Client
    assert control._logs(29400, "web", 5) == "web 5"
    with pytest.raises(HTTPException) as refused:
        control._logs(29400, "other", 5)
    assert refused.value.status_code == 404
