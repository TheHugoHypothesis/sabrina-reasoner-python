"""SABRINA as an owlready2 reasoner: `sync_reasoner_sabrina`.

Drop-in for owlready2's `sync_reasoner_hermit` / `sync_reasoner_pellet`::

    from owlready2 import *
    from sabrina.owlready import sync_reasoner_sabrina

    with onto:
        result = sync_reasoner_sabrina(infer_property_values=True)
    result.lean_verified, result.real_semantics_certified

It saves the world to N-Triples, runs one `sabrina-query --materialize --inferred-only`, and
applies the inferred parents, equivalences, types and property values through owlready2's own
functions, so the Python objects change exactly as with HermiT or Pellet. Unlike them, it
returns SABRINA's guarantees for the answer.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import time
from collections import defaultdict
from typing import Optional

try:
    import owlready2
    from owlready2 import Ontology, OwlReadyInconsistentOntologyError, World
    from owlready2 import reasoning as _r
    from owlready2.base import owl_imports, owl_nothing
    from owlready2.namespace import CURRENT_NAMESPACES
except ImportError as e:  # pragma: no cover
    raise ImportError("sabrina.owlready needs owlready2: pip install 'sabrina-reasoner[owlready2]'") from e

from .reasoner import Reasoner
from .result import Materialization

__all__ = ["sync_reasoner_sabrina"]

_OWL = "http://www.w3.org/2002/07/owl#"
_XSD = "http://www.w3.org/2001/XMLSchema#"
_IRI = r"<([^>]+)>"
_SUB = re.compile(r"^\s*SubClassOf\(%s %s\)\s*$" % (_IRI, _IRI), re.M)
_EQ = re.compile(r"^\s*EquivalentClasses\(((?:<[^>]+>\s*)+)\)\s*$", re.M)
_TYPE = re.compile(r"^\s*ClassAssertion\(%s %s\)\s*$" % (_IRI, _IRI), re.M)
_SUBPROP = re.compile(r"^\s*Sub(Object|Data)PropertyOf\(%s %s\)\s*$" % (_IRI, _IRI), re.M)
_OPA = re.compile(r"^\s*ObjectPropertyAssertion\(%s %s %s\)\s*$" % (_IRI, _IRI, _IRI), re.M)
_DPA = re.compile(r'^\s*DataPropertyAssertion\(%s %s "((?:[^"\\]|\\.)*)"(?:\^\^(?:<([^>]+)>|([A-Za-z][\w.-]*):([\w.-]+))|@([A-Za-z0-9-]+))?\)\s*$' % (_IRI, _IRI), re.M)
_PREFIX = re.compile(r"^Prefix\(([\w.-]*):=<([^>]+)>\)", re.M)


def _world_and_ontology(x):
    if isinstance(x, World): world = x
    elif isinstance(x, Ontology): world = x.world
    elif isinstance(x, list): world = x[0].world
    else: world = owlready2.default_world
    if isinstance(x, Ontology): ontology = x
    elif CURRENT_NAMESPACES.get(): ontology = CURRENT_NAMESPACES.get()[-1].ontology
    else: ontology = world.get_ontology(_r._INFERRENCES_ONTOLOGY)
    return world, ontology


def sync_reasoner_sabrina(x=None, infer_property_values: bool = False, infer_data_property_values: bool = False,
                          debug: int = 1, keep_tmp_file: bool = False, reasoner: Optional[Reasoner] = None,
                          **reasoner_options) -> Materialization:
    """Reason over `x` (a World, an Ontology, a list of ontologies, or the default world).

    Inferred facts are added to the ontology in a `with onto:` block, or to owlready2's
    inferences ontology, as with HermiT and Pellet. Raises `OwlReadyInconsistentOntologyError`
    on an inconsistent ontology. Returns SABRINA's response (`lean_verified`,
    `real_semantics_certified`, ...). `reasoner_options` (e.g. `workers=16`,
    `swrl_profile="swrltab"`) configure the `Reasoner` when none is given.
    """
    world, ontology = _world_and_ontology(x)
    reasoner = reasoner or Reasoner(**reasoner_options)
    infer_props = infer_property_values or infer_data_property_values

    locked = world.graph.has_write_lock()
    if locked: world.graph.release_write_lock()  # not needed while reasoning
    tmpdir = tempfile.mkdtemp(prefix="sabrina-owlready-")
    try:
        src = os.path.join(tmpdir, "world.nt")
        def save_filter(graph, s, p, o, d): return p != owl_imports
        with open(src, "wb") as f:
            if isinstance(x, list):
                for o in x: o.save(f, format="ntriples", filter=save_filter, commit=False)
            else:
                world.save(f, format="ntriples", filter=save_filter)
        if debug:
            print("* Owlready2 * Running SABRINA...", file=sys.stderr)
            t0 = time.time()
        result = reasoner.materialize(src, format="ofn", inferred_only=True, types_only=not infer_props)
        if debug:
            print("* Owlready2 * SABRINA took %.3f seconds: %s (lean_verified=%s, real_semantics_certified=%s)"
                  % (time.time() - t0, result.verdict, result.lean_verified, result.real_semantics_certified),
                  file=sys.stderr)
            if debug > 1:
                print(result.text, file=sys.stderr)
    finally:
        if keep_tmp_file:
            print("* Owlready2 * SABRINA input kept in %s" % tmpdir, file=sys.stderr)
        else:
            shutil.rmtree(tmpdir, ignore_errors=True)
        if locked: world.graph.acquire_write_lock()

    if result.verdict == "INCONSISTENT_ONTOLOGY":
        raise OwlReadyInconsistentOntologyError()
    _apply(world, ontology, result.text, debug, infer_property_values, infer_data_property_values)
    if debug:
        print("* Owlready * (NB: only changes on entities loaded in Python are shown, other changes are done but not listed)",
              file=sys.stderr)
    return result


def _apply(world, ontology, text: str, debug: int, infer_obj: bool, infer_data: bool) -> None:
    ab = ontology._abbreviate
    new_parents, new_equivs, entity_2_type = defaultdict(list), defaultdict(list), {}

    # As with HermiT, an unsatisfiable class is reported as equivalent to owl:Nothing only;
    # SABRINA also lists it under every class, which owlready2 must not reparent.
    unsat = {c for c, p in _SUB.findall(text) if p == _OWL + "Nothing"}
    for c in unsat:
        if c.startswith(_OWL): continue
        new_equivs[ab(c)].append(owl_nothing)
        entity_2_type[ab(c)] = "class"
    for c, p in _SUB.findall(text):
        if c in unsat or c.startswith(_OWL) or p.startswith(_OWL): continue
        new_parents[ab(c)].append(ab(p))
        entity_2_type[ab(c)] = "class"
    for group in _EQ.findall(text):
        iris = [i for i in re.findall(_IRI, group) if not i.startswith(_OWL)]
        for a in iris:
            for b in iris:
                if a != b:
                    new_equivs[ab(a)].append(ab(b))
                    entity_2_type[ab(a)] = "class"
    for kind, c, p in _SUBPROP.findall(text):
        if c.startswith(_OWL) or p.startswith(_OWL): continue
        new_parents[ab(c)].append(ab(p))
        entity_2_type[ab(c)] = "object_property" if kind == "Object" else "data_property"
    for c, i in _TYPE.findall(text):
        if c.startswith(_OWL): continue
        new_parents[ab(i)].append(ab(c))
        entity_2_type[ab(i)] = "individual"

    _r._apply_reasoning_results(world, ontology, debug, new_parents, new_equivs, entity_2_type)

    if infer_obj:
        rels = []
        for p, a, b in _OPA.findall(text):
            prop = world[p]
            if prop is None: continue
            sa, sb = ontology._abbreviate(a, False), ontology._abbreviate(b, False)
            if sa is None or sb is None or world._has_obj_triple_spo(sa, prop.storid, sb): continue
            if prop._inverse_property and world._has_obj_triple_spo(sb, prop._inverse_storid, sa): continue
            rels.append((sa, prop, sb))
        _r._apply_inferred_obj_relations(world, ontology, debug, rels)

    if infer_data:
        prefixes = dict(_PREFIX.findall(text))
        rels = []
        for p, a, lex, dt_iri, dt_pfx, dt_local, lang in _DPA.findall(text):
            prop = world[p]
            if prop is None: continue
            sa = ontology._abbreviate(a, False)
            if sa is None: continue
            value: object = lex.replace('\\"', '"').replace("\\\\", "\\")
            if lang:
                datatype = "@%s" % lang
            else:
                dt = dt_iri or (prefixes.get(dt_pfx, "") + dt_local if dt_pfx else _XSD + "string")
                datatype = ontology._abbreviate(dt)
                py = owlready2.base._universal_abbrev_2_datatype.get(datatype)
                if py is int: value = int(value)
                elif py is float: value = float(value)
                elif py is bool: value = value in ("true", "1")
            if not world._has_data_triple_spod(sa, prop.storid, value):
                rels.append((sa, prop, value, datatype))
        _r._apply_inferred_data_relations(world, ontology, debug, rels)
