"""Creates a clearly labelled demonstration learner with synthetic history.

The dashboard is empty for a new learner, which makes it hard to show or mark.
``seed_demo`` runs one simulated learner through the real tutoring policy and
stores the resulting attempts, so that every chart has data.  The nickname is
always ``demo`` and the application labels it as simulated.
"""

from __future__ import annotations

import time

from .problem_engine import ProblemEngine
from .simulation import make_learner, run_adaptive
from .storage import Store

DEMO_CODE = "demo"


def seed_demo(kb, engine: ProblemEngine, store: Store, n_items: int = 38, seed: int = 21) -> None:
    store.delete_learner(DEMO_CODE)
    kb.forget_learner(DEMO_CODE)
    start = time.time() - n_items * 300  # spread the history over the preceding hours
    counter = {"n": 0}

    def hook(activity, item, item_seed, check, changes):
        counter["n"] += 1
        ts = start + counter["n"] * 300
        before, after = changes[item.concept]
        store.log_attempt(
            DEMO_CODE,
            item=item.id,
            concept=item.concept,
            kind=item.kind,
            level=item.level,
            activity=activity,
            seed=item_seed,
            unaided_correct=check.correct,
            solved=check.correct,
            tries=1,
            hints=0,
            solution_revealed=False,
            misconception=check.misconception,
            p_before=before,
            p_after=after,
            ts=ts,
        )
        if check.misconception and check.misconception != "MC_PrecisionOrRounding":
            store.log_misconception(DEMO_CODE, check.misconception, item.id, item.concept, ts=ts)

    learner = make_learner(kb, "average", seed)
    store.load(DEMO_CODE, kb)  # creates the learner row
    result = run_adaptive(
        kb, engine, learner, DEMO_CODE, max_items=n_items, hook=hook, forget=False
    )
    for misconception in set(m["misconception"] for m in store.misconception_events(DEMO_CODE)):
        if misconception not in result.state.unresolved:
            store.resolve_misconception(DEMO_CODE, misconception)
    store.save(result.state)
