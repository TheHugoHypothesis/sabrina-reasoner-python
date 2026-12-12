# Changelog

## 0.1.1 (unreleased)

### Fixed

- A file name that does not exist (`Reasoner().classify("pizza.owl")` outside its folder) was read as ontology text and failed with a parse error from SABRINA. A single-line string without ontology syntax (`(`, `<`, `@prefix`) is now always a path, and a missing file raises `FileNotFoundError` with the absolute path.

## 0.1.0 (2026-12-12)

First release.

- `Reasoner`: classification, realization, materialization, consistency, entailment and explanations through `sabrina-query`; paths or ontology text in any SABRINA input syntax.
- `Session`: incremental work through `sabrina-session`.
- Typed results with `lean_verified`, `real_semantics_certified` and `certified`; `UnsupportedError` and `RejectedError` for responses without an answer.
- `sabrina.owlready.sync_reasoner_sabrina`: a drop-in owlready2 reasoner (classes, equivalences, unsatisfiable classes, types, object and data property values, SWRL rules from `Imp`).
- Linux x86_64 wheels bundle the SABRINA binaries pinned in `sabrina.lock`, verified by SHA-256 and built reproducibly.
