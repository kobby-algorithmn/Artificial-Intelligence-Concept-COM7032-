"""Shared fixtures.  The ontology is loaded (and, if necessary, reasoned over) once per test session."""

import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("JOULETUTOR_DATA", tempfile.mkdtemp(prefix="jouletutor_test_"))

from jouletutor.ontology_service import OntologyService  # noqa: E402
from jouletutor.problem_engine import ProblemEngine  # noqa: E402
from jouletutor.storage import Store  # noqa: E402
from jouletutor.tutor_policy import TutorPolicy  # noqa: E402


@pytest.fixture(scope="session")
def kb():
    return OntologyService()


@pytest.fixture(scope="session")
def engine(kb):
    return ProblemEngine(kb)


@pytest.fixture()
def policy(kb):
    return TutorPolicy(kb)


@pytest.fixture()
def store(tmp_path):
    return Store(tmp_path / "test.sqlite3")
