# Changelog

## 0.1.0 (unreleased)

First release.

- `Reasoner`: classification, realization, materialization, consistency, entailment and explanations through `sabrina-query`; paths or ontology text in any SABRINA input syntax.
- `Session`: incremental work through `sabrina-session`.
- Typed results with `lean_verified`, `real_semantics_certified` and `certified`; `UnsupportedError` and `RejectedError` for responses without an answer.
- `sabrina.owlready.sync_reasoner_sabrina`: a drop-in owlready2 reasoner (classes, equivalences, unsatisfiable classes, types, object and data property values, SWRL rules from `Imp`).
- Linux x86_64 wheels bundle the SABRINA binaries pinned in `sabrina.lock`, verified by SHA-256 and built reproducibly.
