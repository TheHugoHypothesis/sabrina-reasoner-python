"""Locating the SABRINA executables."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

_BUNDLED = Path(__file__).resolve().parent / "bin"

_ENV = {
    "sabrina-query": ("SABRINA_QUERY", "SABRINA_EXE"),
    "sabrina-session": ("SABRINA_SESSION",),
}


class ExecutableNotFound(FileNotFoundError):
    pass


def find_executable(name: str, explicit: str | os.PathLike | None = None) -> str:
    """Path of `sabrina-query` or `sabrina-session`.

    Looked up in order: the explicit path; `SABRINA_QUERY` / `SABRINA_SESSION`
    (`SABRINA_EXE` for the query binary); `$SABRINA_BIN_DIR/<name>`; the binary bundled in a
    Linux wheel (the locked release, `sabrina.SABRINA_VERSION`); `<name>` on `PATH`.
    """
    candidates: list[str] = []
    if explicit:
        candidates.append(os.fspath(explicit))
    for var in _ENV.get(name, ()):
        if os.environ.get(var):
            candidates.append(os.environ[var])
    if os.environ.get("SABRINA_BIN_DIR"):
        candidates.append(os.path.join(os.environ["SABRINA_BIN_DIR"], name))
    candidates.append(str(_BUNDLED / name))
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    found = shutil.which(name)
    if found:
        return found
    raise ExecutableNotFound(
        f"{name} not found. Install the Linux wheel (it bundles SABRINA), put {name} on PATH, or set "
        f"{_ENV.get(name, ('SABRINA_BIN_DIR',))[0]} or SABRINA_BIN_DIR. Binaries: "
        "https://github.com/TheHugoHypothesis/sabrina-reasoner/releases"
    )
