"""Reads and controls containers through the Docker socket."""
import asyncio
import os
from concurrent.futures import ThreadPoolExecutor

import docker
from docker.errors import DockerException
from fastapi import HTTPException

PORT = int(os.environ.get("HUB_PORT", "29880"))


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

    def __init__(self):
        self._raw: dict[str, tuple[int, int]] = {}  # container id: CPU time and system time of the last sample
        self.usage: dict[str, dict] = {}  # container name: cpu in %, mem in bytes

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
    def _container(c) -> dict:
        s = c.attrs.get("State") or {}
        return {"name": c.name, "state": c.status, "exit_code": s.get("ExitCode"), "oom": bool(s.get("OOMKilled")),
                "since": s.get("StartedAt" if c.status == "running" else "FinishedAt")}

    @staticmethod
    def _info(kind: str, containers: list) -> dict:
        states = {c.status for c in containers}
        state = "missing" if not states else states.pop() if len(states) == 1 else "partial"
        project = containers[0].labels.get(DockerControl.PROJECT) if kind == "compose" else None
        return {"kind": kind, "state": state, "members": sorted(c.name for c in containers), "project": project,
                "containers": sorted((DockerControl._container(c) for c in containers), key=lambda c: c["name"])}

    def _infos(self, ports: list[int]) -> dict[int, dict]:
        try:
            allc = self._client().containers.list(all=True)  # one Docker call serves every service
            infos = {p: self._info(*self._match(allc, p)) for p in ports}
        except (HTTPException, DockerException):
            return {p: {"kind": "unknown", "state": "unknown", "members": [], "project": None, "containers": []} for p in ports}
        for info in infos.values():
            for c in info["containers"]:
                c.update(self.usage.get(c["name"], {"cpu": None, "mem": None}))
        return infos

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

    @staticmethod
    def _measure(stats: dict, before: tuple[int, int] | None) -> tuple[tuple[int, int], dict]:
        """CPU is the share since the last sample, 100 % per core as in `docker stats`; memory is without the file cache."""
        cpu, mem = stats.get("cpu_stats") or {}, stats.get("memory_stats") or {}
        now = (cpu.get("cpu_usage", {}).get("total_usage", 0), cpu.get("system_cpu_usage", 0))
        share = None
        if before and now[1] > before[1] and now[0] >= before[0]:
            share = round((now[0] - before[0]) / (now[1] - before[1]) * (cpu.get("online_cpus") or 1) * 100, 1)
        used = mem.get("usage")
        if used is not None:
            cache = mem.get("stats") or {}
            used = max(0, used - (cache.get("inactive_file") or cache.get("total_inactive_file") or 0))
        return now, {"cpu": share, "mem": used}

    def _sample(self) -> None:
        client = self._client()

        def read(c) -> tuple:
            try:
                return c, client.api.stats(c.id, stream=False, one_shot=True)
            except (DockerException, OSError):
                return c, None  # it stopped just now

        try:
            running = client.containers.list(sparse=True)
        except (DockerException, OSError):
            return
        raw, usage = {}, {}
        with ThreadPoolExecutor(8) as pool:
            for c, stats in pool.map(read, running):
                if stats:
                    name = c.attrs["Names"][0].lstrip("/")
                    raw[c.id], usage[name] = self._measure(stats, self._raw.get(c.id))
        self._raw, self.usage = raw, usage

    async def sample(self) -> None:
        """Measures every running container. The first call only gives memory."""
        try:
            await asyncio.to_thread(self._sample)
        except HTTPException:
            self.usage = {}

    def _logs(self, port: int, name: str, lines: int) -> str:
        try:
            _, members = self._match(self._client().containers.list(all=True), port)
            for c in members:
                if c.name == name:
                    return c.logs(tail=lines, timestamps=True).decode("utf-8", "replace")
        except DockerException as e:
            raise HTTPException(502, f"docker logs failed: {e}")
        raise HTTPException(404, "This container does not belong to the service.")

    async def logs(self, port: int, name: str, lines: int) -> str:
        return await asyncio.to_thread(self._logs, port, name, lines)

    async def infos(self, ports: list[int]) -> dict[int, dict]:
        return await asyncio.to_thread(self._infos, ports) if ports else {}

    async def act(self, port: int, action: str) -> dict:
        return await asyncio.to_thread(self._act, port, action)
