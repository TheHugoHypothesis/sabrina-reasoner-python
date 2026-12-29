"""One-shot reasoning through `sabrina-query`."""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Iterator, Mapping, Optional, Union

from ._exe import find_executable
from .result import (Classification, Explanation, Materialization, QueryResult, Realization, Result,
                     check)

Source = Union[str, os.PathLike]
"""A path to an ontology file, or the ontology text itself (OFN, Turtle, N-Triples or RDF/XML)."""


def _guess_suffix(text: str) -> str:
    head = text.lstrip()[:2048]
    if head.startswith("<?xml") or "<rdf:RDF" in head or head.startswith("<Ontology"):
        return ".owl"
    if head.startswith("Prefix(") or head.startswith("Ontology(") or "\nOntology(" in head:
        return ".ofn"
    return ".ttl"  # Turtle; N-Triples is a subset


def _looks_like_text(s: str) -> bool:
    """Ontology text, not a file name: several lines, or syntax no path has (OFN parentheses,
    IRIs in angle brackets, Turtle directives)."""
    t = s.lstrip()
    return "\n" in s or "(" in s or "<" in s or t.startswith(("@prefix", "@base", "PREFIX", "BASE"))


def _is_path(source: Source) -> bool:
    """A path to a file, or ontology text. A path must exist: a missing file is an error
    rather than being read as (invalid) ontology text."""
    if isinstance(source, os.PathLike) or not _looks_like_text(str(source)):
        if not os.path.isfile(source):
            raise FileNotFoundError(f"ontology file not found: {os.path.abspath(os.fspath(source))}")
        return True
    return False


class Reasoner:
    """Runs `sabrina-query` once per call. Every method takes a path or the ontology text.

    Options apply to every call: `workers` (threads; answers never depend on it), `catalog`
    (OASIS XML catalog for `owl:imports`), `import_dir`, `dl_profile` (`owl2-dl`,
    `owl2-dl-strict`), `swrl_profile` (`dl-safe`, `bounded-successor`, `swrltab`),
    `strategy` (engine preset) and `budget` (search parameters). Neither strategy nor budget
    changes an answer, only speed. `timeout` (seconds) is passed to `subprocess`; by default
    a call runs to completion.
    """

    def __init__(self, executable: Optional[Source] = None, *, workers: Optional[int] = None,
                 catalog: Optional[Source] = None, import_dir: Optional[Source] = None,
                 dl_profile: Optional[str] = None, swrl_profile: Optional[str] = None,
                 strategy: Optional[str] = None, budget: Union[str, Mapping[str, object], None] = None,
                 memory: Optional[str] = None, timeout: Optional[float] = None):
        self.executable = find_executable("sabrina-query", executable)
        self.workers = workers
        self.catalog = catalog
        self.import_dir = import_dir
        self.dl_profile = dl_profile
        self.swrl_profile = swrl_profile
        self.strategy = strategy
        self.budget = budget
        self.memory = memory
        self.timeout = timeout

    # -- plumbing -------------------------------------------------------------------------

    def _profile_args(self) -> list[str]:
        a: list[str] = []
        if self.catalog: a += ["--catalog", os.fspath(self.catalog)]
        if self.import_dir: a += ["--import-dir", os.fspath(self.import_dir)]
        if self.dl_profile: a += ["--dl-profile", self.dl_profile]
        if self.swrl_profile: a += ["--swrl-profile", self.swrl_profile]
        if self.memory: a += ["--memory", self.memory]
        return a

    def _engine_args(self) -> list[str]:
        a: list[str] = []
        if self.workers: a += ["--workers", str(self.workers)]
        if self.strategy: a += ["--strategy", self.strategy]
        if self.budget:
            b = self.budget if isinstance(self.budget, str) else ",".join(f"{k}={v}" for k, v in self.budget.items())
            a += ["--budget", b]
        return a

    @contextlib.contextmanager
    def _as_file(self, source: Source) -> Iterator[str]:
        if _is_path(source):
            yield os.fspath(source)
            return
        d = tempfile.mkdtemp(prefix="sabrina-")
        try:
            p = os.path.join(d, "ontology" + _guess_suffix(str(source)))
            Path(p).write_text(str(source), encoding="utf-8")
            yield p
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def _run(self, args: list[str], stdin: Optional[str] = None) -> tuple[dict, int, str]:
        p = subprocess.run([self.executable, *args], input=stdin, capture_output=True, text=True,
                           timeout=self.timeout)
        lines = [l for l in p.stdout.splitlines() if l.strip()]
        try:
            raw = json.loads(lines[-1])
        except (IndexError, json.JSONDecodeError):
            raw = {"verdict": "UNSUPPORTED", "lean_verified": False,
                   "reason": (p.stderr or p.stdout).strip() or f"sabrina-query exited with {p.returncode}"}
        return raw, p.returncode, p.stderr

    def _request(self, request: list, cls):
        raw, code, err = self._run(self._profile_args(), stdin=json.dumps(request))
        return check(cls(raw, code, err))

    # -- services -------------------------------------------------------------------------

    def classify(self, source: Source) -> Classification:
        """Consistency, unsatisfiable classes, the subsumption hierarchy and equivalences."""
        with self._as_file(source) as f:
            raw, code, err = self._run(["--classify", f, *self._profile_args(), *self._engine_args()])
        return check(Classification(raw, code, err))

    def realize(self, source: Source) -> Realization:
        """All and direct named types of every named individual."""
        return self._request(["sabrina-realize-v1", "python", self._text(source)], Realization)

    def materialize(self, source: Source, *, format: str = "ofn", inferred_only: bool = True,
                    all_inferred: bool = False, types_only: bool = False) -> Materialization:
        """The inferred ontology as text (`format`: `ofn`, `ttl` or `rdfxml`).

        By default only inferred axioms, with direct parents and types (`all_inferred` for the
        full closure; `types_only` to omit property assertions).
        """
        d = tempfile.mkdtemp(prefix="sabrina-")
        try:
            out = os.path.join(d, "inferred." + {"rdfxml": "owl"}.get(format, format))
            args = ["--format", format, "-o", out]
            if inferred_only: args.append("--inferred-only")
            if all_inferred: args.append("--all-inferred")
            if types_only: args.append("--types-only")
            with self._as_file(source) as f:
                raw, code, err = self._run(["--materialize", f, *args, *self._profile_args(), *self._engine_args()])
            text = Path(out).read_text(encoding="utf-8") if os.path.exists(out) else ""
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if raw.get("verdict") == "INCONSISTENT_ONTOLOGY":
            return Materialization(raw, code, err, text)
        return check(Materialization(raw, code, err, text))

    def is_consistent(self, source: Source) -> QueryResult:
        """`SATISFIABLE` or `INCONSISTENT_ONTOLOGY`; `.consistent` gives the boolean."""
        return self._request(["sabrina-ofn-query-v1", "python", self._text(source)], QueryResult)

    def entails(self, source: Source, axiom: str) -> QueryResult:
        """Whether `axiom` (OFN, e.g. `SubClassOf(:A :B)`; the ontology's prefixes apply) is entailed.

        `.entailed` is True or False; `.verdict` tells `REFUTED` (the negation is entailed)
        from `SENTENCE_INDEPENDENT`, which comes with a finite countermodel in `.raw`.
        """
        return self._request(["sabrina-ofn-query-v1", "python", self._text(source), axiom], QueryResult)

    def explain(self, source: Source, axiom: Optional[str] = None, *, max_justifications: int = 5) -> Explanation:
        """Minimal justifications of `axiom`, or of the inconsistency when `axiom` is None."""
        args = ["--max-justifications", str(max_justifications)]
        if axiom is not None:
            args += ["--query", axiom]
        with self._as_file(source) as f:
            raw, code, err = self._run(["--explain", f, *args, *self._profile_args(), *self._engine_args()])
        return check(Explanation(raw, code, err))

    @staticmethod
    def _text(source: Source) -> str:
        return Path(source).read_text(encoding="utf-8") if _is_path(source) else str(source)
