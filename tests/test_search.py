"""Tests of the search module: the A* route planner and the breadth-first formula probe."""

import re
from pathlib import Path

from streamlit.testing.v1 import AppTest

from jouletutor.search import (
    _best_first,
    concept_guess,
    items_to_mastery,
    plan_formulas,
    plan_route,
)

ROOT = Path(__file__).resolve().parent.parent


def fresh(kb):
    return {cid: c.prior for cid, c in kb.concepts.items()}


def test_items_to_mastery_matches_the_worked_example(kb):
    # Section 4.3.3: from a prior of 0.25, two unaided correct answers pass the 0.95 threshold.
    cid = "KC_WorkByConstantForce"
    c = kb.concepts[cid]
    assert c.prior == 0.25
    assert items_to_mastery(c.prior, concept_guess(kb, cid), c.slip, c.learn, kb.policy.mastery) == 2


def test_routes_respect_prerequisites_and_cover_what_is_missing(kb):
    mastery = fresh(kb)
    threshold = kb.policy.mastery
    for target, concept in kb.concepts.items():
        route = plan_route(kb, mastery, target)
        studied = [s.concept for s in route.steps]
        assert studied[-1] == target
        needed = {c for c in (*concept.all_prereqs, target) if mastery[c] < threshold}
        assert set(studied) == needed and len(studied) == len(needed)
        for i, cid in enumerate(studied):
            for p in kb.concepts[cid].direct_prereqs:
                assert mastery[p] >= threshold or p in studied[:i], (target, cid, p)
        assert route.total_items == sum(s.items for s in route.steps)


def test_exact_heuristic_lets_a_star_expand_only_the_route(kb):
    mastery = fresh(kb)
    for target in kb.concepts:
        route = plan_route(kb, mastery, target)
        assert route.expanded == len(route.steps)
        assert route.expanded <= route.expanded_ucs <= route.states - 1


def test_a_star_and_uniform_cost_search_agree_on_the_cost(kb):
    mastery = fresh(kb)
    threshold = kb.policy.mastery
    for target, concept in kb.concepts.items():
        route = plan_route(kb, mastery, target)
        todo = frozenset(s.concept for s in route.steps)
        cost = {s.concept: s.items for s in route.steps}
        prereqs = {c: kb.concepts[c].direct_prereqs for c in todo}
        mastered = frozenset(c for c, p in mastery.items() if p >= threshold)
        _, ucs_cost, _ = _best_first(todo, cost, prereqs, mastered, lambda c: kb.concepts[c].seq, False)
        assert ucs_cost == route.total_items


def test_a_mastered_goal_needs_no_route(kb):
    route = plan_route(kb, {cid: 0.99 for cid in kb.concepts}, "KC_RotationalPower")
    assert route.steps == () and route.total_items == 0


def test_more_mastery_never_lengthens_a_route(kb):
    low = fresh(kb)
    high = {c: min(0.9, p + 0.3) for c, p in low.items()}
    for target in kb.concepts:
        assert plan_route(kb, high, target).total_items <= plan_route(kb, low, target).total_items


def test_formula_plans_are_valid_chains(kb):
    for it in kb.numeric_items.values():
        plan = plan_formulas(kb, it)
        if not plan.steps:
            continue
        known = set(plan.known)
        for fid, q in plan.steps:
            f = kb.formulas[fid]
            assert (set(f.involves) | {f.defines}) - {q} <= known, (it.id, fid)
            known.add(q)
        assert plan.steps[-1][1] == it.target


def test_breadth_first_plans_are_never_longer_than_depth_first(kb):
    for it in kb.numeric_items.values():
        bfs, dfs = plan_formulas(kb, it), plan_formulas(kb, it, strategy="dfs")
        assert (bfs.steps is None) == (dfs.steps is None)
        if bfs.steps is not None:
            assert len(bfs.steps) <= len(dfs.steps)


def test_formula_probe_coverage_is_as_reported(kb):
    # Recorded in Section 4.4.4 of the report: update the report if this changes.
    plans = [plan_formulas(kb, it) for it in kb.numeric_items.values()]
    assert len(plans) == 44
    assert sum(p.steps is not None for p in plans) == 28


def test_kinds_extend_what_the_probe_can_plan(kb):
    # The evaluation adds links between kinds of quantity to test the probe's diagnosis (Section 4.4.4).
    item = kb.numeric_items["WAF_2"]
    assert plan_formulas(kb, item).steps is None
    plan = plan_formulas(kb, item, kinds={"Weight": ("Force",)})
    assert [f for f, _ in plan.steps] == ["WeightFormula", "FrictionForceFormula", "FrictionWorkFormula"]
    assert plan.steps[-1][1] == item.target


def test_search_module_contains_no_physics(kb):
    source = (ROOT / "jouletutor" / "search.py").read_text(encoding="utf-8")
    names = set(kb.quantities) | set(kb.formulas) | set(kb.concepts) | set(kb.numeric_items)
    found = [n for n in names if re.search(rf"\b{re.escape(n)}\b", source)]
    assert not found, found
    assert not re.search(r"\b9\.8", source)


def test_route_panel_on_the_progress_page():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    at.run()
    next(b for b in at.button if b.label.startswith("Explore with a demonstration learner")).click().run()
    next(r for r in at.radio if r.label.startswith("Go to")).set_value("Progress").run()
    assert not at.exception, [str(e.value) for e in at.exception]
    box = next(s for s in at.selectbox if s.label == "Concept you want to reach")
    assert any("A* search" in c.value for c in at.caption)
    box.set_value("KC_ForceComponents").run()
    assert not at.exception, [str(e.value) for e in at.exception]
