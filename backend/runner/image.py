"""Deterministic Linux newc images. Never unpack a wheel, archive or target onto host."""

from __future__ import annotations

import io
import json
import stat
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from bench.corpus import digest, safe

ROOT = Path(__file__).resolve().parent
CACHE = ROOT.parents[1] / ".local/vz"
LOCK = json.loads((ROOT / "lock.json").read_bytes())


def checked(group: str, name: str) -> bytes:
    data = (CACHE / name).read_bytes()
    if digest(data) != LOCK[group][name]:
        raise ValueError(f"image input hash mismatch: {name}")
    return data


class Archive:
    def __init__(self):
        self.out = io.BytesIO()
        self.files = set()
        self.dirs = set()

    def pad(self, size=4):
        self.out.write(bytes(-self.out.tell() % size))

    def add(
        self,
        name: str,
        body: bytes = b"",
        mode: int = stat.S_IFREG | 0o644,
        device=(0, 0),
    ):
        path = PurePosixPath(name)
        if (
            path.is_absolute()
            or not path.parts
            or ".." in path.parts
            or str(path) != name
            or "\x00" in name
            or name in self.files
            or name in self.dirs
        ):
            raise ValueError("invalid, unsafe or duplicate member")
        parent = str(path.parent)
        if parent != "." and parent not in self.dirs:
            self.add(parent, mode=stat.S_IFDIR | 0o755)
        (self.dirs if stat.S_ISDIR(mode) else self.files).add(name)
        filename = name.encode() + b"\0"
        fields = (
            len(self.files) + len(self.dirs),
            mode,
            0,
            0,
            1,
            0,
            len(body),
            0,
            0,
            *device,
            len(filename),
            0,
        )
        self.out.write(
            b"070701" + b"".join(f"{x:08x}".encode() for x in fields) + filename
        )
        self.pad()
        self.out.write(body)
        self.pad()

    def end(self):
        self.add("TRAILER!!!", mode=0)
        self.pad(512)
        return self.out.getvalue()


def base() -> bytes:
    """Minimal userspace allowlist. Last pinned OCI layer wins for the loader cache."""
    manifest = json.loads(checked("manifest", "python-oci.json"))
    files = {}
    for layer in manifest["layers"]:
        data = checked("layers", layer["digest"].removeprefix("sha256:") + ".tar.gz")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            for member in archive:
                name = member.name
                if not (
                    name
                    in {
                        "bin",
                        "lib",
                        "etc/ld.so.cache",
                        "etc/passwd",
                        "etc/group",
                        "etc/nsswitch.conf",
                        "usr/bin/dash",
                        "usr/bin/sh",
                        "usr/lib/ld-linux-aarch64.so.1",
                    }
                    or name.startswith(
                        (
                            "usr/lib/aarch64-linux-gnu/",
                            "usr/local/bin/python",
                            "usr/local/lib/libpython",
                            "usr/local/lib/python3.9/",
                            "usr/share/zoneinfo/",
                        )
                    )
                ):
                    continue
                if "/site-packages/" in name or name.endswith(".pyc"):
                    continue
                if member.isfile():
                    files[name] = (
                        archive.extractfile(member).read(),
                        stat.S_IFREG | (member.mode & 0o755),
                    )
                if member.issym():
                    files[name] = (member.linkname.encode(), stat.S_IFLNK | 0o777)
    image = Archive()
    for name, (body, mode) in sorted(files.items()):
        image.add(name, body, mode)
    for name, major, minor in [
        ("console", 5, 1),
        ("null", 1, 3),
        ("zero", 1, 5),
        ("random", 1, 8),
        ("urandom", 1, 9),
    ]:
        image.add(
            "dev/" + name,
            mode=stat.S_IFCHR | (0o600 if name == "console" else 0o666),
            device=(major, minor),
        )
    for name in ("tmp", "dev/shm", "proc"):
        image.add(name, mode=stat.S_IFDIR | (0o755 if name == "proc" else 0o1777))
    image.add("etc/hosts", b"127.0.0.1 localhost\n")
    return image.end()


def wheels(group: str) -> bytes:
    image = Archive()
    for name in sorted(LOCK[group]):
        with zipfile.ZipFile(io.BytesIO(checked(group, name))) as z:
            for info in z.infolist():
                if not info.is_dir():
                    image.add("deps/" + info.filename, z.read(info))
    return image.end()


def payload(sources: dict[str, bytes], plan: dict) -> bytes:
    image = Archive()
    image.add("init", (ROOT / "init.py").read_bytes(), stat.S_IFREG | 0o700)
    image.add("worker.py", (ROOT / "worker.py").read_bytes())
    image.add("plan.json", json.dumps(plan).encode(), stat.S_IFREG | 0o600)
    if len(sources) > 30_000 or sum(map(len, sources.values())) > 128 << 20:
        raise ValueError("source budget exceeded")
    for name, data in sorted(sources.items()):
        if not safe(name):
            raise ValueError("invalid workspace path")
        image.add("workspace/" + name, data)
    return image.end()
