"""Paths versus ontology text."""
import pytest

from sabrina import Reasoner, Session
from sabrina._exe import ExecutableNotFound, find_executable
from sabrina.reasoner import _is_path


def test_missing_explicit_executable_is_an_error(tmp_path):
    missing = tmp_path / "no-such-sabrina"
    with pytest.raises(ExecutableNotFound, match="no-such-sabrina"):
        find_executable("sabrina-query", missing)
    with pytest.raises(ExecutableNotFound):
        Reasoner(executable=missing)
    with pytest.raises(ExecutableNotFound):
        Session(executable=missing)
    with pytest.raises(ExecutableNotFound):
        find_executable("sabrina-query", "")


def test_missing_file_is_an_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError, match="pizza.owl"):
        _is_path("pizza.owl")
    with pytest.raises(FileNotFoundError):
        _is_path(tmp_path / "missing.ttl")


def test_existing_file_and_text(tmp_path):
    p = tmp_path / "a.ofn"
    p.write_text("Ontology()")
    assert _is_path(p) and _is_path(str(p))
    assert not _is_path("Prefix(:=<http://e.org/>) Ontology( SubClassOf(:A :B) )")
    assert not _is_path("<http://e.org/a> <http://e.org/b> <http://e.org/c> .")
    assert not _is_path("@prefix : <http://e.org/> .\n:A a :B .")
