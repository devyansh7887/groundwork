"""Fetch exact public inputs and build an Apple Silicon launcher. Never execute an image."""

import argparse
import json
import platform
import subprocess
import zlib
from pathlib import Path
from urllib.request import Request, urlopen

from bench.corpus import digest
from runner.image import CACHE, LOCK, ROOT, checked

KERNEL = (
    "https://dl-cdn.alpinelinux.org/alpine/v3.22/releases/aarch64/netboot/vmlinuz-virt"
)
REGISTRY = "https://registry-1.docker.io/v2/library/python/"
TOKEN = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/python:pull"


def read(req):
    with urlopen(req, timeout=150) as response:
        data = response.read((64 << 20) + 1)
        if len(data) > 64 << 20:
            raise ValueError("download too large")
        return data


def fetch(group, name, sha):
    if group == "kernel":
        return read(KERNEL)
    if group in ("layers", "manifest"):
        path = "blobs/" if group == "layers" else "manifests/"
        req = Request(
            REGISTRY + path + "sha256:" + sha,
            headers={"Accept": "application/vnd.oci.image.manifest.v1+json"},
        )
        req.add_unredirected_header(
            "Authorization", "Bearer " + json.loads(read(TOKEN))["token"]
        )
        return read(req)
    filename = Path(name).name
    project, version = filename.split("-")[:2]
    entries = json.loads(read(f"https://pypi.org/pypi/{project}/{version}/json"))[
        "urls"
    ]
    url = next(
        e["url"]
        for e in entries
        if e["filename"] == filename and e["digests"]["sha256"] == sha
    )
    if not url.startswith("https://files.pythonhosted.org/"):
        raise ValueError("unexpected wheel origin")
    return read(url)


def prepare(offline):
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise OSError("Apple Silicon required")
    CACHE.mkdir(parents=True, exist_ok=True)
    for group, files in LOCK.items():
        for name, sha in files.items():
            path = CACHE / name
            if not offline and not path.exists():
                data = fetch(group, name, sha)
                if digest(data) != sha:
                    raise ValueError(f"download mismatch: {name}")
                path.parent.mkdir(exist_ok=True)
                with path.open("xb") as output:
                    output.write(data)
            checked(group, name)
    kernel = checked("kernel", "vmlinuz")
    raw = zlib.decompress(kernel[kernel.index(bytes.fromhex("1f8b08")) :], 31)
    if raw[56:60] != b"ARMd":
        raise ValueError("kernel format")
    (CACHE / "Image").write_bytes(raw)
    subprocess.run(
        ["swiftc", ROOT / "Guest.swift", "-o", "guest"],
        cwd=CACHE,
        check=True,
        timeout=120,
    )
    subprocess.run(
        [
            "codesign",
            "-s",
            "-",
            "--force",
            "--entitlements",
            ROOT / "vm.entitlements",
            "guest",
        ],
        cwd=CACHE,
        check=True,
        timeout=30,
    )
    print("Verified", sum(map(len, LOCK.values())), "inputs. Image", digest(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    prepare(parser.parse_args().offline)
