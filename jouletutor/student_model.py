"""The student model: Bayesian Knowledge Tracing plus a misconception record.

For each knowledge component the tutor keeps P(known), the probability that
the learner has mastered it.  After every assessed item that probability is
revised by Bayes' rule, using four parameters that are read from the ontology:

    L0  prior probability that the concept is already known
    T   probability of learning it at one practice opportunity
    G   probability of a correct answer when it is not known (a guess)
    S   probability of a wrong answer when it is known (a slip)

Alongside the overlay of mastery estimates the model keeps a 'bug' record: how
often each misconception has been diagnosed and not yet resolved.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def bkt_posterior(p_known: float, correct: bool, guess: float, slip: float) -> float:
    """P(known | observation): Bayes' rule on a single observed answer."""
    if correct:
        evidence = p_known * (1 - slip) + (1 - p_known) * guess
        return p_known * (1 - slip) / evidence if evidence > 0 else p_known
    evidence = p_known * slip + (1 - p_known) * (1 - guess)
    return p_known * slip / evidence if evidence > 0 else p_known


def bkt_update(p_known: float, correct: bool, guess: float, slip: float, learn: float) -> float:
    """One full BKT step: condition on the answer, then allow for learning from the feedback."""
    posterior = bkt_posterior(p_known, correct, guess, slip)
    return min(0.9999, posterior + (1 - posterior) * learn)


def predict_correct(p_known: float, guess: float, slip: float) -> float:
    """Probability that the next answer will be correct, as predicted by the model."""
    return p_known * (1 - slip) + (1 - p_known) * guess


# --------------------------------------------------------------------------
@dataclass
class ConceptState:
    p: float  # P(known)
    attempts: int = 0  # assessed items completed
    first_correct: int = 0  # of which solved unaided at the first attempt
    consecutive_fail: int = 0  # current run of unsuccessful items
    lesson_seen: bool = False
    check_done: bool = False  # conceptual check answered


@dataclass
class LearnerState:
    code: str
    concepts: dict[str, ConceptState] = field(default_factory=dict)
    unresolved: dict[str, int] = field(
        default_factory=dict
    )  # misconception id -> diagnoses not yet remediated
    recent_items: list[str] = field(default_factory=list)  # most recent last
    current_concept: str | None = None

    @property
    def mastery(self) -> dict[str, float]:
        return {cid: s.p for cid, s in self.concepts.items()}

    def remember_item(self, item_id: str, keep: int = 12) -> None:
        if item_id in self.recent_items:
            self.recent_items.remove(item_id)
        self.recent_items.append(item_id)
        del self.recent_items[:-keep]


def new_learner(code: str, kb) -> LearnerState:
    """A fresh learner: every concept starts at its prior from the ontology."""
    return LearnerState(code, {cid: ConceptState(c.prior) for cid, c in kb.concepts.items()})


def record_outcome(
    state: LearnerState, kb, item, unaided_correct: bool
) -> dict[str, tuple[float, float]]:
    """Update the model after an item is finished.  Returns {concept: (p_before, p_after)}.

    ``unaided_correct`` is True only if the first answer was right and no hint, failed scaffold or
    worked solution was used.  Treating assisted success as 'not yet known' is deliberately
    conservative: it prevents help from being mistaken for mastery.
    """
    changes = {}
    for cid in item.concepts:
        concept, cs = kb.concepts[cid], state.concepts[cid]
        before = cs.p
        cs.p = bkt_update(before, unaided_correct, item.guess, concept.slip, concept.learn)
        cs.attempts += 1
        cs.first_correct += int(unaided_correct)
        changes[cid] = (before, cs.p)
    primary = state.concepts[item.concept]
    primary.consecutive_fail = 0 if unaided_correct else primary.consecutive_fail + 1
    if item.kind == "conceptual":
        primary.check_done = True
    state.remember_item(item.id)
    return changes


def record_misconception(state: LearnerState, misconception_id: str) -> int:
    state.unresolved[misconception_id] = state.unresolved.get(misconception_id, 0) + 1
    return state.unresolved[misconception_id]


def resolve_misconception(state: LearnerState, misconception_id: str) -> None:
    state.unresolved.pop(misconception_id, None)


def mastery_band(p: float, threshold: float) -> str:
    """Words for the open learner model, so learners are not shown bare probabilities alone."""
    if p >= threshold:
        return "Mastered"
    if p >= 0.70:
        return "Proficient"
    if p >= 0.40:
        return "Developing"
    return "Beginning"
