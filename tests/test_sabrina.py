"""Tests against real SABRINA binaries (SABRINA_BIN_DIR, the bundled ones, or PATH)."""
import pytest

import sabrina
from sabrina import Reasoner, Session, UndecidedError, UnsupportedError

try:
    sabrina.find_executable("sabrina-query")
    sabrina.find_executable("sabrina-session")
except sabrina.ExecutableNotFound:  # pragma: no cover
    pytest.skip("SABRINA binaries not found", allow_module_level=True)

EX = "http://example.org/a#"
ANIMALS = f"""Prefix(:=<{EX}>)
Ontology(<http://example.org/a>
  SubClassOf(:Dog :Mammal)
  SubClassOf(:Mammal :Animal)
  EquivalentClasses(:Pet ObjectSomeValuesFrom(:ownedBy :Person))
  InverseObjectProperties(:ownedBy :owns)
  DisjointClasses(:Dog :Cat)
  SubClassOf(:Weird ObjectIntersectionOf(:Dog :Cat))
  ClassAssertion(:Dog :fido)
  ClassAssertion(:Person :ann)
  ObjectPropertyAssertion(:owns :ann :fido)
)"""
INCONSISTENT = f"""Prefix(:=<{EX}>)
Ontology( DisjointClasses(:Dog :Cat) ClassAssertion(:Dog :x) ClassAssertion(:Cat :x) )"""


@pytest.fixture(scope="module")
def r():
    return Reasoner(workers=4)


def test_classify(r):
    c = r.classify(ANIMALS)
    assert c.verdict == "CLASSIFIED" and c.consistent and c.certified
    assert c.direct_parents[EX + "Dog"] == [EX + "Mammal"]
    assert (EX + "Dog", EX + "Animal") in c.subsumptions
    assert c.unsatisfiable == [EX + "Weird"]


def test_classify_path(r, tmp_path):
    p = tmp_path / "animals.ofn"
    p.write_text(ANIMALS)
    assert r.classify(p).direct_parents[EX + "Mammal"] == [EX + "Animal"]
    assert r.classify(str(p)).consistent


def test_realize(r):
    real = r.realize(ANIMALS)
    assert set(real.types[EX + "fido"]) >= {EX + "Dog", EX + "Mammal", EX + "Animal", EX + "Pet"}
    assert EX + "Pet" in real.direct_types[EX + "fido"]


def test_materialize(r):
    m = r.materialize(ANIMALS)
    assert m.verdict == "MATERIALIZED" and m.lean_verified
    assert f"ClassAssertion(<{EX}Pet> <{EX}fido>)" in m.text
    assert f"ObjectPropertyAssertion(<{EX}ownedBy> <{EX}fido> <{EX}ann>)" in m.text


def test_entails(r):
    assert r.entails(ANIMALS, "ClassAssertion(:Animal :fido)").entailed is True
    q = r.entails(ANIMALS, "SubClassOf(:Animal :Dog)")
    assert q.entailed is False and q.verdict == "SENTENCE_INDEPENDENT"
    assert r.entails(ANIMALS, "ClassAssertion(:Cat :fido)").verdict == "REFUTED"


def test_consistency(r):
    assert r.is_consistent(ANIMALS).consistent
    assert not r.is_consistent(INCONSISTENT).consistent
    assert not r.classify(INCONSISTENT).consistent
    assert not r.materialize(INCONSISTENT).consistent


def test_explain(r):
    e = r.explain(ANIMALS, "SubClassOf(:Dog :Animal)")
    assert e.entailed and len(e.justifications) == 1 and len(e.justifications[0]) == 2
    e = r.explain(INCONSISTENT)
    assert e.inconsistent and len(e.justifications[0]) == 3


def test_unsupported(r):
    with pytest.raises(UnsupportedError):
        r.classify("Prefix(:=<http://e.org/>) Ontology( SubClassOf(:A )")


# Inconsistent under the rule semantics: a's dF-value is above 5 (range of r), the rule copies it
# into s, and dF is disjoint from s. The value is asserted nowhere, so SABRINA has to search over
# the values it may have (it answered UNKNOWN before v1.4.13).
OPEN_VALUE = f"""Prefix(:=<{EX}>)
Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)
Prefix(owl:=<http://www.w3.org/2002/07/owl#>)
Ontology(
  Declaration(Class(:C)) Declaration(DataProperty(:r)) Declaration(DataProperty(:s))
  Declaration(DataProperty(:dF)) Declaration(NamedIndividual(:a))
  EquivalentClasses(owl:Thing ObjectOneOf(:a))
  DataPropertyRange(:r DatatypeRestriction(xsd:integer xsd:minExclusive "5"^^xsd:integer))
  DataPropertyAssertion(:r :a "7"^^xsd:integer)
  SubDataPropertyOf(:dF :r) DisjointDataProperties(:dF :s)
  ClassAssertion(DataSomeValuesFrom(:dF rdfs:Literal) _:w)
  DLSafeRule(Body(DataPropertyAtom(:r Variable(<urn:swrl#x>) Variable(<urn:swrl#v>))
      BuiltInAtom(<http://www.w3.org/2003/11/swrlb#greaterThan> Variable(<urn:swrl#v>) "5"^^xsd:integer))
    Head(DataPropertyAtom(:s Variable(<urn:swrl#x>) Variable(<urn:swrl#v>))))
)"""


def test_open_value(r):
    c = r.classify(OPEN_VALUE)
    assert not c.consistent and c.lean_verified


# No integer has the square 2, but the search only knows linear consequences of a product.
UNDECIDED = f"""Prefix(:=<{EX}>)
Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)
Prefix(swrlb:=<http://www.w3.org/2003/11/swrlb#>)
Ontology(
  Declaration(Class(:Big)) Declaration(DataProperty(:p)) Declaration(DataProperty(:size))
  Declaration(NamedIndividual(:a))
  ClassAssertion(DataSomeValuesFrom(:p xsd:integer) :a)
  DLSafeRule(Body(DataPropertyAtom(:p Variable(:x) Variable(:v))
      BuiltInAtom(swrlb:multiply Variable(:w) Variable(:v) Variable(:v)))
    Head(DataPropertyAtom(:size Variable(:x) Variable(:w))))
  DataPropertyRange(:size DataOneOf("2"^^xsd:integer))
  SubClassOf(DataSomeValuesFrom(:size xsd:integer) :Big)
)"""


def test_undecided(r):
    with pytest.raises(UndecidedError) as e:
        r.classify(UNDECIDED)
    assert "grounding" in (e.value.result.reason or "")
    with pytest.raises(UndecidedError):
        r.materialize(UNDECIDED)


# OWL 2 does not allow the pattern "[a": it is no regular expression.
BAD_PATTERN = f"""Prefix(:=<{EX}>)
Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)
Ontology(
  Declaration(Class(:A)) Declaration(Class(:B)) Declaration(DataProperty(:p))
  SubClassOf(:A :B)
  SubClassOf(:A DataSomeValuesFrom(:p DatatypeRestriction(xsd:string xsd:pattern "[a"^^xsd:string)))
)"""


def test_warnings(r):
    c = r.classify(BAD_PATTERN)
    assert (EX + "A", EX + "B") in c.subsumptions
    assert len(c.warnings) == 1 and "pattern" in c.warnings[0] and not c.lean_verified
    assert r.classify(ANIMALS).warnings == []
    with pytest.raises(UnsupportedError):
        Reasoner(dl_profile="owl2-dl-strict").classify(BAD_PATTERN)


def test_session():
    with Session() as s:
        assert s.load(ANIMALS)["ok"]
        aid = s.add("ClassAssertion(:Cat :tom)")
        assert s.entails("ClassAssertion(:Cat :tom)").entailed
        bad = s.add("ClassAssertion(:Dog :tom)")
        assert not s.is_consistent().consistent
        assert len(s.explain().justifications) >= 1
        s.retract(bad)
        assert s.is_consistent().consistent
        assert (EX + "Dog", EX + "Animal") in s.classify().subsumptions
        assert EX + "Cat" in s.realize().types[EX + "tom"]
        s.retract(aid)
        assert s.status()["ok"]


def test_materialization_save(tmp_path):
    m = Reasoner(workers=4).materialize(ANIMALS)
    out = tmp_path / "inferred.ofn"
    m.save(out)
    assert out.read_text(encoding="utf-8") == m.text


def test_session_catalog(tmp_path):
    from sabrina import Session, read_catalog
    (tmp_path / "base.ofn").write_text(
        "Prefix(:=<http://e.org/>)\nOntology(<http://e.org/base>\n SubClassOf(:Dog :Mammal)\n)\n")
    (tmp_path / "catalog-v001.xml").write_text(
        '<?xml version="1.0"?>\n<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">\n'
        '  <uri name="http://e.org/base" uri="base.ofn"/>\n</catalog>\n')
    assert set(read_catalog(tmp_path / "catalog-v001.xml")) == {"http://e.org/base"}
    main = ("Prefix(:=<http://e.org/>)\nOntology(<http://e.org/main>\n Import(<http://e.org/base>)\n"
            " ClassAssertion(:Dog :rex)\n)\n")
    with Session(catalog=tmp_path / "catalog-v001.xml") as s:
        s.load(main)
        assert s.entails("ClassAssertion(<http://e.org/Mammal> <http://e.org/rex>)").entailed
