"""Bayesian Knowledge Tracing and persistence of the student model."""

import pytest

from jouletutor.storage import valid_nickname
from jouletutor.student_model import (
    bkt_posterior,
    bkt_update,
    mastery_band,
    new_learner,
    predict_correct,
    record_misconception,
    record_outcome,
    resolve_misconception,
)


def test_bkt_matches_a_hand_calculation():
    # P(L)=0.35, wrong answer on a 4-option question (G=0.25), S=0.1, T=0.2
    posterior = 0.35 * 0.1 / (0.35 * 0.1 + 0.65 * 0.75)
    assert bkt_posterior(0.35, False, 0.25, 0.1) == pytest.approx(posterior)
    assert bkt_update(0.35, False, 0.25, 0.1, 0.2) == pytest.approx(
        posterior + (1 - posterior) * 0.2
    )
    assert bkt_update(0.35, False, 0.25, 0.1, 0.2) == pytest.approx(0.25359, abs=1e-5)


@pytest.mark.parametrize("p", [0.05, 0.2, 0.5, 0.8, 0.95])
def test_bkt_moves_in_the_right_direction_and_stays_a_probability(p):
    up, down = bkt_posterior(p, True, 0.1, 0.1), bkt_posterior(p, False, 0.1, 0.1)
    assert down < p < up
    for correct in (True, False):
        assert 0.0 <= bkt_update(p, correct, 0.1, 0.1, 0.2) <= 1.0


def test_bkt_reaches_mastery_after_consistent_success_and_not_after_failure():
    p = 0.25
    for _ in range(4):
        p = bkt_update(p, True, 0.10, 0.10, 0.20)
    assert p >= 0.95
    q = 0.25
    for _ in range(10):
        q = bkt_update(q, False, 0.10, 0.10, 0.20)
    assert q < 0.5


def test_a_lucky_guess_counts_for_less_than_a_constructed_answer():
    assert bkt_posterior(0.3, True, 0.25, 0.1) < bkt_posterior(0.3, True, 0.10, 0.1)


def test_predict_correct():
    assert predict_correct(0.0, 0.1, 0.1) == pytest.approx(0.1)
    assert predict_correct(1.0, 0.1, 0.1) == pytest.approx(0.9)


def test_record_outcome_updates_every_assessed_concept(kb):
    state = new_learner("t", kb)
    item = kb.numeric_items["COE_4"]  # assesses two concepts
    before = {c: state.concepts[c].p for c in item.concepts}
    changes = record_outcome(state, kb, item, unaided_correct=True)
    assert set(changes) == set(item.concepts) and all(
        state.concepts[c].p > before[c] for c in item.concepts
    )
    assert state.concepts[item.concept].consecutive_fail == 0
    record_outcome(state, kb, item, unaided_correct=False)
    record_outcome(state, kb, item, unaided_correct=False)
    assert state.concepts[item.concept].consecutive_fail == 2
    assert (
        state.concepts[item.concept].attempts == 3
        and state.concepts[item.concept].first_correct == 1
    )
    assert state.recent_items == ["COE_4"]


def test_conceptual_item_marks_the_check_as_done(kb):
    state = new_learner("t", kb)
    record_outcome(state, kb, kb.conceptual_items["CQ_KE_1"], True)
    assert state.concepts["KC_KineticEnergy"].check_done


def test_misconception_record(kb):
    state = new_learner("t", kb)
    assert record_misconception(state, "MC_IgnoresAngle") == 1
    assert record_misconception(state, "MC_IgnoresAngle") == 2
    resolve_misconception(state, "MC_IgnoresAngle")
    assert state.unresolved == {}


def test_mastery_bands():
    assert [mastery_band(p, 0.95) for p in (0.1, 0.5, 0.8, 0.96)] == [
        "Beginning",
        "Developing",
        "Proficient",
        "Mastered",
    ]


# ---------------------------------------------------------------- persistence
def test_state_survives_a_save_and_load(kb, store):
    state = store.load("anna", kb)
    assert (
        state.concepts["KC_KineticEnergy"].p == kb.concepts["KC_KineticEnergy"].prior
    )  # ontology prior
    state.concepts["KC_KineticEnergy"].p = 0.77
    state.concepts["KC_KineticEnergy"].lesson_seen = True
    state.current_concept = "KC_KineticEnergy"
    store.save(state)
    store.log_misconception("anna", "MC_OmitsSquare", "KE_1", "KC_KineticEnergy")
    store.log_attempt(
        "anna",
        item="KE_1",
        concept="KC_KineticEnergy",
        kind="numeric",
        level=1,
        activity="practice",
        seed=1,
        unaided_correct=False,
        solved=True,
        tries=2,
        hints=1,
        solution_revealed=False,
        misconception="MC_OmitsSquare",
        p_before=0.35,
        p_after=0.77,
    )
    again = store.load("anna", kb)
    assert (
        again.concepts["KC_KineticEnergy"].p == pytest.approx(0.77)
        and again.concepts["KC_KineticEnergy"].lesson_seen
    )
    assert again.current_concept == "KC_KineticEnergy" and again.unresolved == {"MC_OmitsSquare": 1}
    assert again.recent_items == ["KE_1"] and len(store.attempts("anna")) == 1
    store.resolve_misconception("anna", "MC_OmitsSquare")
    assert store.load("anna", kb).unresolved == {}


def test_delete_learner_removes_every_trace(kb, store):
    state = store.load("bob", kb)
    store.save(state)
    store.log_chat("bob", "learner", "offline", "what is work?")
    store.log_misconception("bob", "MC_OmitsSquare", "KE_1", "KC_KineticEnergy")
    store.delete_learner("bob")
    assert store.attempts("bob") == [] and store.misconception_events("bob") == []
    assert store.chat_count_since("bob", 0) == 0
    assert store.load("bob", kb).concepts["KC_KineticEnergy"].attempts == 0


@pytest.mark.parametrize(
    "name, ok",
    [
        ("alex", True),
        ("A-b_9", True),
        ("a", False),
        ("has space", False),
        ("x" * 25, False),
        ("robert'); DROP TABLE learner;--", False),
        ("", False),
    ],
)
def test_nickname_validation(name, ok):
    assert valid_nickname(name) is ok


def test_sql_injection_in_a_nickname_is_harmless(kb, store):
    hostile = "x'; DROP TABLE attempt;--"
    store.load(hostile, kb)  # bound parameters: stored as a plain string
    assert store.attempts("anyone") == []
