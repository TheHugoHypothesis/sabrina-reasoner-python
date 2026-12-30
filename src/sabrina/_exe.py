"""Locating the SABRINA executables."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

_BUNDLED = Path(__file__).resolve().parent / "bin"
_EXE = ".exe" if sys.platform == "win32" else ""

_ENV = {
    "sabrina-query": ("SABRINA_QUERY", "SABRINA_EXE"),
    "sabrina-session": ("SABRINA_SESSION",),
}


class ExecutableNotFound(FileNotFoundError):
    pass


def _runnable(path: str) -> bool:
    if not os.path.isfile(path):
        return False
    # On Windows the X bit does not exist; `.exe` on PATH is enough.
    return sys.platform == "win32" or os.access(path, os.X_OK)


def find_executable(name: str, explicit: str | os.PathLike | None = None) -> str:
    """Path of `sabrina-query` or `sabrina-session`.

    If `explicit` is given, it must be a runnable file or `ExecutableNotFound` is raised.
    Otherwise looked up in order: `SABRINA_QUERY` / `SABRINA_SESSION` (`SABRINA_EXE` for the
    query binary); `$SABRINA_BIN_DIR/<name>`; the binary bundled in the platform wheel (the
    locked release, `sabrina.SABRINA_VERSION`); `<name>` on `PATH`.
    """
    if explicit is not None:
        path = os.fspath(explicit)
        if not path or not _runnable(path):
            raise ExecutableNotFound(f"{name} executable not found or not executable: {path!r}")
        return path
    candidates: list[str] = []
    for var in _ENV.get(name, ()):
        if os.environ.get(var):
            candidates.append(os.environ[var])
    if os.environ.get("SABRINA_BIN_DIR"):
        candidates.append(os.path.join(os.environ["SABRINA_BIN_DIR"], name + _EXE))
    candidates.append(str(_BUNDLED / (name + _EXE)))
    for c in candidates:
        if _runnable(c):
            return c
    found = shutil.which(name + _EXE) or shutil.which(name)
    if found:
        return found
    raise ExecutableNotFound(
        f"{name} not found. Install the wheel for your platform (it bundles SABRINA), put "
        f"{name + _EXE} on PATH, or set {_ENV.get(name, ('SABRINA_BIN_DIR',))[0]} or SABRINA_BIN_DIR. "
        "Binaries: https://github.com/TheHugoHypothesis/sabrina-reasoner/releases"
    )
