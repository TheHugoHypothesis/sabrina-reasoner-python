import json
from pathlib import Path

__version__ = "0.1.10"

_LOCK = json.loads((Path(__file__).resolve().parent / "sabrina.lock").read_text())

SABRINA_VERSION: str = _LOCK["version"]
"""The SABRINA release this client is built and tested against (`sabrina.lock`); Linux wheels
bundle exactly its binaries."""
