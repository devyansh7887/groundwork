"""Real SQLite retention and identity checks with synthetic acquisition results."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

import cache_manager as cache
from ingestor import Problem


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "DB_PATH", tmp_path / "cache.sqlite")


def sample(sha="a", warnings=()):
    context = {"sha": sha, "repo_url": "https://github.com/org/repo"}
    return {
        "context": context,
        "view": dict(context, warnings=list(warnings)),
        "sources": {},
        "index": {},
    }


@pytest.mark.parametrize(
    "message",
    [
        "Skipped app.py (unavailable, non-text or blob mismatch).",
        "GitHub truncated this tree. Files may be missing.",
    ],
)
def test_degraded_snapshot_is_restorable_but_new_requests_retry(message):
    partial = sample(warnings=[message])
    key = cache.save(partial, False)
    assert cache.match(partial["context"]) is None
    assert cache.get(key)["view"]["warnings"] == [message]
    complete = sample(
        warnings=[
            "Partial analysis. Some source files exceed the size or sample limit."
        ]
    )
    cache.save(complete, False)
    assert cache.match(partial["context"])["view"] == complete["view"]


def test_repeated_hits_share_storage_but_not_drafts_or_lifetime(monkeypatch):
    monkeypatch.setattr(cache, "MAX_ROWS", 2)
    monkeypatch.setattr(cache, "MAX_ALIASES", 3)
    monkeypatch.setattr(cache.time, "time", lambda: 100)
    unrelated = cache.save(sample("other"), False)
    original = cache.save(sample(), False)
    monkeypatch.setattr(cache.time, "time", lambda: 100 + cache.TTL - 1)

    def hit():
        return cache.save(cache.match(sample()["context"]), True)

    first = hit()
    patch = cache.store_patch(first, "first")
    second = hit()
    assert len({first, second, original}) == 3
    assert cache.patch(first, patch) == "first"
    for key in (second, original):
        with pytest.raises(Problem) as rejected:
            cache.patch(key, patch)
        assert rejected.value.code == 404
    hit()
    last = hit()
    with pytest.raises(Problem):
        cache.get(first)
    with cache.connection() as db:
        assert db.execute("SELECT COUNT(*) FROM snapshots").fetchone() == (2,)
        assert db.execute("SELECT COUNT(*) FROM drafts").fetchone() == (0,)
    assert cache.get(last)["from_cache"]
    assert not cache.get(unrelated)["from_cache"]
    monkeypatch.setattr(cache.time, "time", lambda: 100 + cache.TTL)
    assert cache.match(sample()["context"]) is None
    with pytest.raises(Problem):
        cache.get(last)


def test_eviction_between_lookup_and_alias_creation(monkeypatch):
    monkeypatch.setattr(cache, "MAX_ROWS", 1)
    cache.save(sample(), False)
    old = cache.match(sample()["context"])
    cache.save(sample("new"), False)
    with pytest.raises(Problem) as rejected:
        cache.save(old, True)
    assert rejected.value.code == 410


def test_legacy_upgrade_keeps_original_drafts_during_concurrent_reads():
    data = sample()
    packed = cache.zlib.compress(cache.encode(data))
    with sqlite3.connect(cache.DB_PATH) as db:
        db.executescript("""
            CREATE TABLE snapshots(id TEXT PRIMARY KEY, lookup TEXT, created INTEGER,
                digest TEXT, payload BLOB, hit INTEGER);
            CREATE TABLE drafts(id TEXT PRIMARY KEY, parent TEXT REFERENCES snapshots(id)
                ON DELETE CASCADE, diff TEXT);
        """)
        db.execute(
            "INSERT INTO snapshots VALUES(?,?,?,?,?,1)",
            (
                "old",
                cache.fingerprint(data["context"]),
                int(cache.time.time()),
                cache.sha256(packed).hexdigest(),
                packed,
            ),
        )
        db.execute("INSERT INTO drafts VALUES('draft','old','retained')")
    db.close()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert (
            list(pool.map(lambda _: cache.patch("old", "draft"), range(4)))
            == ["retained"] * 4
        )
    assert cache.match(data["context"]) is None
