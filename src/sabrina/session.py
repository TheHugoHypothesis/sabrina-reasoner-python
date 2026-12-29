"""Incremental reasoning through `sabrina-session` (JSON lines)."""
from __future__ import annotations

import itertools
import json
import os
import subprocess
from pathlib import Path
from typing import Dict, Mapping, Optional
from xml.etree import ElementTree

from ._exe import find_executable
from .reasoner import Source, _is_path
from .result import Classification, Explanation, QueryResult, Realization, Result, SabrinaError, check


def read_catalog(catalog: Source) -> Dict[str, str]:
    """Imported ontology IRI → document text for every `<uri name=... uri=...>` entry of an
    OASIS XML catalog (as Protégé writes `catalog-v001.xml`), resolved against its folder.
    Entries whose file is missing are skipped; SABRINA reports an unresolved import itself."""
    base = Path(catalog).resolve().parent
    out: Dict[str, str] = {}
    for el in ElementTree.parse(catalog).getroot().iter():
        if el.tag.rsplit("}", 1)[-1] != "uri":
            continue
        name, uri = el.get("name"), el.get("uri")
        if not name or not uri or "://" in uri and not uri.startswith("file:"):
            continue
        path = base / (uri[len("file:"):] if uri.startswith("file:") else uri)
        if path.is_file():
            out[name] = path.read_text(encoding="utf-8")
    return out


class Session:
    """A long-running `sabrina-session`: load a TBox once, then assert, retract and query.

    The session caches the prepared ontology, the consistency verdict and a verified model,
    so repeated queries against one ontology are much cheaper than one-shot calls::

        with Session() as s:
            s.load(path_or_text)
            s.add("ClassAssertion(:Dog :fido)")
            s.entails("ClassAssertion(:Mammal :fido)").entailed
    """

    def __init__(self, executable: Optional[Source] = None, *, catalog: Optional[Source] = None,
                 memory: Optional[str] = None):
        self.catalog = catalog
        self.memory = memory
        self.executable = find_executable("sabrina-session", executable)
        cmd = [self.executable]
        if memory:
            cmd += ["--memory", memory]
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self._ids = itertools.count(1)

    def _send(self, cmd: dict) -> dict:
        if self._proc.poll() is not None:
            raise SabrinaError("sabrina-session has exited", Result({"verdict": "UNSUPPORTED"}))
        assert self._proc.stdin and self._proc.stdout
        self._proc.stdin.write(json.dumps(cmd) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            raise SabrinaError("sabrina-session closed its output", Result({"verdict": "UNSUPPORTED"}))
        return json.loads(line)

    def _ok(self, raw: dict) -> Result:
        r = Result(raw)
        if raw.get("ok") is False and "verdict" not in raw:
            raise SabrinaError(f"sabrina-session: {raw.get('error', 'error')}", r)
        return check(r)

    # -- commands -------------------------------------------------------------------------

    def load(self, source: Source, *, id: Optional[str] = None, imports: Optional[Mapping[str, str]] = None,
             catalog: Optional[Source] = None,
             dl_profile: Optional[str] = None, swrl_profile: Optional[str] = None,
             workers: Optional[int] = None, strategy: Optional[Mapping[str, object]] = None) -> Result:
        """Replace the session's ontology (any input syntax; a path or the text).

        `imports` maps imported ontology IRIs to their document text; `catalog` (or the
        session's) adds every document an OASIS XML catalog names, like `Reasoner(catalog=...)`.
        """
        text = Path(source).read_text(encoding="utf-8") if _is_path(source) else str(source)
        cmd: dict = {"cmd": "load_tbox", "ofn": text}
        if id: cmd["id"] = id
        catalog = catalog if catalog is not None else self.catalog
        lib = read_catalog(catalog) if catalog else {}
        if imports: lib.update(imports)
        if lib: cmd["imports"] = lib
        if dl_profile: cmd["dl_profile"] = dl_profile
        if swrl_profile: cmd["swrl_profile"] = swrl_profile
        if workers: cmd["workers"] = workers
        if strategy: cmd["strategy"] = dict(strategy)
        return self._ok(self._send(cmd))

    def add(self, axiom: str, id: Optional[str] = None) -> str:
        """Assert one ABox axiom (OFN); returns its id, for `retract`."""
        aid = id or f"py{next(self._ids)}"
        self._ok(self._send({"cmd": "assert", "id": aid, "ofn": axiom}))
        return aid

    def retract(self, id: str) -> Result:
        return self._ok(self._send({"cmd": "retract", "id": id}))

    def entails(self, axiom: str) -> QueryResult:
        return check(QueryResult(self._send({"cmd": "query", "ofn": axiom})))

    def is_consistent(self) -> QueryResult:
        return check(QueryResult(self._send({"cmd": "check_consistency"})))

    def classify(self) -> Classification:
        raw = self._send({"cmd": "classify"})
        # The session reports the hierarchy at top level; present it as `--classify` does.
        if "classification" not in raw:
            raw = {**raw, "classification": {k: raw[k] for k in
                   ("classes", "consistent", "direct_parents", "equivalences", "subsumptions", "unsatisfiable") if k in raw}}
        return check(Classification(raw))

    def realize(self) -> Realization:
        raw = self._send({"cmd": "realize"})
        if "realization" not in raw:
            raw = {**raw, "realization": {k: raw[k] for k in ("consistent", "entries", "individuals") if k in raw}}
        return check(Realization(raw))

    def explain(self, axiom: Optional[str] = None, *, max_justifications: int = 5) -> Explanation:
        cmd: dict = {"cmd": "explain", "max_justifications": max_justifications}
        if axiom is not None: cmd["ofn"] = axiom
        return check(Explanation(self._send(cmd)))

    def status(self) -> dict:
        return self._send({"cmd": "status"})

    def close(self) -> None:
        if self._proc.poll() is None:
            try:
                self._send({"cmd": "quit"})
            except (SabrinaError, BrokenPipeError, json.JSONDecodeError):
                pass
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()

    def __enter__(self) -> "Session":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            if self._proc.poll() is None:
                self._proc.kill()
        except Exception:
            pass
