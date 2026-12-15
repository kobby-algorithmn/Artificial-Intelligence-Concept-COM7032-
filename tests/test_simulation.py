"""The simulated-learner harness used in the evaluation."""

from jouletutor import simulation as sim
from jouletutor.tutor_policy import TutorPolicy


def test_simulation_is_reproducible(kb, engine):
    a = sim.run_adaptive(kb, engine, sim.make_learner(kb, "average", 5), "sim_a")
    b = sim.run_adaptive(kb, engine, sim.make_learner(kb, "average", 5), "sim_b")
    assert (a.items, a.true_known_end, a.diagnoses, a.remediations) == (
        b.items,
        b.true_known_end,
        b.diagnoses,
        b.remediations,
    )


def test_adaptive_policy_brings_a_strong_learner_to_completion(kb, engine):
    result = sim.run_adaptive(kb, engine, sim.make_learner(kb, "strong", 1), "sim_c")
    assert result.completed and result.declared_mastered == len(kb.concepts)
    assert result.items >= 3 * len(kb.concepts) - 13  # at least a check and problems per concept
    assert kb.learner_triples("sim_c") == []  # the simulated learner is cleaned up


def test_every_applied_misconception_is_diagnosed(kb, engine):
    for seed in range(12):
        r = sim.run_adaptive(
            kb, engine, sim.make_learner(kb, "struggling", seed), f"sim_d{seed}", max_items=150
        )
        assert r.correct_diagnoses == r.applied


def test_fixed_baseline_gives_everyone_the_same_amount_of_work(kb, engine):
    lengths = {
        sim.run_fixed(kb, engine, sim.make_learner(kb, p, 3), "sim_e").items for p in sim.PROFILES
    }
    assert len(lengths) == 1


def test_ablated_policy_issues_no_remediation_or_review(kb, engine):
    plain = TutorPolicy(kb, remediation=False, review=False)
    r = sim.run_adaptive(
        kb, engine, sim.make_learner(kb, "struggling", 2), "sim_f", policy=plain, name="ablated"
    )
    assert r.remediations == 0 and r.reviews == 0
