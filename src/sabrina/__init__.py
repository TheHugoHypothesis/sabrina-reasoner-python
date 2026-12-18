"""Python client for SABRINA, a kernel-verified OWL 2 DL and DL-safe SWRL reasoner.

- `Reasoner`: one-shot classification, realization, materialization, consistency,
  entailment and explanations (`sabrina-query`).
- `Session`: a long-running session for incremental work on one ontology (`sabrina-session`).
- `sabrina.owlready.sync_reasoner_sabrina`: SABRINA as an owlready2 reasoner
  (`pip install 'sabrina-reasoner[owlready2]'`).

Every result carries `lean_verified` (proved engine or checked certificate) and
`real_semantics_certified` (exact under the official OWL 2 datatype map).
"""
from ._exe import ExecutableNotFound, find_executable
from .reasoner import Reasoner
from .result import (Classification, Explanation, Materialization, QueryResult, Realization, RejectedError,
                     Result, SabrinaError, UndecidedError, UnsupportedError)
from .session import Session, read_catalog
from ._version import SABRINA_VERSION, __version__

__all__ = [
    "Reasoner", "Session", "read_catalog", "Result", "Classification", "Realization", "Materialization", "QueryResult",
    "Explanation", "SabrinaError", "UnsupportedError", "RejectedError", "UndecidedError", "ExecutableNotFound",
    "find_executable", "__version__", "SABRINA_VERSION",
]
