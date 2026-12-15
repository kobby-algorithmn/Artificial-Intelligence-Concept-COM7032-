"""Simulated learners for evaluating the adaptive pathway.

Real learner data were not available for this prototype, so the tutoring
policy is exercised with synthetic learners whose *true* knowledge is known.
That makes it possible to measure things no classroom study can observe
directly, such as how often the tutor declares mastery of a concept the
learner does not actually know.

The simulated learner is deliberately NOT a copy of the tutor's own student
model: its learning rate, slip and guess probabilities differ from the values
the tutor assumes, learning is slower when prerequisites are missing, and it
can hold persistent misconceptions that produce the answers predicted by the
ontology's mal-rules.  Results therefore include the effect of a misspecified
student model.  They remain simulation results and say nothing certain about
human learners.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .ontology_service import OntologyService
from .problem_engine import ProblemEngine
from .student_model import (
    LearnerState,
    new_learner,
    record_misconception,
    record_outcome,
    resolve_misconception,
)
from .tutor_policy import TutorPolicy

PROFILES = {  # true parameters of three kinds of learner
    "strong": dict(known0=0.55, learn=0.45, slip=0.05, n_misconceptions=(0, 1)),
    "average": dict(known0=0.25, learn=0.28, slip=0.08, n_misconceptions=(1, 3)),
    "struggling": dict(known0=0.08, learn=0.14, slip=0.12, n_misconceptions=(2, 5)),
}
TRUE_GUESS_NUMERIC = 0.03  # chance of the right number without knowing the concept
MISSING_PREREQ_PENALTY = 0.3  # learning is much less likely while a prerequisite is unknown
P_USE_MISCONCEPTION = 0.8  # a held misconception is applied when the item allows it
P_FIX_ON_FEEDBACK = 0.30  # targeted feedback removes the misconception
P_FIX_ON_REMEDIATION = 0.70  # refutation text plus a diagnostic item removes it


@dataclass
class SimLearner:
    profile: str
    rng: random.Random
    known: dict[str, bool]
    misconceptions: set[str]
    params: dict


@dataclass
class SimResult:
    profile: str
    policy: str
    items: int = 0  # assessed items attempted
    completed: bool = False  # the tutor declared the whole curriculum mastered
    true_known_start: int = 0
    true_known_end: int = 0
    declared_mastered: int = 0
    false_mastery: int = 0  # declared mastered but not truly known
    misconceptions_start: int = 0
    misconceptions_end: int = 0
    overpractice: int = 0  # items on a concept that was already truly known
    diagnoses: int = 0
    correct_diagnoses: int = 0  # diagnosed misconception was really the one applied
    applied: int = 0  # times a held misconception produced the answer
    remediations: int = 0
    remediations_needed: int = 0  # remediation of a misconception the learner really held
    reviews: int = 0
    trace: list = field(default_factory=list)  # optional (step, concept, estimate, truth) records
    state: LearnerState | None = None  # final student model (kept when forget=False)


def make_learner(kb: OntologyService, profile: str, seed: int) -> SimLearner:
    rng = random.Random(seed)
    prm = PROFILES[profile]
    known = {}
    for cid, c in kb.concepts.items():  # extension concepts are less likely to be known in advance
        p0 = prm["known0"] * (0.4 if c.tier == "extension" else 1.0)
        known[cid] = rng.random() < p0 and all(
            known.get(p, False) or rng.random() < 0.5 for p in c.direct_prereqs
        )
    diagnosable = sorted(
        {
            m
            for i in list(kb.numeric_items.values()) + list(kb.conceptual_items.values())
            for m in i.can_diagnose
        }
    )
    k = rng.randint(*prm["n_misconceptions"])
    return SimLearner(profile, rng, known, set(rng.sample(diagnosable, k)), prm)


def _learn(learner: SimLearner, kb: OntologyService, concept_id: str, factor: float = 1.0) -> None:
    if learner.known[concept_id]:
        return
    ready = all(learner.known[p] for p in kb.concepts[concept_id].direct_prereqs)
    p = learner.params["learn"] * factor * (1.0 if ready else MISSING_PREREQ_PENALTY)
    if learner.rng.random() < p:
        learner.known[concept_id] = True


def _answer_numeric(learner: SimLearner, engine: ProblemEngine, inst):
    """Returns (answer text, unit id, misconception applied or None)."""
    item, rng = inst.item, learner.rng
    si_unit = engine.kb.quantities[item.target].si_unit
    held = [
        r
        for r in item.malrules
        if r.misconception in learner.misconceptions and r.id in inst.malrule_values
    ]
    if held and rng.random() < P_USE_MISCONCEPTION:
        rule = rng.choice(held)
        return repr(inst.malrule_values[rule.id]), si_unit, rule.misconception
    knows = all(learner.known[c] for c in item.concepts)
    if (knows and rng.random() > learner.params["slip"]) or (
        not knows and rng.random() < TRUE_GUESS_NUMERIC
    ):
        return repr(inst.correct_si), si_unit, None
    if (
        inst.malrule_values and rng.random() < 0.25
    ):  # an unsystematic slip that happens to match a mal-rule
        return repr(rng.choice(list(inst.malrule_values.values()))), si_unit, None
    return repr(inst.correct_si * rng.uniform(1.25, 3.0)), si_unit, None


def _answer_conceptual(learner: SimLearner, item):
    rng = learner.rng
    held = [o for o in item.options if o.misconception in learner.misconceptions]
    if held and rng.random() < P_USE_MISCONCEPTION:
        o = rng.choice(held)
        return o.id, o.misconception
    correct = next(o for o in item.options if o.correct)
    if learner.known[item.concept] and rng.random() > learner.params["slip"]:
        return correct.id, None
    if learner.known[item.concept]:
        return rng.choice([o for o in item.options if not o.correct]).id, None
    return rng.choice(item.options).id, None


def _attempt(
    learner: SimLearner,
    kb,
    engine,
    state: LearnerState,
    item,
    seed: int,
    result: SimResult,
    hook=None,
    activity: str = "practice",
) -> bool:
    """One assessed item through the real checking and diagnosis code.  Returns unaided correctness."""
    if item.kind == "numeric":
        inst = engine.instantiate(item, seed)
        text, unit, applied = _answer_numeric(learner, engine, inst)
        check = engine.check(inst, text, unit)
    else:
        option, applied = _answer_conceptual(learner, item)
        check = engine.check_option(item, option)
    result.items += 1
    result.overpractice += int(all(learner.known[c] for c in item.concepts))
    if applied:
        result.applied += 1
    if check.misconception and check.misconception != "MC_PrecisionOrRounding":
        result.diagnoses += 1
        result.correct_diagnoses += int(check.misconception == applied)
        record_misconception(state, check.misconception)
        if (
            check.misconception in learner.misconceptions
            and learner.rng.random() < P_FIX_ON_FEEDBACK
        ):
            learner.misconceptions.discard(check.misconception)
    changes = record_outcome(state, kb, item, check.correct)
    if hook:
        hook(activity, item, seed, check, changes)
    for cid in item.concepts:  # every assessed item is a practice opportunity with feedback
        _learn(learner, kb, cid)
    return check.correct


def run_adaptive(
    kb: OntologyService,
    engine: ProblemEngine,
    learner: SimLearner,
    code: str,
    *,
    policy: TutorPolicy | None = None,
    name: str = "adaptive",
    max_items: int = 400,
    trace_concept: str | None = None,
    hook=None,
    forget: bool = True,
) -> SimResult:
    tutor = policy or TutorPolicy(kb)
    state = new_learner(code, kb)
    res = SimResult(
        learner.profile,
        name,
        true_known_start=sum(learner.known.values()),
        misconceptions_start=len(learner.misconceptions),
    )
    seed = steps = 0
    while res.items < max_items and steps < 4 * max_items:  # the second bound is a pure safety net
        steps += 1
        act = tutor.next_activity(state)
        if act.kind == "complete":
            res.completed = True
            break
        if act.kind == "lesson":
            state.concepts[act.concept].lesson_seen = True
            state.current_concept = act.concept
            if state.concepts[act.concept].consecutive_fail >= tutor.p.struggle_trigger:
                tutor.after_review(state, act.concept)
            _learn(
                learner, kb, act.concept, factor=0.5
            )  # reading the lesson is a weaker opportunity
            continue
        if act.kind == "remediation":
            res.remediations += 1
            res.remediations_needed += int(act.misconception in learner.misconceptions)
            if (
                act.misconception in learner.misconceptions
                and learner.rng.random() < P_FIX_ON_REMEDIATION
            ):
                learner.misconceptions.discard(act.misconception)
            resolve_misconception(state, act.misconception)  # the count restarts after remediation
            if act.item_id is None:
                continue
        if act.kind == "review":
            res.reviews += 1
            tutor.after_review(state, act.evidence["struggling_on"])
        else:
            state.current_concept = (
                act.concept if act.kind != "remediation" else state.current_concept
            )
        seed += 1
        _attempt(learner, kb, engine, state, kb.item(act.item_id), seed, res, hook, act.kind)
        if trace_concept:
            res.trace.append(
                (
                    res.items,
                    act.concept,
                    state.concepts[trace_concept].p,
                    learner.known[trace_concept],
                )
            )
    _finish(kb, tutor, learner, state, res)
    res.state = state
    if forget:
        kb.forget_learner(code)
    return res


def run_fixed(
    kb: OntologyService,
    engine: ProblemEngine,
    learner: SimLearner,
    code: str,
    items_per_concept: int = 4,
) -> SimResult:
    """Baseline: every learner gets the same linear sequence (lesson, conceptual check, then a fixed
    number of problems of rising difficulty) with no mastery gating, remediation or review."""
    tutor = TutorPolicy(kb)
    state = new_learner(code, kb)
    res = SimResult(
        learner.profile,
        "fixed",
        true_known_start=sum(learner.known.values()),
        misconceptions_start=len(learner.misconceptions),
    )
    seed = 0
    for cid in kb.concepts:
        _learn(learner, kb, cid, factor=0.5)
        sequence = list(kb.conceptual_for(cid)[:1])
        for n in range(items_per_concept):
            item = tutor.choose_item(state, cid, min(3, 1 + n))
            if item:
                sequence.append(item)
        for item in sequence:
            seed += 1
            _attempt(learner, kb, engine, state, item, seed, res)
    res.completed = True
    _finish(kb, tutor, learner, state, res)
    return res


def _finish(
    kb, tutor: TutorPolicy, learner: SimLearner, state: LearnerState, res: SimResult
) -> None:
    res.true_known_end = sum(learner.known.values())
    res.misconceptions_end = len(learner.misconceptions)
    for cid in kb.concepts:
        if tutor.is_mastered(state, cid):
            res.declared_mastered += 1
            res.false_mastery += int(not learner.known[cid])
