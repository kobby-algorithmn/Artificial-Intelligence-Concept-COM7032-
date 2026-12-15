"""The tutoring model's *outer loop*: deciding what the learner should do next.

The decision combines three sources, in priority order:

1. the misconception record  -> targeted remediation when an error keeps recurring;
2. the prerequisite graph    -> step back to a weaker prerequisite after repeated failure,
                                and unlock a concept only when its prerequisites are mastered;
3. the mastery estimate      -> lesson, conceptual check, then problems whose difficulty
                                rises with P(known).

Every decision carries a plain-language reason, so the learner can see why the
tutor recommends an activity (an open, explainable learner model).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .ontology_service import OntologyService
from .student_model import LearnerState

NO_REMEDIATION = {"MC_PrecisionOrRounding"}  # slips that do not warrant a remediation activity


@dataclass
class Activity:
    kind: str  # lesson | concept_check | practice | remediation | review | complete
    concept: str | None = None
    item_id: str | None = None
    level: int | None = None
    reason: str = ""
    misconception: str | None = None
    evidence: dict = field(default_factory=dict)  # the facts behind the decision, for transparency


class TutorPolicy:
    def __init__(
        self,
        service: OntologyService,
        policy=None,
        *,
        remediation: bool = True,
        review: bool = True,
    ):
        self.kb = service
        self.p = policy or service.policy  # thresholds normally come from the ontology
        self.remediation = remediation  # the two switches exist for the ablation study
        self.review = review

    # ------------------------------------------------------------------ small helpers
    def is_mastered(self, state: LearnerState, concept_id: str) -> bool:
        return state.concepts[concept_id].p >= self.p.mastery

    def difficulty_for(self, p_known: float) -> int:
        """Difficulty rises with estimated mastery (keeping practice within reach but not trivial)."""
        if p_known >= self.p.level3:
            return 3
        return 2 if p_known >= self.p.level2 else 1

    def scaffolded(self, p_known: float) -> bool:
        """The 'choose the principle' step is shown to novices and faded out as mastery grows."""
        return p_known < self.p.fade

    def unlocked(self, state: LearnerState) -> list[str]:
        """Concepts open for study: asked of the ontology with a live SPARQL query."""
        self.kb.sync_learner(state.code, state.mastery, threshold=self.p.mastery)
        return self.kb.unlocked_concepts(state.code)

    def choose_item(self, state: LearnerState, concept_id: str, level: int):
        """An item of the wanted level that the learner has not just seen; nearest level otherwise."""
        for lvl in sorted({1, 2, 3}, key=lambda x: (abs(x - level), -x)):
            pool = self.kb.items_for(concept_id, lvl)
            if pool:
                fresh = [i for i in pool if i.id not in state.recent_items[-4:]]
                ranked = sorted(
                    fresh or pool,
                    key=lambda i: (
                        state.recent_items.index(i.id) if i.id in state.recent_items else -1,
                        i.id,
                    ),
                )
                return ranked[0]
        return None

    # ------------------------------------------------------------------ the decision
    def next_activity(self, state: LearnerState, preferred: str | None = None) -> Activity:
        kb, pol = self.kb, self.p
        unlocked = self.unlocked(state)
        mastered = [c for c in kb.concepts if self.is_mastered(state, c)]
        label = lambda cid: kb.concepts[cid].label  # noqa: E731

        # 1. A misconception that keeps recurring is addressed before new material.
        for mid, count in sorted(state.unresolved.items(), key=lambda kv: -kv[1]):
            if self.remediation and count >= pol.remediation_trigger and mid not in NO_REMEDIATION:
                open_to_learner = (
                    set(unlocked)
                    | set(mastered)
                    | {c for c, s in state.concepts.items() if s.attempts}
                )
                candidates = kb.diagnostic_items(mid, open_to_learner)
                fresh = [i for i in candidates if i.id not in state.recent_items[-3:]]
                item = (fresh or candidates or [None])[0]
                m = kb.misconceptions[mid]
                return Activity(
                    "remediation",
                    item.concept if item else None,
                    item.id if item else None,
                    item.level if item else None,
                    misconception=mid,
                    reason=f'The error "{m.label}" has been diagnosed {count} times. '
                    "A short explanation and a targeted question check whether it is resolved.",
                    evidence={
                        "misconception": mid,
                        "diagnoses": count,
                        "rule": f"diagnoses >= {pol.remediation_trigger}",
                    },
                )

        # 2. Choose the concept to work on.
        if preferred and (preferred in unlocked or preferred in mastered):
            focus = preferred
        elif state.current_concept in unlocked:
            focus = state.current_concept
        elif unlocked:
            focus = unlocked[0]  # lowest position in the teaching sequence
        else:
            return Activity(
                "complete",
                reason="Every concept in the curriculum has reached the mastery threshold. "
                "Mixed challenge problems are available for consolidation.",
                evidence={"mastered": len(mastered), "concepts": len(kb.concepts)},
            )
        concept, cs = kb.concepts[focus], state.concepts[focus]

        # 3. Repeated failure: re-route through the weakest prerequisite (found via the inferred closure).
        if self.review and cs.consecutive_fail >= pol.struggle_trigger:
            if concept.all_prereqs:
                weakest = min(concept.all_prereqs, key=lambda c: state.concepts[c].p)
                item = self.choose_item(state, weakest, 2)
                return Activity(
                    "review",
                    weakest,
                    item.id if item else None,
                    item.level if item else None,
                    reason=f'{cs.consecutive_fail} problems on "{concept.label}" in a row were not solved unaided. '
                    f'Its weakest prerequisite, "{label(weakest)}", is reviewed before continuing.',
                    evidence={
                        "struggling_on": focus,
                        "consecutive_unaided_failures": cs.consecutive_fail,
                        "weakest_prerequisite": weakest,
                        "prerequisite_mastery": round(state.concepts[weakest].p, 3),
                    },
                )
            return Activity(
                "lesson",
                focus,
                reason=f'{cs.consecutive_fail} problems on "{concept.label}" in a row were not solved unaided. '
                "This concept has no prerequisites, so its lesson and worked example are revisited.",
                evidence={
                    "struggling_on": focus,
                    "consecutive_unaided_failures": cs.consecutive_fail,
                },
            )

        # 4. Normal progression within the concept: lesson -> conceptual check -> graded problems.
        if not cs.lesson_seen:
            if concept.direct_prereqs:
                why = (
                    "It is unlocked because its prerequisites are mastered: "
                    + ", ".join(f'"{label(p)}"' for p in concept.direct_prereqs)
                    + "."
                )
            else:
                why = "It is an entry point with no prerequisites."
            return Activity(
                "lesson",
                focus,
                reason=f'"{concept.label}" is next in the teaching sequence. {why}',
                evidence={
                    "prerequisites": list(concept.direct_prereqs),
                    "prerequisite_mastery": {
                        p: round(state.concepts[p].p, 3) for p in concept.direct_prereqs
                    },
                },
            )
        if not cs.check_done:
            questions = [
                q for q in kb.conceptual_for(focus) if q.id not in state.recent_items
            ] or kb.conceptual_for(focus)
            if questions:
                return Activity(
                    "concept_check",
                    focus,
                    questions[0].id,
                    1,
                    reason="A conceptual question comes first, to check the idea before any calculation.",
                    evidence={"mastery": round(cs.p, 3)},
                )
        level = self.difficulty_for(cs.p)
        item = self.choose_item(state, focus, level)
        if self.is_mastered(state, focus):
            reason = f'"{concept.label}" is already mastered; this is optional extra practice at level {item.level}.'
        else:
            reason = (
                f'Estimated mastery of "{concept.label}" is {cs.p:.0%}, so a level-{level} problem is selected '
                f"(level 2 from {pol.level2:.0%}, level 3 from {pol.level3:.0%}; mastery at {pol.mastery:.0%})."
            )
        return Activity(
            "practice",
            focus,
            item.id,
            item.level,
            reason=reason,
            evidence={
                "mastery": round(cs.p, 3),
                "selected_level": item.level,
                "scaffold_shown": self.scaffolded(cs.p),
            },
        )

    def after_review(self, state: LearnerState, struggling_concept: str) -> None:
        """Called once a review or re-teach activity has been issued, so the trigger does not fire again at once."""
        state.concepts[struggling_concept].consecutive_fail = 0

    def progress(self, state: LearnerState) -> dict:
        mastered = sum(self.is_mastered(state, c) for c in self.kb.concepts)
        return {
            "mastered": mastered,
            "total": len(self.kb.concepts),
            "mean_mastery": sum(s.p for s in state.concepts.values()) / max(len(state.concepts), 1),
        }
