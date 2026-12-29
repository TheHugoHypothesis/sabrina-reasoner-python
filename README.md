# sabrina-reasoner (Python)

Python client for [SABRINA](https://github.com/TheHugoHypothesis/sabrina-reasoner), a verified reasoner for OWL 2 DL ontologies and DL-safe SWRL rules, written in Lean 4. Every answer says what guarantees it carries:

- `lean_verified`: it came from an engine proved correct in Lean, or from a certificate a proved checker accepted.
- `text_verified`: a single Lean proof ties the answer directly to the raw `.ofn` input text.
- `real_semantics_certified`: a theorem states it under the official OWL 2 Direct Semantics with the OWL 2 datatype map (`owl:real` included).
- `certified`: `lean_verified` and `real_semantics_certified`.

## Install

```sh
pip install sabrina-reasoner              # the wheel bundles SABRINA for your platform
pip install 'sabrina-reasoner[owlready2]' # with the owlready2 integration
```

Pre-built wheels bundle the SABRINA binaries (SHA-256 verified) for:

- Linux x86_64 (glibc ≥ 2.17, GMP, libuv and the C++ runtime linked statically)
- macOS arm64 (Apple Silicon, macOS 11+)
- macOS x86_64 (Intel, macOS 10.13+)
- Windows x86_64

On any other platform `pip` installs the source distribution, which has no binaries: build SABRINA from source (<https://github.com/TheHugoHypothesis/sabrina-reasoner>), or download a release binary and point the client at it with `SABRINA_BIN_DIR` (a directory holding `sabrina-query` and `sabrina-session`), `SABRINA_QUERY` / `SABRINA_SESSION`, or put them on `PATH`. SABRINA releases: <https://github.com/TheHugoHypothesis/sabrina-reasoner/releases>.

## One-shot reasoning

Every method takes a path or the ontology text (Functional Syntax, Turtle, N-Triples or RDF/XML).

```python
from sabrina import Reasoner

r = Reasoner(workers=16)                      # also: memory="4G", catalog=, import_dir=, dl_profile=, swrl_profile=
c = r.classify("pizza.owl")
c.consistent, c.unsatisfiable, c.direct_parents, c.equivalences, c.subsumptions
c.lean_verified, c.text_verified, c.real_semantics_certified
c.warnings, c.ill_formed_literals             # permissive-mode diagnostics (withdraw lean_verified)

r.realize("abox.ttl").types                   # individual -> every entailed named class
r.materialize("abox.ttl").text                # inferred axioms (OFN; format="ttl" / "rdfxml")
r.materialize("abox.ttl", format="ttl").save("inferred.ttl")
r.is_consistent("abox.ttl").consistent
q = r.entails("abox.ttl", "SubClassOf(:Dog :Animal)")
q.entailed, q.verdict                         # True/False; ENTAILED, REFUTED or SENTENCE_INDEPENDENT
r.explain("abox.ttl", "SubClassOf(:Dog :Animal)").justifications   # minimal axiom sets
r.explain("broken.owl").justifications        # why it is inconsistent
```

Queries are OWL 2 Functional-Style axioms; the ontology's prefixes apply. Responses with no answer raise `UnsupportedError` (parse error, invalid option, input outside the supported fragment; see `.reason`) `RejectedError` (an engine's evidence failed the proof checker: please report it), or `UndecidedError` (a classification, realization or materialization answered `UNKNOWN`: no answer was proved, for example with rules whose data variables cannot be grounded exactly). An undecided query gives `None` for `entailed` and `consistent`. The full JSON response is in `.raw`.

## Sessions

For many queries against one ontology, a session keeps the prepared ontology, its consistency verdict and a verified model between calls:

```python
from sabrina import Session

with Session(catalog="catalog-v001.xml") as s:   # imports resolved like Reasoner(catalog=...)
    s.load("fpso.owl")
    fid = s.add("ClassAssertion(:Separator :v101)")
    s.entails("ClassAssertion(:Equipment :v101)").entailed
    s.retract(fid)
    s.classify(), s.realize(), s.explain(), s.status()
```

## owlready2

`sync_reasoner_sabrina` is a drop-in for owlready2's `sync_reasoner` (HermiT) and `sync_reasoner_pellet`: the same arguments and the same effect on your Python objects, plus SABRINA's guarantees as the return value.

```python
from owlready2 import *
from sabrina.owlready import sync_reasoner_sabrina

onto = get_ontology("pizza.owl").load()
with onto:
    res = sync_reasoner_sabrina(infer_property_values=True, infer_data_property_values=True)
print(res.lean_verified, res.real_semantics_certified)
list(default_world.inconsistent_classes())
```

SWRL rules written with owlready2's `Imp` are reasoned with, built-ins included. An inconsistent ontology raises `OwlReadyInconsistentOntologyError`.

## Versions and reproducibility

This package has its own version. `src/sabrina/sabrina.lock` pins the SABRINA release it is built and tested against, with the SHA-256 of each binary; `sabrina.SABRINA_VERSION` reports it at run time.

- Wheels bundle exactly the locked bytes: `scripts/sabrina_lock.py fetch` downloads the release assets and refuses any hash mismatch, and nothing is rebuilt or re-stripped.
- Builds are reproducible: build tools are pinned and `SOURCE_DATE_EPOCH` is the commit time, so the same commit gives byte-identical wheel and sdist. CI builds twice and compares hashes.
- Each release carries a build-provenance attestation and a `SHA256SUMS` file, and is published to PyPI by trusted publishing (no stored token).
- A daily workflow (`sabrina-update.yml`) locks each new SABRINA release, runs the tests against its binaries, and opens a pull request.

```sh
python scripts/sabrina_lock.py show            # the pinned release and hashes
python scripts/sabrina_lock.py fetch bin/      # download and verify the binaries
SABRINA_BIN_DIR=bin python -m pytest tests     # tests against them
scripts/build_wheel.sh dist                    # wheel + sdist, reproducibly
```
