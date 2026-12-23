"""Persistent ServiceHub registry and administrator credentials."""
import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path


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
