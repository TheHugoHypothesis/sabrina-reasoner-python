"""Typed views of SABRINA's JSON responses (`sabrina-result-v1`)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional


class SabrinaError(RuntimeError):
    """A response that carries no answer. `result` is the full response."""

    def __init__(self, message: str, result: "Result"):
        super().__init__(message)
        self.result = result


class UnsupportedError(SabrinaError):
    """`UNSUPPORTED`: parse error, invalid option, or input outside the admitted fragment."""


class RejectedError(SabrinaError):
    """`REJECTED`: an engine's evidence failed the Kernel check; nothing is claimed. Please report it."""


class UndecidedError(SabrinaError):
    """`UNKNOWN` for a classification, realization or materialization: no answer was proved, for
    example because rules ground data variables inexactly and consistency stayed undecided
    (see `.reason`)."""


@dataclass
class Result:
    """One response. `raw` is the JSON object as SABRINA printed it."""

    raw: dict
    exit_code: int = 0
    stderr: str = ""

    @property
    def verdict(self) -> str:
        return self.raw.get("verdict", "")

    @property
    def lean_verified(self) -> bool:
        """The answer came from a proved engine or a certificate a proved checker accepted."""
        return bool(self.raw.get("lean_verified", False))

    @property
    def text_verified(self) -> bool:
        """True when a single Lean proof (`Claim.ofText`) ties the answer directly to the raw
        `.ofn` input text (self-contained `.ofn` with no imports or permissive rewrites)."""
        return bool(self.raw.get("text_verified", False))

    @property
    def real_semantics_certified(self) -> bool:
        """A theorem states the answer under the official OWL 2 datatype map (`owl:real` included)."""
        return bool(self.raw.get("real_semantics_certified", False))

    @property
    def certified(self) -> bool:
        """Both guarantees: checked in Lean and exact under the official OWL 2 semantics."""
        return self.lean_verified and self.real_semantics_certified

    @property
    def reason(self) -> Optional[str]:
        return self.raw.get("reason")

    @property
    def warnings(self) -> list[str]:
        """Parts of the document that SABRINA could not take literally, such as a datatype restriction
        OWL 2 does not allow, and how it read them. The answer is about that reading, so it is not
        `lean_verified`; `dl_profile="owl2-dl-strict"` refuses such documents instead."""
        return list(self.raw.get("warnings", []))

    @property
    def ill_formed_literals(self) -> list[str]:
        """Built-in OWL 2 literals outside their lexical space (W3C §5.7), such as
        `"300"^^<...#byte>`. When non-empty under the default profile, `lean_verified` and
        `text_verified` are False; `dl_profile="owl2-dl-strict"` refuses the document instead."""
        return list(self.raw.get("ill_formed_literals", []))

    def __getitem__(self, key: str) -> Any:
        return self.raw[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.raw.get(key, default)

    def __repr__(self) -> str:
        return (f"{type(self).__name__}(verdict={self.verdict!r}, lean_verified={self.lean_verified}, "
                f"real_semantics_certified={self.real_semantics_certified})")


@dataclass(repr=False)
class Classification(Result):
    @property
    def _c(self) -> dict:
        return self.raw.get("classification", {})

    @property
    def consistent(self) -> bool:
        return self.verdict != "INCONSISTENT_ONTOLOGY" and bool(self._c.get("consistent", True))

    @property
    def classes(self) -> list[str]:
        return list(self._c.get("classes", []))

    @property
    def direct_parents(self) -> dict[str, list[str]]:
        return dict(self._c.get("direct_parents", {}))

    @property
    def equivalences(self) -> list[list[str]]:
        """Groups of equivalent named classes (singletons included)."""
        return [list(g) for g in self._c.get("equivalences", [])]

    @property
    def unsatisfiable(self) -> list[str]:
        return list(self._c.get("unsatisfiable", []))

    @property
    def subsumptions(self) -> list[tuple[str, str]]:
        """Every entailed `(sub, super)` pair between named classes, reflexive pairs included."""
        return [tuple(p) for p in self._c.get("subsumptions", [])]


@dataclass(repr=False)
class Realization(Result):
    @property
    def consistent(self) -> bool:
        return self.verdict != "INCONSISTENT_ONTOLOGY" and bool(self.raw.get("realization", {}).get("consistent", True))

    @property
    def types(self) -> dict[str, list[str]]:
        """Individual IRI → every named class it is entailed to belong to."""
        return {e["individual"]: list(e.get("all_types", [])) for e in self.raw.get("realization", {}).get("entries", [])}

    @property
    def direct_types(self) -> dict[str, list[str]]:
        return {e["individual"]: list(e.get("direct_types", [])) for e in self.raw.get("realization", {}).get("entries", [])}


@dataclass(repr=False)
class Materialization(Result):
    text: str = ""
    """The rendered ontology (OFN, Turtle or RDF/XML)."""

    def save(self, path: "os.PathLike[str] | str") -> None:
        """Write the rendered ontology to `path` (UTF-8)."""
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.text)

    @property
    def consistent(self) -> bool:
        return self.verdict != "INCONSISTENT_ONTOLOGY"


@dataclass(repr=False)
class QueryResult(Result):
    @property
    def consistent(self) -> Optional[bool]:
        """False if the ontology is inconsistent, None if undecided (`UNKNOWN`), True otherwise."""
        if self.verdict == "UNKNOWN":
            return None
        return self.verdict != "INCONSISTENT_ONTOLOGY"

    @property
    def entailed(self) -> Optional[bool]:
        """True if entailed, False if not (refuted or independent), None if undecided.

        An inconsistent ontology entails everything, so it gives True.
        """
        v = self.verdict
        if v in ("ENTAILED", "INCONSISTENT_ONTOLOGY"):
            return True
        if v in ("REFUTED", "SENTENCE_INDEPENDENT"):
            return False
        return None


@dataclass(repr=False)
class Explanation(Result):
    @property
    def justifications(self) -> list[list[str]]:
        """Minimal sets of axioms (OFN) that entail the query, or that are inconsistent."""
        return [list(j) for j in self.raw.get("justifications", [])]

    @property
    def entailed(self) -> Optional[bool]:
        if "entailed" in self.raw:
            return bool(self.raw["entailed"])
        if self.verdict == "NOT_ENTAILED":
            return False
        return None

    @property
    def inconsistent(self) -> Optional[bool]:
        if "inconsistent" in self.raw:
            return bool(self.raw["inconsistent"])
        if self.verdict == "SATISFIABLE":
            return False
        return None


def check(result: Result) -> Result:
    """Raise for responses without an answer (`UNSUPPORTED`, `REJECTED`, and `UNKNOWN` for a
    classification, realization or materialization); return the rest. An `UNKNOWN` query or
    explanation is returned: its `entailed` / `consistent` / `inconsistent` give None."""
    if result.verdict == "UNKNOWN" and isinstance(result, (Classification, Realization, Materialization)):
        raise UndecidedError(f"SABRINA: UNKNOWN ({result.reason or 'no answer was proved'})", result)
    if result.verdict == "UNSUPPORTED":
        raise UnsupportedError(f"SABRINA: UNSUPPORTED ({result.reason or 'no reason given'})", result)
    if result.verdict == "REJECTED":
        raise RejectedError(f"SABRINA: REJECTED ({result.reason or 'evidence failed checking'})", result)
    return result
