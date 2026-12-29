# Changelog

## 0.2.1 (2026-12-29)

### Added

- **`memory=` on `Reasoner` and `Session`:** passes `--memory <size|none>` (e.g. `"4G"`, `"512M"`, `"none"`) to `sabrina-query` and `sabrina-session` so SABRINA trades speed for lower RAM in stages and exits cleanly with `UndecidedError` (`UNKNOWN`) instead of being OOM-killed.
- **`Result.text_verified`:** `True` when a single Lean proof (`Claim.ofText`) ties the answer directly to the raw `.ofn` input text.
- **`Result.ill_formed_literals`:** lists built-in OWL 2 literals outside their lexical space (W3C §5.7, e.g. `"300"^^xsd:byte`), for which SABRINA withdraws `lean_verified` and `text_verified` under the default profile (`dl_profile="owl2-dl-strict"` still raises `UnsupportedError`).

### Changed

- Bundles SABRINA v1.5.1 (was v1.5.0; [full changelog](https://github.com/TheHugoHypothesis/sabrina-reasoner/blob/main/CHANGELOG.md)):
  - **Memory budget and zero OOM kills** across all 6,936 benchmark ontologies (`15 → 0` OOMs, `6,788 → 6,799` solved).
  - **Stronger nominal, enumeration, and `HasKey` reasoning** directly in the coupled engine (wide-corpus nominals unsolved rate cut from `7.0%` to `4.5%`).
  - **Text-level `.ofn` proofs (`text_verified`)** and **complete `--explain`** over undefined datatypes and original invalid restrictions.
  - **Cleaner RDF handling:** annotated `owl:Axiom` reification lists map with zero unmapped triples, and ill-formed built-in literals are flagged under `ill_formed_literals`.

## 0.2.0 (2026-12-28)

### Added

- **`Result.warnings`:** parts of the document that OWL 2 does not allow, such as a malformed `xsd:pattern`, and how SABRINA read them. Such documents used to raise `UnsupportedError`. They are now answered without `lean_verified`; `dl_profile="owl2-dl-strict"` still refuses them.

### Changed

- Bundles SABRINA v1.5.0 (was v1.4.12; [full changelog](https://github.com/TheHugoHypothesis/sabrina-reasoner/blob/main/CHANGELOG.md)):
  - **Faster, with less memory.** Compared with v1.4.13 on 1,936 benchmark ontologies, it decides 1,906 instead of 1,895 in 60 s, in about half the time, and its highest memory use falls from 20.3 to 4.1 GiB.
  - **Reading functional syntax is proved** against the W3C grammar. Text that breaks the grammar now raises `UnsupportedError`; some of it used to be read, at times with a wrong meaning.
  - **Classification and consistency always answer** on rule-free ontologies that pass the strict OWL 2 DL checks, given enough time and memory. This is proved too.
  - **More answers with rules.** Large ontologies with SWRL rules are classified, and rules over data values that nobody asserted get exact answers where SABRINA used to say `UNKNOWN`.

## 0.1.10 (2026-12-19)

### Added

- **Pre-built wheels for four platforms**: Linux x86_64, macOS arm64, macOS x86_64 and Windows x86_64. Each wheel bundles the SABRINA binaries for its platform (SHA-256 verified from the release's `checksums.txt`). The source distribution continues to use a SABRINA found on `PATH`, for other platforms.

### Changed

- Bundles SABRINA v1.4.12:
  - Five ontologies that had regressed to timeouts between v1.4.8 and v1.4.11 are decided again (`ore_ont_4141`, `5544`, `10929`, `4572` through `hybrid-fast` in 1–13 s; `ore_ont_8737` in 18 s). The wider ABox-abstraction trigger of v1.4.11 reverted to the original v1.4.8 heuristic, and the modular EL-core engine now skips above 2 M axioms.
  - `subsumption_count` now reports the same number across every classification engine (entailed `(sub, sup)` pairs with satisfiable `sub`); hierarchies and `direct_parent_edges` were already identical.
  - Nightly benchmark 2026-12-19 on main: 1 869 / 1 936 decided (1 866 Lean-verified), −25 % total time versus the v1.4.11 baseline on the commonly decided ontologies.
- `sabrina.lock` now records the binaries for every supported platform. `sabrina_lock.py fetch <dir> [<platform>]` picks the host platform by default.

## 0.1.9 (2026-12-19)

### Changed

- Bundles SABRINA v1.4.11:
  - Release binaries built with profile-guided optimization and ThinLTO: classification about 12% faster, answers unchanged.
  - The Turtle and RDF/XML readers refuse invalid documents (both W3C RDF 1.1 syntax suites pass in full); an ontology file with, for example, spaces in a Turtle IRI now raises `UnsupportedError` with the parse error.
  - Ontologies that use a long prefix or individual IRI many times no longer need a copy of it per use (a fuzzing finding: over 12 GB for a 600 KB document).
  - Parser checks (W3C suites, round trips, fuzzing) run in CI and nightly.

## 0.1.8 (2026-12-18)

### Changed

- Bundles SABRINA v1.4.10:
  - `--materialize` completeness proved for sub-classes, types, same individuals, sub-object-properties and sub-data-properties, stated so that a missing axiom breaks it; with DL-safe rules also under inexact grounding (certified CEGAR route).
  - Inferred `SubDataPropertyOf` axioms are written, and `SubObjectPropertyOf` is direct-only by default (full closure with `all_inferred`).
  - Answers `UNKNOWN` instead of an unproved "consistent" where rules' data variables cannot be grounded exactly and consistency stays undecided.
  - Release binaries for macOS and Windows next to Linux (this wheel still bundles Linux x86_64).

### Added

- `UndecidedError`, raised when a classification, realization or materialization answers `UNKNOWN`; `QueryResult.consistent` is `None` for an `UNKNOWN` answer.
## 0.1.7 (2026-12-15)

### Changed

- Bundles SABRINA v1.4.9:
  - Certified EL-Core ⊥-locality modular classification (`ELCoreModular`) and certified positive-monotone object-property erasure (`univObjProp_erasure_exact`), classifying 70k–90k-class mostly-EL++ ontologies in 11–20 s at 1–3.4 GiB RSS.
  - Certified EL++ simple-ABox separation (`classifyCompactELWithSimpleABox`), `SubClassOf(C₁, ¬C₂)` EL++ normalization, and `ABoxAbstraction` `covered = true` short-circuit.
  - Ordered `xsd:decimal`/`xsd:float`/`xsd:double` interval pruning and $O(\log K)$-bit rational witnesses in `WiderData`, `Graph.lean` queue-detach >15× saturation speedup, and $O(\sum |S[\text{mid}]|)$ `ParallelEL` `directParents` (full ORE 2015 corpus: **1,854 / 1,920 = 96.56%** decided).

## 0.1.6 (2026-12-14)

### Changed

- Bundles SABRINA v1.4.8:
  - Unconditional `owl:real` official-semantics certification (`real_semantics_certified: true`) across all rule-free OWL 2 DL inputs and services (classification, realization, materialization, complex queries, consistency, explanations), including irrational facet bounds and custom datatypes.
  - Certified ABox abstraction with clash-guided lazy refinement for faster realization and materialization on large ABoxes.
  - Certified unrestricted `--classify` on SWRL rule ontologies (`classifyWithRulesV_unrestricted_correct`).

## 0.1.5 (2026-12-14)

### Changed

- Bundles SABRINA v1.4.7:
  - Certified symbolic data-variable SWRL reasoning (data-value CEGAR with per-instance roll-up), `owl:real` certification for complex queries and materialization, and derivation-log-checked global saturation.
  - All 6 extended-sample classification timeouts solved under 60 s (`ore_ont_16708`, `ore_ont_7668` Wine, `ore_ont_14012`, `ore_ont_16853`, `ore_ont_9540`, `ore_ont_9577` COSMO) plus faster tableau data-range caching and large-ABox coupled classification.
  - Kernel-verified OWL 2 RL + SWRL incremental DRed engine (`rl-incremental` mode in `Session`), broader model patching with a session witness pool, faster EL++ DRed, extended TBox class-level query lower bounds, and small-ABox SWRL stall fixes.

## 0.1.4 (2026-12-12)

### Changed

- Bundles SABRINA v1.4.6: ontologies whose role hierarchy is not regular no longer hang. The default profile decides them with the certified engines, and `owl2-dl-strict` rejects them in milliseconds.

## 0.1.3 (2026-12-12)

### Changed

- Bundles SABRINA v1.4.5: `Session` answers carry `real_semantics_certified`, so `.certified` is correct in sessions (it was always `False`), and they say `lean_verified: False` when SWRL grounding is not exact, as one-shot `Reasoner` calls do.

## 0.1.2 (2026-12-12)

### Added

- `Session(catalog=...)` and `Session.load(..., catalog=...)`: the documents an OASIS XML catalog names (Protégé's `catalog-v001.xml`) are sent as the session's imports, as `Reasoner(catalog=...)` resolves them. `read_catalog(path)` returns that map.
- `Materialization.save(path)` writes the rendered ontology.

### Changed

- Bundles SABRINA v1.4.4: classification, realization and materialization of ontologies with many individuals no longer stall (FPSO-BS: 14 s, 21 s and 22 s, certified; none finished before).

## 0.1.1 (2026-12-12)

### Fixed

- A file name that does not exist (`Reasoner().classify("pizza.owl")` outside its folder) was read as ontology text and failed with a parse error from SABRINA. A single-line string without ontology syntax (`(`, `<`, `@prefix`) is now always a path, and a missing file raises `FileNotFoundError` with the absolute path.

## 0.1.0 (2026-12-12)

First release.

- `Reasoner`: classification, realization, materialization, consistency, entailment and explanations through `sabrina-query`; paths or ontology text in any SABRINA input syntax.
- `Session`: incremental work through `sabrina-session`.
- Typed results with `lean_verified`, `real_semantics_certified` and `certified`; `UnsupportedError` and `RejectedError` for responses without an answer.
- `sabrina.owlready.sync_reasoner_sabrina`: a drop-in owlready2 reasoner (classes, equivalences, unsatisfiable classes, types, object and data property values, SWRL rules from `Imp`).
- Linux x86_64 wheels bundle the SABRINA binaries pinned in `sabrina.lock`, verified by SHA-256 and built reproducibly.
