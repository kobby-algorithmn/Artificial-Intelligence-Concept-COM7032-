"""The outer loop: what the tutor recommends next, and why."""

import dataclasses

from jouletutor.student_model import new_learner, record_misconception
from jouletutor.tutor_policy import TutorPolicy


def master(state, *concept_ids):
    for cid in concept_ids:
        s = state.concepts[cid]
        s.p, s.lesson_seen, s.check_done = 0.99, True, True


def test_a_new_learner_starts_with_the_first_lesson(kb, policy):
    state = new_learner("p1", kb)
    act = policy.next_activity(state)
    assert (act.kind, act.concept) == ("lesson", "KC_ForceComponents")
    assert "entry point" in act.reason


def test_progression_within_a_concept(kb, policy):
    state = new_learner("p2", kb)
    cs = state.concepts["KC_ForceComponents"]
    cs.lesson_seen = True
    act = policy.next_activity(state)
    assert act.kind == "concept_check" and act.item_id.startswith("CQ_FC")
    cs.check_done = True
    for p, level in [(0.2, 1), (0.45, 2), (0.8, 3)]:
        cs.p = p
        act = policy.next_activity(state)
        assert (
            act.kind == "practice"
            and act.level == level
            and kb.item(act.item_id).concept == "KC_ForceComponents"
        )
        assert f"level-{level}" in act.reason


def test_difficulty_and_scaffold_thresholds_come_from_the_ontology(kb, policy):
    pol = kb.policy
    assert policy.difficulty_for(pol.level2 - 0.01) == 1 and policy.difficulty_for(pol.level2) == 2
    assert policy.difficulty_for(pol.level3) == 3
    assert policy.scaffolded(pol.fade - 0.01) and not policy.scaffolded(pol.fade)


def test_concepts_unlock_only_when_prerequisites_are_mastered(kb, policy):
    state = new_learner("p3", kb)
    assert policy.unlocked(state) == ["KC_ForceComponents", "KC_KineticEnergy"]
    master(state, "KC_ForceComponents")
    assert policy.unlocked(state) == ["KC_WorkByConstantForce", "KC_KineticEnergy"]
    act = policy.next_activity(state)
    assert (act.kind, act.concept) == ("lesson", "KC_WorkByConstantForce")
    assert "Resolving a force into components" in act.reason  # the reason names the prerequisite
    # a locked concept cannot be forced
    assert (
        policy.next_activity(state, preferred="KC_RotationalPower").concept != "KC_RotationalPower"
    )
    # an open concept chosen by the learner is respected
    assert policy.next_activity(state, preferred="KC_KineticEnergy").concept == "KC_KineticEnergy"


def test_recurring_misconception_triggers_targeted_remediation(kb, policy):
    state = new_learner("p4", kb)
    master(state, "KC_ForceComponents")
    record_misconception(state, "MC_IgnoresAngle")
    assert policy.next_activity(state).kind != "remediation"  # once is not a pattern
    record_misconception(state, "MC_IgnoresAngle")
    act = policy.next_activity(state)
    assert act.kind == "remediation" and act.misconception == "MC_IgnoresAngle"
    assert (
        "MC_IgnoresAngle" in kb.item(act.item_id).can_diagnose
    )  # chosen via the inferred relation


def test_rounding_slips_never_trigger_remediation(kb, policy):
    state = new_learner("p5", kb)
    for _ in range(5):
        record_misconception(state, "MC_PrecisionOrRounding")
    assert policy.next_activity(state).kind != "remediation"


def test_repeated_failure_reroutes_to_the_weakest_prerequisite(kb, policy):
    state = new_learner("p6", kb)
    master(state, "KC_ForceComponents", "KC_WorkByConstantForce", "KC_KineticEnergy")
    state.concepts["KC_ForceComponents"].p = 0.955  # the weakest of the prerequisites
    focus = state.concepts["KC_WorkEnergyTheorem"]
    focus.lesson_seen = focus.check_done = True
    focus.consecutive_fail = kb.policy.struggle_trigger
    state.current_concept = "KC_WorkEnergyTheorem"
    act = policy.next_activity(state)
    assert act.kind == "review" and act.concept == "KC_ForceComponents"
    assert act.evidence["struggling_on"] == "KC_WorkEnergyTheorem"
    policy.after_review(state, act.evidence["struggling_on"])
    assert policy.next_activity(state).kind == "practice"  # the trigger does not fire twice


def test_repeated_failure_on_an_entry_concept_revisits_the_lesson(kb, policy):
    state = new_learner("p7", kb)
    cs = state.concepts["KC_ForceComponents"]
    cs.lesson_seen = cs.check_done = True
    cs.consecutive_fail = kb.policy.struggle_trigger
    act = policy.next_activity(state)
    assert act.kind == "lesson" and "no prerequisites" in act.reason


def test_curriculum_completion(kb, policy):
    state = new_learner("p8", kb)
    master(state, *kb.concepts)
    assert policy.next_activity(state).kind == "complete"
    assert policy.progress(state)["mastered"] == len(kb.concepts)
    extra = policy.next_activity(state, preferred="KC_Efficiency")  # optional extra practice
    assert extra.kind == "practice" and "already mastered" in extra.reason


def test_recently_seen_items_are_avoided(kb, policy):
    state = new_learner("p9", kb)
    first = policy.choose_item(state, "KC_PowerAsRateOfWork", 2)
    state.remember_item(first.id)
    second = policy.choose_item(state, "KC_PowerAsRateOfWork", 2)
    assert second.id != first.id and second.level == 2


def test_policy_can_be_reparameterised_and_ablated(kb):
    strict = TutorPolicy(kb, dataclasses.replace(kb.policy, mastery=0.99))
    state = new_learner("p10", kb)
    state.concepts["KC_ForceComponents"].p = 0.97
    assert not strict.is_mastered(state, "KC_ForceComponents") and TutorPolicy(kb).is_mastered(
        state, "KC_ForceComponents"
    )
    plain = TutorPolicy(kb, remediation=False, review=False)
    record_misconception(state, "MC_IgnoresAngle")
    record_misconception(state, "MC_IgnoresAngle")
    assert plain.next_activity(state).kind != "remediation"
