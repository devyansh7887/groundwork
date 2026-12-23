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
MAX_ALIASES = 96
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
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            # Keep existing IDs, payloads and draft parents valid. Recheck under
            # the writer lock in case another connection upgraded concurrently.
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                db.execute("""CREATE TABLE analysis_aliases (
                    id TEXT PRIMARY KEY, source TEXT NOT NULL
                    REFERENCES snapshots(id) ON DELETE CASCADE)""")
                db.execute("""ALTER TABLE drafts ADD COLUMN scope TEXT
                    REFERENCES analysis_aliases(id) ON DELETE CASCADE""")
                db.execute("PRAGMA user_version=1")
            db.commit()
        yield db


def save(data: dict, hit: bool) -> str:
    key = token_hex(24)
    packed = b"" if hit else zlib.compress(encode(data), level=2)
    if len(packed) > MAX_COMPRESSED:
        raise Problem("Snapshot is too large to retain. Select a smaller repository.")
    with connection() as db:
        now = int(time.time())
        db.execute("DELETE FROM snapshots WHERE created<=?", (now - TTL,))
        if hit:
            # Reuse only the exact acquisition selected by match(), even if a
            # refresh completed concurrently. Its TTL never advances on a hit.
            inserted = db.execute(
                """INSERT INTO analysis_aliases(id, source)
                   SELECT ?, id FROM snapshots WHERE id=? AND lookup=?""",
                (key, data["_source_id"], fingerprint(data["context"])),
            )
            if inserted.rowcount != 1:
                raise Problem(EXPIRED, 410)
            db.execute(
                """DELETE FROM analysis_aliases WHERE rowid NOT IN
                   (SELECT rowid FROM analysis_aliases ORDER BY rowid DESC LIMIT ?)""",
                (MAX_ALIASES,),
            )
        else:
            db.execute(
                "INSERT INTO snapshots VALUES(?,?,?,?,?,?)",
                (
                    key,
                    fingerprint(data["context"]),
                    now,
                    sha256(packed).hexdigest(),
                    packed,
                    False,
                ),
            )
        db.execute(
            "DELETE FROM snapshots WHERE rowid NOT IN (SELECT rowid FROM snapshots ORDER BY rowid DESC LIMIT ?)",
            (MAX_ROWS,),
        )
    return key


def _read(column: str, value: str) -> dict | None:
    with connection() as db:
        cutoff = time.time() - TTL
        if column == "id":
            row = db.execute(
                """SELECT ?, lookup, digest, payload, hit OR id<>? FROM snapshots
                   WHERE id=COALESCE((SELECT source FROM analysis_aliases WHERE id=?), ?)
                   AND created>?""",
                (value, value, value, value, cutoff),
            ).fetchone()
        else:
            # Legacy hit copies remain restorable, but cannot renew an old sample.
            row = db.execute(
                """SELECT id, lookup, digest, payload, hit FROM snapshots
                   WHERE lookup=? AND hit=0 AND created>? ORDER BY rowid DESC LIMIT 1""",
                (value, cutoff),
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
        # Ingestion combines transient failures and binary files in one warning.
        # Retry either on a new analysis. Deterministic sampling limits are cacheable.
        if any(
            warning.startswith(("Skipped ", "GitHub truncated this tree."))
            for warning in data["view"]["warnings"]
        ):
            return None
        return {
            "_source_id": data["analysis_id"],
            **{k: data[k] for k in ("context", "view", "sources", "index")},
        }
    return None


def store_patch(parent: str, diff: str) -> str:
    key = token_hex(24)
    with connection() as db:
        # Check the parent and insert in one write transaction so eviction cannot race us.
        inserted = db.execute(
            """INSERT INTO drafts (id, parent, diff, scope)
               SELECT ?, s.id, ?, a.id FROM snapshots s
               LEFT JOIN analysis_aliases a ON a.source=s.id AND a.id=?
               WHERE (s.id=? OR a.id IS NOT NULL) AND s.created>?""",
            (key, diff, parent, parent, time.time() - TTL),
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
            "SELECT diff FROM drafts WHERE COALESCE(scope,parent)=? AND id=?",
            (parent, key),
        ).fetchone()
    if not row:
        raise Problem("Draft unavailable for this analysis.", 404)
    return row[0]
