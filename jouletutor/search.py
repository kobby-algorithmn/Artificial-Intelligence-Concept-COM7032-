"""Search in the tutor: a route planner (A*) and a formula planner (breadth-first search).

Both are posed as state-space searches (Russell and Norvig, 2021, chapter 3) and read everything they
need from the ontology service, so the code contains no physics.

Route planning (A*).  A learner chooses a concept to reach.  A state is the set of concepts studied so
far on the way; an action studies a concept whose prerequisites are mastered or already studied; its
cost is the least number of unaided correct answers that would take the concept's mastery estimate past
the threshold under Bayesian knowledge tracing.  The heuristic adds those costs over the concepts still
to study.  Every one of them has to be studied and no cost depends on the order, so the heuristic is
exact (admissible and consistent) and A* expands only the states on the route it returns.  Uniform-cost
search, the same algorithm without the heuristic, is run on the same problem for comparison.

Formula planning (breadth-first search), used as a probe of the ontology.  A state is the set of quantity
types known; a formula can supply any one of its quantities once all its other quantities are known.
Breadth-first search returns a plan with the fewest formulas, or reports that none exists.  Depth-first
search is provided for comparison: it finds a plan too, but not necessarily the shortest.
"""

from __future__ import annotations

import heapq
import itertools
from collections import deque
from dataclasses import dataclass

from .student_model import bkt_update

MAX_ITEMS = 20  # cap on the items counted for one concept


# --------------------------------------------------------------------------- route planning (A*)
@dataclass(frozen=True)
class RouteStep:
    concept: str
    p_now: float  # current mastery estimate
    items: int  # least number of unaided correct answers to reach the threshold


@dataclass(frozen=True)
class Route:
    target: str
    steps: tuple  # RouteStep, in study order
    total_items: int
    expanded: int  # states expanded by A*
    expanded_ucs: int  # states expanded by uniform-cost search on the same problem
    states: int  # orders of study the prerequisites allow (states in the search space)


def items_to_mastery(p: float, guess: float, slip: float, learn: float, threshold: float) -> int:
    """Least number of consecutive unaided correct answers that takes ``p`` to ``threshold``."""
    n = 0
    while p < threshold and n < MAX_ITEMS:
        p = bkt_update(p, True, guess, slip, learn)
        n += 1
    return n


def concept_guess(kb, cid: str) -> float:
    """Lowest guess rate among the concept's numerical problems (so the item count is a lower bound)."""
    rates = [it.guess for it in kb.numeric_items.values() if cid in it.concepts]
    rates = rates or [it.guess for it in kb.conceptual_items.values() if cid in it.concepts]
    return min(rates) if rates else 0.0


def _best_first(todo: frozenset, cost: dict, prereqs: dict, mastered: frozenset, order, use_h: bool):
    """A* (use_h) or uniform-cost search over the sets of concepts studied.  Returns (path, cost, expanded)."""

    def h(state):
        return sum(cost[c] for c in todo - state) if use_h else 0

    tie = itertools.count()
    start = frozenset()
    best = {start: 0}
    frontier = [(h(start), 0, next(tie), start, ())]
    expanded = 0
    while frontier:
        _, neg_g, _, state, path = heapq.heappop(frontier)
        g = -neg_g
        if g > best.get(state, g):
            continue  # a cheaper way to this state was found after this entry was queued
        if state == todo:
            return path, g, expanded
        expanded += 1
        for c in sorted(todo - state, key=order):
            if all(p in mastered or p in state for p in prereqs[c]):
                nxt, g2 = state | {c}, g + cost[c]
                if g2 < best.get(nxt, g2 + 1):
                    best[nxt] = g2
                    # equal f values are broken towards the deeper state, then by curriculum order
                    heapq.heappush(frontier, (g2 + h(nxt), -g2, next(tie), nxt, path + (c,)))
    return None, None, expanded


def _count_states(todo: frozenset, prereqs: dict, mastered: frozenset) -> int:
    """Number of sets of concepts that can have been studied in some order the prerequisites allow."""
    seen, queue = {frozenset()}, deque([frozenset()])
    while queue:
        state = queue.popleft()
        for c in todo - state:
            if all(p in mastered or p in state for p in prereqs[c]):
                nxt = state | {c}
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
    return len(seen)


def plan_route(kb, mastery: dict, target: str, threshold: float | None = None) -> Route:
    """Cheapest order of study that reaches ``target`` from the learner's current mastery estimates."""
    threshold = kb.policy.mastery if threshold is None else threshold
    mastered = frozenset(c for c, p in mastery.items() if p >= threshold)
    concept = kb.concepts[target]
    todo = frozenset(c for c in (*concept.all_prereqs, target) if c not in mastered)
    if not todo:
        return Route(target, (), 0, 0, 0, 1)
    prereqs = {c: kb.concepts[c].direct_prereqs for c in todo}
    cost = {}
    for c in todo:
        k = kb.concepts[c]
        cost[c] = max(1, items_to_mastery(mastery[c], concept_guess(kb, c), k.slip, k.learn, threshold))

    def order(c):
        return kb.concepts[c].seq

    path, total, expanded = _best_first(todo, cost, prereqs, mastered, order, use_h=True)
    _, _, expanded_ucs = _best_first(todo, cost, prereqs, mastered, order, use_h=False)
    steps = tuple(RouteStep(c, mastery[c], cost[c]) for c in path)
    return Route(target, steps, total, expanded, expanded_ucs, _count_states(todo, prereqs, mastered))


# --------------------------------------------------------------------------- formula planning (BFS)
@dataclass(frozen=True)
class FormulaPlan:
    item: str
    target: str
    known: tuple  # quantity types known at the start
    steps: tuple | None  # (formula, quantity it supplies), in order; None if no plan exists
    expanded: int


def known_quantities(kb, item) -> frozenset:
    """Quantity types given in the problem, plus those whose value is a physical constant in the ontology."""
    constants = {q.id for q in kb.quantities.values() if q.symbol in kb.constants}
    return frozenset(p.quantity for p in item.params) | constants


def _moves(kb, formulas, known: frozenset):
    for fid in formulas:
        f = kb.formulas[fid]
        quantities = set(f.involves) | {f.defines}
        for q in sorted(quantities - known):
            if quantities - {q} <= known:
                yield fid, q


def _close(known: frozenset, kinds: dict) -> frozenset:
    """Add the quantity types that each known quantity also counts as (a subtype counts as its supertype)."""
    return known.union(*(kinds.get(q, ()) for q in known))


def plan_formulas(kb, item, formulas=None, strategy: str = "bfs", kinds=None) -> FormulaPlan:
    """Search for a chain of ontology formulas from the given quantities to the item's target quantity.
    ``kinds`` maps a quantity type to the types it also counts as; the ontology states none, and the
    evaluation uses it to test what a richer ontology would allow."""
    formulas = tuple(sorted(kb.formulas)) if formulas is None else tuple(formulas)
    kinds = kinds or {}
    start = _close(known_quantities(kb, item), kinds)
    if item.target in start:
        return FormulaPlan(item.id, item.target, tuple(sorted(start)), (), 0)
    frontier = deque([(start, ())])
    seen = {start}
    expanded = 0
    while frontier:
        known, plan = frontier.popleft() if strategy == "bfs" else frontier.pop()
        expanded += 1
        for fid, q in _moves(kb, formulas, known):
            step = plan + ((fid, q),)
            nxt = _close(known | {q}, kinds)
            if item.target in nxt:
                return FormulaPlan(item.id, item.target, tuple(sorted(start)), step, expanded)
            if nxt not in seen:
                seen.add(nxt)
                frontier.append((nxt, step))
    return FormulaPlan(item.id, item.target, tuple(sorted(start)), None, expanded)
