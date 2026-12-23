"""Watches every service in the background: history, events, alerts."""
import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import httpx

EVERY = 30  # seconds between two checks
WORDS = {"ok": "answers again", "part": "is degraded: not all of its containers run", "fail": "stopped answering"}
log = logging.getLogger("servicehub.monitor")


def tone_of(service: dict) -> str:
    if not service["up"]:
        return "fail"
    controlled = service["kind"] in ("container", "compose")
    return "part" if controlled and service["state"] != "running" else "ok"


class Monitor:
    def __init__(self, state, look: Callable[[], Awaitable[list[dict]]], sample: Callable[[], Awaitable[None]],
                 http: httpx.AsyncClient):
        self.state, self.look, self.sample, self.http = state, look, sample, http
        self.seen: dict[str, str] = {}  # states of the check before

    async def run(self) -> None:
        while True:
            try:
                await self.check(int(time.time()))
            except Exception:  # one bad check must not end the watch
                log.exception("check failed")
            await asyncio.sleep(EVERY)

    async def check(self, now: int) -> None:
        services, _ = await asyncio.gather(self.look(), self.sample())
        tones = {s["id"]: tone_of(s) for s in services}
        names = {s["id"]: s["name"] for s in services}
        known = await asyncio.to_thread(self.state.current)
        events = []
        for sid, tone in tones.items():
            if sid not in known:
                events.append((sid, tone, ""))  # first sight is not a change
            elif tone != known[sid]["tone"] and self.seen.get(sid) == tone:
                recovered = known[sid]["tone"] == "part" and tone == "ok"
                events.append((sid, tone, f"{names[sid]} {'runs with all containers again' if recovered else WORDS[tone]}"))
        self.seen = tones
        await asyncio.to_thread(self.state.record, tones, events, now)
        await self.alert(names, now)

    async def alert(self, names: dict[str, str], now: int) -> None:
        settings = await asyncio.to_thread(self.state.alerts)
        if not settings["link"]:
            return
        bad = {"fail", "part"} if settings["degraded"] else {"fail"}
        down, back = [], []
        for sid, row in (await asyncio.to_thread(self.state.current)).items():
            if sid not in names:
                continue
            if row["tone"] in bad and not row["alerted"] and now - row["since"] >= settings["minutes"] * 60:
                down.append((sid, row["tone"]))
            elif row["tone"] not in bad and row["alerted"]:
                back.append(sid)
        lines = [f"{names[sid]} {'does not answer' if tone == 'fail' else 'is degraded'}" for sid, tone in down]
        lines += [f"{names[sid]} answers again" for sid in back]
        # Not marked when the message fails, so the next check tries again.
        if lines and await self.send(settings["link"], "\n".join(lines)):
            await asyncio.to_thread(self.state.mark_alerted, [sid for sid, _ in down], True)
            await asyncio.to_thread(self.state.mark_alerted, back, False)

    async def send(self, link: str, text: str) -> bool:
        try:
            answer = await self.http.post(link, content=text.encode(), headers={"Title": "ServiceHub", "Content-Type": "text/plain; charset=utf-8"}, timeout=10)
            return answer.is_success
        except (httpx.HTTPError, httpx.InvalidURL):
            log.warning("an alert could not be sent")  # never the address: it can hold a token
            return False
