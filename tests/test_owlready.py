"""`sync_reasoner_sabrina` on owlready2 worlds."""
import pytest

owlready2 = pytest.importorskip("owlready2")
import sabrina

try:
    sabrina.find_executable("sabrina-query")
except sabrina.ExecutableNotFound:  # pragma: no cover
    pytest.skip("SABRINA binaries not found", allow_module_level=True)

from owlready2 import (AllDisjoint, DataProperty, FunctionalProperty, Imp, ObjectProperty, Thing, World,
                       OwlReadyInconsistentOntologyError)
from sabrina.owlready import sync_reasoner_sabrina


@pytest.fixture
def world():
    w = World()
    yield w
    w.close()


def _build(world):
    onto = world.get_ontology("http://example.org/t#")
    with onto:
        class Animal(Thing): pass
        class Person(Thing): pass
        class hasAge(DataProperty, FunctionalProperty): range = [int]
        class category(DataProperty): range = [str]
        class owns(ObjectProperty): domain = [Person]
        class ownedBy(ObjectProperty): inverse_property = owns
        class Pet(Animal): equivalent_to = [Animal & ownedBy.some(Person)]
        class Senior(Person): pass
        Senior.is_a.append(category.value("senior"))
        class Robot(Thing): pass
        class Cyborg(Person, Robot): pass
        AllDisjoint([Person, Robot])
        class Adult(Person): pass
        class Grown(Thing): equivalent_to = [Adult]
        Imp().set_as_rule("Person(?p), hasAge(?p, ?a), greaterThan(?a, 64) -> Senior(?p)")
        ann = Person("ann", hasAge=70)
        rex = Animal("rex")
        ann.owns = [rex]
    return onto


def test_sync_reasoner(world):
    onto = _build(world)
    with onto:
        res = sync_reasoner_sabrina(world, infer_property_values=True, infer_data_property_values=True, debug=0)
    assert res.lean_verified and res.real_semantics_certified
    assert onto.rex.is_a == [onto.Pet]
    assert onto.ann.is_a == [onto.Senior]
    assert onto.rex.ownedBy == [onto.ann]
    assert onto.ann.category == ["senior"]
    assert onto.Cyborg in list(world.inconsistent_classes())
    assert onto.Adult in onto.Grown.equivalent_to


def test_inconsistent(world):
    onto = _build(world)
    onto.ann.is_a.append(onto.Robot)
    with pytest.raises(OwlReadyInconsistentOntologyError):
        sync_reasoner_sabrina(world, debug=0)
