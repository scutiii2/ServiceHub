"""Persistent ServiceHub registry and administrator credentials."""
import hashlib
import hmac
import json
import secrets
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

SLOT = 1800  # seconds in one part of the history
SLOTS = 48
EVENTS = 200
ALERTS = {"link": "", "minutes": 5, "degraded": False}


def password_hash(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1,
                          maxmem=64 * 1024**2).hex()


def valid_password(password: str) -> bool:
    # The control API carries the password in an HTTP header.
    return 12 <= len(password) <= 128 and all(33 <= ord(c) <= 126 for c in password)


class State:
    def __init__(self, legacy_path: Path):
        self.legacy_path = legacy_path
        self.path = legacy_path.with_name(legacy_path.name + ".sqlite3")

    @contextmanager
    def connect(self, *, write=False):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def initialize(self) -> None:
        with self.connect(write=True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS state (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS history (service TEXT, slot INTEGER, ok INTEGER DEFAULT 0,"
                       " part INTEGER DEFAULT 0, fail INTEGER DEFAULT 0, PRIMARY KEY (service, slot))")
            db.execute("CREATE TABLE IF NOT EXISTS current (service TEXT PRIMARY KEY, tone TEXT, since INTEGER, alerted INTEGER DEFAULT 0)")
            if "seen" not in [row[1] for row in db.execute("PRAGMA table_info(current)")]:  # databases before this column
                db.execute("ALTER TABLE current ADD COLUMN seen INTEGER DEFAULT 0")
            db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, at INTEGER, service TEXT, tone TEXT, text TEXT)")
            if not db.execute("SELECT 1 FROM state WHERE name = 'services'").fetchone():
                try:
                    old = json.loads(self.legacy_path.read_text(encoding="utf-8"))
                except FileNotFoundError:
                    old = []
                if not isinstance(old, list):
                    raise ValueError("Legacy service registry must contain a JSON list")
                db.execute("INSERT INTO state VALUES ('services', ?)", (json.dumps(old),))

    def _get(self, name: str) -> str:
        with self.connect() as db:
            row = db.execute("SELECT value FROM state WHERE name = ?", (name,)).fetchone()
        return row[0] if row else ""

    def services(self) -> list[dict]:
        return json.loads(self._get("services"))

    def update_services(self, change):
        with self.connect(write=True) as db:
            items = json.loads(db.execute("SELECT value FROM state WHERE name = 'services'").fetchone()[0])
            result = change(items)
            db.execute("UPDATE state SET value = ? WHERE name = 'services'", (json.dumps(items),))
            return result

    def needs_setup(self) -> bool:
        return not self._get("password")

    def issue_code(self, *, reset=False) -> str | None:
        code = secrets.token_urlsafe(24)
        with self.connect(write=True) as db:
            if reset:
                db.execute("DELETE FROM state WHERE name = 'password'")
            elif db.execute("SELECT 1 FROM state WHERE name = 'password'").fetchone():
                return None
            db.execute("REPLACE INTO state VALUES ('setup', ?)", (hashlib.sha256(code.encode()).hexdigest(),))
        return code

    def setup(self, code: str, password: str) -> bool:
        digest = hashlib.sha256(code.encode()).hexdigest()
        if not hmac.compare_digest(self._get("setup"), digest):
            return False
        salt = secrets.token_hex(16)
        value = f"{salt}:{password_hash(password, salt)}"
        with self.connect(write=True) as db:
            consumed = db.execute("DELETE FROM state WHERE name = 'setup' AND value = ?", (digest,))
            if not consumed.rowcount:
                return False
            db.execute("INSERT INTO state VALUES ('password', ?)", (value,))
        return True

    def check_password(self, password: str) -> bool:
        salt, _, saved = self._get("password").partition(":")
        return bool(saved and valid_password(password) and hmac.compare_digest(saved, password_hash(password, salt)))

    # What the monitor saw.
    def record(self, tones: dict[str, str], events: list[tuple[str, str, str]], now: int) -> None:
        """Counts one check of every service. `events`: (service, its new state, text)."""
        slot = now // SLOT
        with self.connect(write=True) as db:
            for service, tone in tones.items():
                column = {"ok": "ok", "part": "part", "fail": "fail"}[tone]
                db.execute(f"INSERT INTO history (service, slot, {column}) VALUES (?, ?, 1)"
                           f" ON CONFLICT (service, slot) DO UPDATE SET {column} = {column} + 1", (service, slot))
            for service, tone, text in events:
                db.execute("INSERT INTO current (service, tone, since, seen) VALUES (?, ?, ?, ?) ON CONFLICT (service)"
                           " DO UPDATE SET tone = excluded.tone, since = excluded.since, seen = excluded.seen,"
                           " alerted = CASE excluded.tone WHEN 'fail' THEN 0 ELSE alerted END", (service, tone, now, bool(text)))
                if text:
                    self._event(db, service, tone, text, now)
            db.execute("DELETE FROM history WHERE slot <= ?", (slot - SLOTS,))

    @staticmethod
    def _event(db, service: str, tone: str, text: str, now: int) -> None:
        db.execute("INSERT INTO events (at, service, tone, text) VALUES (?, ?, ?, ?)", (now, service, tone, text))
        db.execute("DELETE FROM events WHERE id <= (SELECT MAX(id) FROM events) - ?", (EVENTS,))

    def add_event(self, service: str, tone: str, text: str) -> None:
        with self.connect(write=True) as db:
            self._event(db, service, tone, text, int(time.time()))

    def current(self) -> dict[str, dict]:
        """`seen`: the hub saw the state begin. Otherwise `since` is only its first check."""
        with self.connect() as db:
            rows = db.execute("SELECT service, tone, since, alerted, seen FROM current").fetchall()
        return {service: {"tone": tone, "since": since, "alerted": bool(alerted), "seen": bool(seen)}
                for service, tone, since, alerted, seen in rows}

    def mark_alerted(self, services: list[str], alerted: bool) -> None:
        with self.connect(write=True) as db:
            db.executemany("UPDATE current SET alerted = ? WHERE service = ?", [(alerted, service) for service in services])

    def forget(self, service: str) -> None:
        with self.connect(write=True) as db:
            for table in ("history", "current", "events"):
                db.execute(f"DELETE FROM {table} WHERE service = ?", (service,))

    def history(self, now: int | None = None) -> dict:
        """Per service the last 48 half hours, oldest first; null while the hub was not running."""
        first = (now or int(time.time())) // SLOT - SLOTS + 1
        with self.connect() as db:
            rows = db.execute("SELECT service, slot, ok, part, fail FROM history WHERE slot >= ?", (first,)).fetchall()
            events = db.execute("SELECT at, service, tone, text FROM events ORDER BY id DESC LIMIT 100").fetchall()
        services: dict[str, dict] = {}
        for service, slot, ok, part, fail in rows:
            entry = services.setdefault(service, {"day": [None] * SLOTS, "checks": 0, "down": 0})
            if slot - first < SLOTS:
                entry["day"][slot - first] = "fail" if fail else "part" if part else "ok"
            entry["checks"] += ok + part + fail
            entry["down"] += fail
        return {"start": first * SLOT,
                "services": {key: {"day": e["day"], "uptime": round(100 * (1 - e["down"] / e["checks"]), 1)} for key, e in services.items()},
                "events": [{"at": at, "service": service, "tone": tone, "text": text} for at, service, tone, text in events]}

    # Alert settings. The address can hold a token, so it is encrypted with a key file beside the database.
    def _cipher(self) -> Fernet:
        path = self.path.with_name("secret.key")
        try:
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return Fernet(path.read_bytes())
        with os.fdopen(handle, "wb") as file:
            key = Fernet.generate_key()
            file.write(key)
        return Fernet(key)

    def alerts(self) -> dict:
        saved = {**ALERTS, **json.loads(self._get("alerts") or "{}")}
        if saved["link"]:
            try:
                saved["link"] = self._cipher().decrypt(saved["link"].encode()).decode()
            except InvalidToken:
                saved["link"] = ""  # the key file was replaced: alerts are off until set again
        return saved

    def save_alerts(self, data: dict) -> None:
        link = data["link"] and self._cipher().encrypt(data["link"].encode()).decode()
        with self.connect(write=True) as db:
            db.execute("REPLACE INTO state VALUES ('alerts', ?)", (json.dumps({**data, "link": link}),))
