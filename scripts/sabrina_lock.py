#!/usr/bin/env python3
"""Pin, fetch and verify the SABRINA binaries bundled in the wheel (standard library only).

    sabrina_lock.py fetch <dir>        download the locked binaries into <dir>, verifying SHA-256
    sabrina_lock.py update <version>   lock a SABRINA release (hashes from its checksums.txt)
    sabrina_lock.py latest             print the latest SABRINA release version
    sabrina_lock.py show               print the lock

The lock (`src/sabrina/sabrina.lock`, JSON) is the single source of truth: a wheel contains
exactly the bytes whose hashes it records, so the same commit always bundles the same binaries.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

REPO = "TheHugoHypothesis/sabrina-reasoner"
BINARIES = ("sabrina-query", "sabrina-session")
PLATFORM = "linux-x86_64"
LOCK = Path(__file__).resolve().parent.parent / "src" / "sabrina" / "sabrina.lock"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "sabrina-reasoner-python-ci"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def _asset_url(version: str, asset: str) -> str:
    return f"https://github.com/{REPO}/releases/download/v{version}/{asset}"


def load() -> dict:
    return json.loads(LOCK.read_text())


def fetch(dest: str) -> None:
    lock = load()
    d = Path(dest)
    d.mkdir(parents=True, exist_ok=True)
    for name, entry in lock["binaries"].items():
        target = d / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == entry["sha256"]:
            print(f"{name}: cached, sha256 ok")
            continue
        data = _get(entry["url"])
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry["sha256"]:
            sys.exit(f"{name}: sha256 mismatch: locked {entry['sha256']}, downloaded {digest}")
        target.write_bytes(data)
        target.chmod(0o755)
        print(f"{name}: SABRINA v{lock['version']}, sha256 ok")


def update(version: str) -> None:
    version = version.lstrip("v")
    sums = {}
    for line in _get(_asset_url(version, "checksums.txt")).decode().splitlines():
        if line.strip():
            digest, asset = line.split()
            sums[asset.lstrip("*")] = digest
    binaries = {}
    for name in BINARIES:
        asset = f"{name}-{PLATFORM}"
        if asset not in sums:
            sys.exit(f"v{version}: no {asset} in checksums.txt")
        binaries[name] = {"asset": asset, "url": _asset_url(version, asset), "sha256": sums[asset]}
    lock = {"repository": REPO, "version": version, "platform": PLATFORM, "binaries": binaries}
    LOCK.write_text(json.dumps(lock, indent=2) + "\n")
    print(f"locked SABRINA v{version}")


def latest() -> str:
    rel = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/latest"))
    return rel["tag_name"].lstrip("v")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch" and len(sys.argv) == 3: fetch(sys.argv[2])
    elif cmd == "update" and len(sys.argv) == 3: update(sys.argv[2])
    elif cmd == "latest": print(latest())
    elif cmd == "show": print(json.dumps(load(), indent=2))
    else: sys.exit(__doc__)
