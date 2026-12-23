"""Immutable public analyses and independently scoped drafts, persisted atomically."""

import json
import os
import sqlite3
import time
import zlib
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from secrets import token_hex

from ingestor import Problem

DB_PATH = Path(os.getenv("GROUNDWORK_DB", Path(__file__).with_name("workbench.sqlite")))
TTL = 24 * 3600
MAX_ROWS = 24
MAX_COMPRESSED = 8 * 1024**2
EXPIRED = "Analysis expired or unavailable. Run the issue or repository URL again."


def encode(obj: dict) -> bytes:
    return json.dumps(
        obj, separators=(",", ":"), ensure_ascii=False, sort_keys=True
    ).encode()


def fingerprint(context: dict) -> str:
    return sha256(encode(context)).hexdigest()


@contextmanager
def connection():
    with closing(sqlite3.connect(DB_PATH, timeout=4)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS snapshots (
            id TEXT PRIMARY KEY, lookup TEXT NOT NULL, created INTEGER NOT NULL,
            digest TEXT NOT NULL, payload BLOB NOT NULL, hit INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS drafts (
            id TEXT PRIMARY KEY, parent TEXT REFERENCES snapshots(id) ON DELETE CASCADE,
            diff TEXT NOT NULL)""")
        yield db


def save(data: dict, hit: bool) -> str:
    key = token_hex(24)
    packed = zlib.compress(encode(data), level=2)
    if len(packed) > MAX_COMPRESSED:
        raise Problem("Snapshot is too large to retain. Select a smaller repository.")
    with connection() as db:
        db.execute("DELETE FROM snapshots WHERE created<=?", (time.time() - TTL,))
        db.execute(
            "INSERT INTO snapshots VALUES(?,?,?,?,?,?)",
            (
                key,
                fingerprint(data["context"]),
                int(time.time()),
                sha256(packed).hexdigest(),
                packed,
                hit,
            ),
        )
        db.execute(
            "DELETE FROM snapshots WHERE rowid NOT IN (SELECT rowid FROM snapshots ORDER BY rowid DESC LIMIT ?)",
            (MAX_ROWS,),
        )
    return key


def _read(column: str, value: str) -> dict | None:
    with connection() as db:
        row = db.execute(
            f"""SELECT id, lookup, digest, payload, hit FROM snapshots
            WHERE {column}=? AND created>? ORDER BY rowid DESC LIMIT 1""",
            (value, time.time() - TTL),
        ).fetchone()
    if not row:
        return None
    key, lookup, digest, packed, hit = row
    if digest != sha256(packed).hexdigest():
        return None
    data = json.loads(zlib.decompress(packed))
    ctx = data["context"]
    if (
        fingerprint(ctx) != lookup
        or data["view"]["sha"] != ctx["sha"]
        or data["view"]["repo_url"] != ctx["repo_url"]
    ):
        return None
    return dict(data, analysis_id=key, from_cache=bool(hit))


def get(key: str) -> dict:
    data = _read("id", key)
    if data is None:
        raise Problem(EXPIRED, 410)
    return data


def match(context: dict) -> dict | None:
    data = _read("lookup", fingerprint(context))
    if data and data["context"] == context:
        return {k: data[k] for k in ("context", "view", "sources", "index")}
    return None


def store_patch(parent: str, diff: str) -> str:
    key = token_hex(24)
    with connection() as db:
        # Check the parent and insert in one write transaction so eviction cannot race us.
        inserted = db.execute(
            """INSERT INTO drafts (id, parent, diff)
               SELECT ?, id, ? FROM snapshots WHERE id=? AND created>?""",
            (key, diff, parent, time.time() - TTL),
        )
        if inserted.rowcount != 1:
            raise Problem(EXPIRED, 410)
        db.execute(
            "DELETE FROM drafts WHERE rowid NOT IN (SELECT rowid FROM drafts ORDER BY rowid DESC LIMIT 96)"
        )
    return key


def patch(parent: str, key: str) -> str:
    get(parent)
    with connection() as db:
        row = db.execute(
            "SELECT diff FROM drafts WHERE parent=? AND id=?", (parent, key)
        ).fetchone()
    if not row:
        raise Problem("Draft unavailable for this analysis.", 404)
    return row[0]
