#!/usr/bin/env python3
"""Pin, fetch and verify the SABRINA binaries bundled in the wheels (standard library only).

    sabrina_lock.py fetch <dir> [<platform>]
        download the locked binaries for <platform> (default: host) into <dir>, verifying SHA-256.
    sabrina_lock.py update <version>
        lock a SABRINA release for every supported platform (hashes from its checksums.txt).
    sabrina_lock.py platforms
        list the platforms recorded in the lock.
    sabrina_lock.py latest
        print the latest SABRINA release version.
    sabrina_lock.py show
        print the lock.

The lock (`src/sabrina/sabrina.lock`, JSON) is the single source of truth: a wheel contains
exactly the bytes whose hashes it records for its platform, so the same commit always bundles
the same binaries.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform as hostplat
import sys
import urllib.request
from pathlib import Path

REPO = "TheHugoHypothesis/sabrina-reasoner"
BINARIES = ("sabrina-query", "sabrina-session")
# Platform name (used in the lock, the SABRINA asset names and the wheel tag), binary
# filename suffix (empty except Windows), wheel platform tag.
PLATFORMS: dict[str, dict[str, str]] = {
    "linux-x86_64":   {"suffix": "",     "wheel_tag": "manylinux_2_17_x86_64"},
    "macos-arm64":    {"suffix": "",     "wheel_tag": "macosx_11_0_arm64"},
    "macos-x86_64":   {"suffix": "",     "wheel_tag": "macosx_10_13_x86_64"},
    "windows-x86_64": {"suffix": ".exe", "wheel_tag": "win_amd64"},
}
LOCK = Path(__file__).resolve().parent.parent / "src" / "sabrina" / "sabrina.lock"


def host_platform() -> str:
    """Pick the platform name matching this host (used for `fetch` without an argument)."""
    s = hostplat.system()
    m = hostplat.machine().lower()
    if s == "Linux" and m in ("x86_64", "amd64"): return "linux-x86_64"
    if s == "Darwin" and m in ("arm64", "aarch64"): return "macos-arm64"
    if s == "Darwin" and m in ("x86_64", "amd64"): return "macos-x86_64"
    if s == "Windows" and m in ("amd64", "x86_64"): return "windows-x86_64"
    sys.exit(f"no SABRINA binaries for this host: {s} {m}")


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


def fetch(dest: str, plat: str | None = None) -> None:
    lock = load()
    plat = plat or host_platform()
    if plat not in lock["platforms"]:
        sys.exit(f"{plat}: not in the lock (available: {', '.join(lock['platforms'])})")
    suffix = PLATFORMS[plat]["suffix"]
    d = Path(dest)
    d.mkdir(parents=True, exist_ok=True)
    for name, entry in lock["platforms"][plat].items():
        target = d / (name + suffix)
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == entry["sha256"]:
            print(f"{target.name}: cached, sha256 ok")
            continue
        data = _get(entry["url"])
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry["sha256"]:
            sys.exit(f"{target.name}: sha256 mismatch: locked {entry['sha256']}, downloaded {digest}")
        target.write_bytes(data)
        target.chmod(0o755)
        print(f"{target.name}: SABRINA v{lock['version']} ({plat}), sha256 ok")


def update(version: str) -> None:
    version = version.lstrip("v")
    sums = {}
    for line in _get(_asset_url(version, "checksums.txt")).decode().splitlines():
        if line.strip():
            digest, asset = line.split()
            sums[asset.lstrip("*")] = digest
    platforms: dict[str, dict[str, dict[str, str]]] = {}
    for plat, info in PLATFORMS.items():
        suffix = info["suffix"]
        entries: dict[str, dict[str, str]] = {}
        for name in BINARIES:
            asset = f"{name}-{plat}{suffix}"
            if asset not in sums:
                sys.exit(f"v{version}: no {asset} in checksums.txt")
            entries[name] = {"asset": asset, "url": _asset_url(version, asset), "sha256": sums[asset]}
        platforms[plat] = entries
    lock = {"repository": REPO, "version": version, "platforms": platforms}
    LOCK.write_text(json.dumps(lock, indent=2) + "\n")
    print(f"locked SABRINA v{version} for {len(platforms)} platforms")


def latest() -> str:
    rel = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/latest"))
    return rel["tag_name"].lstrip("v")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch" and len(sys.argv) in (3, 4):
        fetch(sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else None)
    elif cmd == "update" and len(sys.argv) == 3: update(sys.argv[2])
    elif cmd == "platforms": print("\n".join(load()["platforms"]))
    elif cmd == "latest": print(latest())
    elif cmd == "show": print(json.dumps(load(), indent=2))
    else: sys.exit(__doc__)
