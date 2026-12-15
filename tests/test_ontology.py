"""Tests of the OWL ontology itself: consistency, integrity and competency questions.

OWL reasons under the open-world assumption, so a missing value never makes
the ontology inconsistent.  The integrity tests below therefore re-state the
key cardinality constraints as closed-world checks.
"""

import random
import shutil
import subprocess
from pathlib import Path

import pytest

from jouletutor.competency import COMPETENCY_QUESTIONS
from jouletutor.ontology_service import OntologyService
from jouletutor.safe_eval import names_in

ROOT = Path(__file__).resolve().parent.parent
needs_java = pytest.mark.skipif(
    shutil.which("java") is None, reason="Java is required for the reasoner"
)


def ids(kb, sparql):
    return sorted(row[0] for row in kb.run_select(sparql, limit=1000)[1])


# ---------------------------------------------------------------- loading, reasoning, cache
def test_ontology_loads_with_inferences(kb):
    assert kb.metrics["inferred"] is True
    assert kb.metrics["n_concepts"] >= 13 and kb.metrics["n_numeric_items"] >= 40


@needs_java
def test_hermit_finds_the_ontology_consistent_and_cache_is_equivalent(kb, tmp_path):
    copy = tmp_path / "jouletutor.owl"
    shutil.copy(ROOT / "ontology" / "jouletutor.owl", copy)
    live = OntologyService(copy, use_cache=False)  # forces a HermiT run
    assert live.metrics["source"].startswith("live reasoner")
    assert live.metrics["inconsistent_classes"] == []
    assert live.metrics["triples_inferred"] > 0
    assert live.metrics["reasoning_s"] < 120
    cached = OntologyService(copy)  # second start: inference cache
    assert cached.metrics["source"] == "inference cache"
    assert cached.concepts == live.concepts == kb.concepts
    assert cached.numeric_items == live.numeric_items
    assert cached.conceptual_items == live.conceptual_items


def test_cache_is_invalidated_when_the_ontology_changes(tmp_path):
    copy = tmp_path / "jouletutor.owl"
    shutil.copy(ROOT / "ontology" / "jouletutor.owl", copy)
    shutil.copy(ROOT / "ontology" / "jouletutor_inferred.owl", tmp_path / "jouletutor_inferred.owl")
    (tmp_path / "jouletutor_inferred.sha256").write_text("0" * 64)  # digest of some other version
    service = OntologyService(copy, run_reasoner=False)
    assert service.metrics["source"] == "asserted only"


# ---------------------------------------------------------------- structural integrity (closed world)
def test_prerequisite_graph_is_acyclic_and_closure_is_complete(kb):
    for c in kb.concepts.values():
        assert c.id not in c.all_prereqs, f"{c.id} is its own prerequisite"
        expected, frontier = set(), list(c.direct_prereqs)
        while frontier:
            p = frontier.pop()
            if p not in expected:
                expected.add(p)
                frontier.extend(kb.concepts[p].direct_prereqs)
        assert set(c.all_prereqs) == expected  # reasoner closure == graph search


def test_every_concept_is_fully_described(kb):
    for c in kb.concepts.values():
        assert c.definition and c.explanation and c.analogy and c.example, c.id
        assert c.formulas and c.keywords, c.id
        assert 0 < c.prior < 1 and 0 < c.learn < 1 and 0 < c.slip < 0.5, c.id
        levels = {i.level for i in kb.items_for(c.id)}
        assert levels == {1, 2, 3}, f"{c.id} lacks problems at some level: {levels}"
        assert kb.conceptual_for(c.id), f"{c.id} has no conceptual question"


def test_every_class_and_property_is_documented(kb):
    """Protégé shows each entity's rdfs:label and rdfs:comment: every class and property has both,
    and every property declares a domain and a range."""
    properties = [*kb.onto.object_properties(), *kb.onto.data_properties()]
    entities = [*kb.onto.classes(), *properties]
    assert len(entities) > 150
    assert not [e.name for e in entities if not (e.label and e.comment)]
    assert not [p.name for p in properties if not (p.domain and p.range)]


def test_every_numeric_item_is_complete(kb):
    for item in kb.numeric_items.values():
        assert item.params, item.id
        assert len(item.steps) >= 3 and all(item.hints), item.id
        assert item.principal_formula in item.formulas, item.id
        assert kb.commensurable(
            item.answer_unit, item.target
        ), f"{item.id}: answer unit does not fit target"
        for p in item.params:
            assert (
                "{" + p.symbol + "}" in item.stem
            ), f"{item.id}: parameter {p.symbol} missing from the stem"
            assert kb.commensurable(
                p.unit, p.quantity
            ), f"{item.id}: {p.symbol} has a unit of the wrong kind"
            assert p.choices or (p.lo < p.hi and p.step > 0), f"{item.id}: bad range for {p.symbol}"


def test_expressions_only_use_declared_symbols(kb):
    for item in kb.numeric_items.values():
        allowed = (
            {p.symbol for p in item.params}
            | {"raw_" + p.symbol for p in item.params}
            | set(kb.constants)
        )
        for expression in [item.answer_expr] + [r.expr for r in item.malrules]:
            assert names_in(expression) <= allowed, f"{item.id}: {expression}"


def test_conceptual_questions_have_exactly_one_correct_option(kb):
    for q in kb.conceptual_items.values():
        assert len(q.options) >= 3, q.id
        assert sum(o.correct for o in q.options) == 1, q.id
        assert all(o.feedback for o in q.options), q.id
        assert not any(o.correct and o.misconception for o in q.options), q.id


def test_misconceptions_are_linked_and_diagnosable(kb):
    diagnosable = {
        m
        for i in list(kb.numeric_items.values()) + list(kb.conceptual_items.values())
        for m in i.can_diagnose
    }
    generic = {r.misconception for r in kb.generic_rules}
    for m in kb.misconceptions.values():
        assert m.concerns and m.remediation and m.description, m.id
        assert m.id in diagnosable | generic | {
            "MC_WrongUnitDimension"
        }, f"{m.id} can never be diagnosed"


# ---------------------------------------------------------------- inference
def test_defined_classes_are_populated_by_the_reasoner(kb):
    assert ids(kb, "SELECT ?x WHERE { ?x rdf:type :EnergyQuantity }") == sorted(
        [
            "DissipatedEnergy",
            "GravitationalPotentialEnergy",
            "KineticEnergy",
            "MechanicalEnergy",
            "Work",
        ]
    )
    challenge = ids(kb, "SELECT ?x WHERE { ?x rdf:type :ChallengeProblem }")
    assert challenge == sorted(i.id for i in kb.numeric_items.values() if i.level == 3)
    assert ids(kb, "SELECT ?x WHERE { ?x rdf:type :MultiConceptItem }") == ["COE_4"]
    assert "KE_2" in ids(kb, "SELECT ?x WHERE { ?x rdf:type :UnitConversionProblem }")
    assert "KE_1" not in ids(kb, "SELECT ?x WHERE { ?x rdf:type :UnitConversionProblem }")


def test_property_chains(kb):
    item = kb.numeric_items["COE_4"]
    assert set(item.presupposes) == {
        "KC_ForceComponents",
        "KC_WorkByConstantForce",
        "KC_WorkAgainstGravity",
        "KC_KineticEnergy",
        "KC_GravitationalPotentialEnergy",
    }
    for it in kb.numeric_items.values():  # canDiagnose == misconceptions of its mal-rules
        assert set(it.can_diagnose) == {r.misconception for r in it.malrules}, it.id
    for q in kb.conceptual_items.values():
        assert set(q.can_diagnose) == {o.misconception for o in q.options if o.misconception}, q.id


def test_swrl_rule_r2_spreads_misconceptions_to_dependent_concepts(kb):
    for concept in kb.concepts.values():
        expected = {m for p in concept.direct_prereqs for m in kb.concepts[p].misconceptions}
        assert set(concept.inherited_misconceptions) == expected - set(
            concept.misconceptions
        ), concept.id


def test_swrl_rule_r1_agrees_with_the_python_fast_path(kb):
    """hasMastered inferred by HermiT for the demonstration learner == threshold rule applied in Python."""
    inferred = set(ids(kb, "SELECT ?c WHERE { :DemoLearner :hasMastered ?c }"))
    states = kb.run_select(
        "SELECT ?c ?p WHERE { ?s :ofLearner :DemoLearner . ?s :aboutConcept ?c . "
        "?s :hasMasteryProbability ?p }"
    )[1]
    fast_path = {c for c, p in states if float(p) >= kb.policy.mastery}
    assert inferred == fast_path == {"KC_ForceComponents", "KC_KineticEnergy"}


# ---------------------------------------------------------------- competency questions
EXPECTED = {
    "CQ1": {
        "KC_ForceComponents",
        "KC_WorkByConstantForce",
        "KC_PowerAsRateOfWork",
        "KC_PowerForceVelocity",
        "KC_WorkByTorque",
    },
    "CQ3": {"kilojoule", "megajoule", "kilowatt_hour"},
    "CQ4": {"WET_3", "WET_4"},
    "CQ6": {"CQ_KE_1", "CQ_KE_2", "CQ_WET_1"},
    "CQ8": {"KC_WorkByConstantForce"},
    "CQ9": {
        "Work",
        "KineticEnergy",
        "GravitationalPotentialEnergy",
        "MechanicalEnergy",
        "DissipatedEnergy",
    },
    "CQ10": {
        "KC_ForceComponents",
        "KC_WorkByConstantForce",
        "KC_WorkAgainstGravity",
        "KC_KineticEnergy",
        "KC_GravitationalPotentialEnergy",
    },
}


@pytest.mark.parametrize("cq", COMPETENCY_QUESTIONS, ids=[c["id"] for c in COMPETENCY_QUESTIONS])
def test_competency_question_is_answered(kb, cq):
    variables, rows = kb.run_select(cq["sparql"])
    assert rows, f"{cq['id']} returned nothing"
    if cq["id"] in EXPECTED:
        assert {r[0] for r in rows} == EXPECTED[cq["id"]]
    if cq["id"] == "CQ7":  # 'from least to most specific': the order may not depend on how the file is stored
        assert [r[0] for r in rows] == ["PointingHint", "TeachingHint", "BottomOutHint"]


# ---------------------------------------------------------------- learner model in the ontology
def test_unlocked_concepts_match_an_independent_computation(kb):
    """CQ8 for arbitrary learners: SPARQL with negation as failure == set logic in Python."""
    rng = random.Random(7)
    concept_ids = list(kb.concepts)
    for trial in range(60):
        mastered = set(rng.sample(concept_ids, rng.randint(0, len(concept_ids))))
        kb.sync_learner("unit_test", {c: (0.99 if c in mastered else 0.3) for c in concept_ids})
        expected = [
            c
            for c in concept_ids
            if c not in mastered and all(p in mastered for p in kb.concepts[c].direct_prereqs)
        ]
        assert kb.unlocked_concepts("unit_test") == expected
    kb.forget_learner("unit_test")
    assert kb.learner_triples("unit_test") == []


def test_new_learner_starts_at_the_entry_points(kb):
    assert kb.unlocked_concepts("nobody_yet") == ["KC_ForceComponents", "KC_KineticEnergy"]


# ---------------------------------------------------------------- query safety
@pytest.mark.parametrize(
    "query",
    [
        "INSERT { :x :y :z } WHERE { ?a ?b ?c }",
        "DELETE { ?a ?b ?c } WHERE { ?a ?b ?c }",
        "SELECT ?a WHERE { ?a ?b ?c } ; DROP ALL",
        "ASK { ?a ?b ?c }",
    ],
)
def test_explorer_refuses_anything_but_select(kb, query):
    with pytest.raises(ValueError):
        kb.run_select(query)


# ---------------------------------------------------------------- compatibility with the OWL API (Protege)
@pytest.mark.skipif(
    shutil.which("javac") is None, reason="a JDK is required to compile the OWL API check"
)
def test_owl_api_accepts_the_file_and_roundtrip_is_loadable(tmp_path):
    """Parse with the OWL API (the library inside Protege), check the OWL 2 DL profile, re-serialise the way
    Protege does on 'Save', then make sure the application can still read the re-saved file."""
    import owlready2

    hermit = Path(owlready2.__file__).parent / "hermit" / "HermiT.jar"
    subprocess.run(
        [
            "javac",
            "-nowarn",
            "-cp",
            str(hermit),
            "-d",
            str(tmp_path),
            str(ROOT / "ontology" / "tools" / "OwlCheck.java"),
        ],
        check=True,
        capture_output=True,
    )
    saved = tmp_path / "jouletutor.owl"
    out = subprocess.run(
        [
            "java",
            "-Xmx2g",
            "-cp",
            f"{hermit}:{tmp_path}",
            "OwlCheck",
            str(ROOT / "ontology" / "jouletutor.owl"),
            str(saved),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    report = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    assert report["owl2dl_in_profile"] == "true" and report["owl2dl_violations"] == "0"
    assert report["hermit_consistent"] == "true"
    original = OntologyService(
        ROOT / "ontology" / "jouletutor.owl", use_cache=False, run_reasoner=False
    )
    resaved = OntologyService(saved, use_cache=False, run_reasoner=False)
    assert resaved.numeric_items == original.numeric_items
    assert resaved.conceptual_items == original.conceptual_items
    assert resaved.misconceptions == original.misconceptions
    assert {c.id: c.direct_prereqs for c in resaved.concepts.values()} == {
        c.id: c.direct_prereqs for c in original.concepts.values()
    }


def test_every_concept_has_exactly_one_key_formula_listed_first(kb):
    """An RDF graph is unordered, so 'the main formula' has to be an explicit (functional) property."""
    rows = kb.rows(
        "SELECT ?c (COUNT(?f) AS ?n) WHERE { ?c :hasSequenceIndex ?s . ?c :belongsToTopic ?t . "
        "?c :hasKeyFormula ?f } GROUP BY ?c"
    )
    assert len(rows) == len(kb.concepts) and all(int(n) == 1 for _, n in rows)
    for concept in kb.concepts.values():
        assert concept.formulas[0] in concept.formulas and len(set(concept.formulas)) == len(
            concept.formulas
        )
    assert kb.concepts["KC_WorkAgainstGravity"].formulas == (
        "WorkAgainstGravityFormula",
        "WeightFormula",
    )
    assert kb.concepts["KC_RotationalPower"].formulas[0] == "RotationalPowerFormula"
    # prerequisites are reported in curriculum order whatever order the triple store returns them in
    for concept in kb.concepts.values():
        seqs = [kb.concepts[p].seq for p in concept.all_prereqs]
        assert seqs == sorted(seqs)
