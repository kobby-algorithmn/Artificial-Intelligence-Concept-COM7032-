"""Generates problem instances from ontology templates and diagnoses answers.

This is the tutor's *inner loop*: everything that happens within one problem
(instantiation, hints, checking, misconception diagnosis, worked solution).
No physics is coded here.  Formulas, parameter ranges, unit factors, hints and
mal-rules all arrive from the ontology through ``OntologyService``.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from .diagrams import Drawing, draw
from .ontology_service import ConceptualItem, NumericItem, OntologyService
from .safe_eval import EvaluationError, safe_eval

MAX_RESAMPLES = 60


# --------------------------------------------------------------------------
@dataclass
class ProblemInstance:
    """One concrete problem: a template plus the numbers drawn for it."""

    item: NumericItem
    seed: int
    raw: dict[str, float]  # values as printed in the question
    si: dict[str, float]  # the same values converted to SI units
    env: dict[str, float]  # evaluation environment (SI values, raw_ values, constants)
    correct_si: float  # correct answer in SI units
    display_unit: str  # unit id in which the model answer is shown
    correct_display: float  # correct answer in the display unit
    malrule_values: dict[str, float] = field(
        default_factory=dict
    )  # mal-rule id -> predicted wrong answer (SI)
    stem: str = ""


@dataclass
class CheckResult:
    """Outcome of checking one answer."""

    status: str  # correct | near_miss | misconception | unit_error | incorrect | invalid
    correct: bool
    misconception: str | None = None
    matched_rule: str | None = None
    message: str = ""
    student_si: float | None = None
    relative_error: float | None = None


# --------------------------------------------------------------------------
def format_number(value: float, sig: int = 3, strip: bool = False) -> str:
    """Round to ``sig`` significant figures.  ``strip`` drops trailing zeros (120.0 -> 120), which reads
    better for intermediate values; final answers keep all ``sig`` figures (9.90, not 9.9)."""
    if value == 0 or not math.isfinite(value):
        return "0"
    digits = sig - int(math.floor(math.log10(abs(value)))) - 1
    # Python's round() rounds halves to the nearest even digit (1006.5 -> 1006); learners are taught, and
    # calculators apply, 'round half up', so the decimal module is used on the printed form of the number.
    rounded = float(
        Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    )
    if abs(rounded) >= 1e7 or abs(rounded) < 1e-4:
        return f"{rounded:.{sig - 1}e}"
    if digits <= 0:
        return f"{int(rounded):,}".replace(",", " ")
    text = f"{rounded:.{digits}f}"
    if strip and "." in text:
        text = text.rstrip("0").rstrip(".")
    if abs(rounded) >= 10000:  # group the integer part of large decimals too
        whole, _, frac = text.partition(".")
        text = f"{int(whole):,}".replace(",", " ") + (("." + frac) if frac else "")
    return text


def format_raw(value: float) -> str:
    """Print a given value exactly as generated (no trailing zeros)."""
    if abs(value - round(value)) < 1e-9:
        return (
            f"{int(round(value)):,}".replace(",", " ")
            if abs(value) >= 10000
            else str(int(round(value)))
        )
    return f"{value:.4f}".rstrip("0").rstrip(".")


def parse_number(text: str) -> float | None:
    """Parse a learner's numerical entry.  Accepts '1 250', '1,250.5', '3.2e4' and '3.2 x 10^4'."""
    if text is None:
        return None
    s = str(text).strip().replace("−", "-").replace("×", "x")
    if not s or len(s) > 40:
        return None
    s = re.sub(r"\s*[xX*]\s*10\s*\^\s*\(?\s*([+-]?\d+)\s*\)?", r"e\1", s)
    s = s.replace(" ", "").replace(" ", "")
    if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", s):  # 1,250.5 -> thousands separators
        s = s.replace(",", "")
    elif s.count(",") == 1 and "." not in s:  # 3,5 -> decimal comma
        s = s.replace(",", ".")
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", s):
        return None
    value = float(s)
    return value if math.isfinite(value) else None


def close(a: float, b: float, tolerance: float) -> bool:
    """Relative comparison that also behaves when the reference value is zero."""
    return abs(a - b) <= tolerance * max(abs(b), 1e-12)


# --------------------------------------------------------------------------
class ProblemEngine:
    def __init__(self, service: OntologyService):
        self.kb = service
        self.tolerance = service.policy.tolerance
        self.near_miss = service.policy.near_miss

    # ------------------------------------------------------------------ instantiation
    def instantiate(self, item: NumericItem, seed: int) -> ProblemInstance:
        """Draw parameter values for a template.

        Values are redrawn until every mal-rule predicts an answer that differs clearly from the
        correct answer and from the other mal-rules.  This guarantees that each generated problem can
        actually discriminate between the misconceptions it is meant to diagnose (for example, an
        angle at which sin and cos coincide would hide a sine/cosine swap).
        """
        rng = random.Random(seed)
        fallback, last_error = None, None
        for _ in range(MAX_RESAMPLES):
            raw = {p.symbol: self._draw(p, rng) for p in item.params}
            try:
                instance = self._build(item, seed, raw)
            except EvaluationError as exc:  # e.g. square root of a negative number: redraw
                last_error = exc
                continue
            if self._discriminating(instance):
                return instance
            fallback = instance
        if fallback is None:
            raise EvaluationError(f"could not instantiate {item.id}: {last_error}")
        return fallback  # a valid, if less diagnostic, draw

    @staticmethod
    def _draw(p, rng: random.Random) -> float:
        if p.choices:
            return float(rng.choice(p.choices))
        n_steps = int(round((p.hi - p.lo) / p.step))
        decimals = max(0, -int(math.floor(math.log10(p.step))) if p.step < 1 else 0)
        return round(p.lo + rng.randint(0, n_steps) * p.step, decimals + 2)

    def _build(self, item: NumericItem, seed: int, raw: dict[str, float]) -> ProblemInstance:
        units = self.kb.units
        si = {p.symbol: raw[p.symbol] * units[p.unit].factor for p in item.params}
        env = dict(self.kb.constants)
        env.update(si)
        env.update({f"raw_{k}": v for k, v in raw.items()})
        correct = safe_eval(item.answer_expr, env)
        display = units[item.answer_unit]
        malvalues = {}
        for rule in item.malrules:
            try:
                malvalues[rule.id] = safe_eval(rule.expr, env)
            except EvaluationError:
                continue  # this wrong method gives no real answer for these numbers
        stem = item.stem
        for p in item.params:
            stem = stem.replace("{" + p.symbol + "}", format_raw(raw[p.symbol]))
        return ProblemInstance(
            item, seed, raw, si, env, correct, display.id, correct / display.factor, malvalues, stem
        )

    def _discriminating(self, inst: ProblemInstance) -> bool:
        margin = 3 * self.tolerance
        item = inst.item
        if inst.correct_si <= 0 or len(inst.malrule_values) < len(item.malrules):
            return False
        predicted = [(inst.malrule_values[r.id], r.misconception) for r in item.malrules]
        if any(close(v, inst.correct_si, margin) for v, _ in predicted):
            return False  # a wrong method must not give the right answer
        for i, (a, m_a) in enumerate(predicted):  # two different misconceptions must not coincide
            for b, m_b in predicted[i + 1 :]:
                if m_a != m_b and close(a, b, margin):
                    return False
        for rule in self._generic_rules(item):  # ... nor be confused with a generic ratio slip
            target = inst.correct_si * rule.ratio
            if any(m != rule.misconception and close(v, target, margin) for v, m in predicted):
                return False
        return True

    def _generic_rules(self, item: NumericItem):
        """Generic ratio rules that apply to this item (see appliesWhenExpressionMentions)."""
        names = set(re.findall(r"[A-Za-z_]\w*", item.answer_expr))
        for rule in self.kb.generic_rules:
            if not rule.needs or names & {n.strip() for n in rule.needs.split(",")}:
                yield rule

    # ------------------------------------------------------------------ checking a numerical answer
    def check(self, inst: ProblemInstance, value_text: str, unit_id: str) -> CheckResult:
        """Check a numerical answer and, if it is wrong, try to explain *why* it is wrong."""
        value = parse_number(value_text)
        if value is None:
            return CheckResult(
                "invalid",
                False,
                message="Enter the answer as a number, for example 1250 or 1.25e3.",
            )
        kb, item = self.kb, inst.item
        unit = kb.units.get(unit_id)
        if unit is None:
            return CheckResult("invalid", False, message="Choose a unit for the answer.")
        tol = self.tolerance

        if not kb.commensurable(unit_id, item.target):
            # Right number, wrong kind of unit?  Compare against the SI value and the displayed value.
            if close(value, inst.correct_si, tol) or close(value, inst.correct_display, tol):
                return CheckResult(
                    "unit_error",
                    False,
                    "MC_WrongUnitDimension",
                    message=f"The number is right, but {unit.symbol} is not a unit of "
                    f"{kb.quantities[item.target].label.lower()}.",
                )
            student_si = value  # carry on diagnosing the number as if it were in SI
            unit_note = f" Also check the unit: {unit.symbol} does not measure {kb.quantities[item.target].label.lower()}."
        else:
            student_si = value * unit.factor
            unit_note = ""

        error = abs(student_si - inst.correct_si) / max(abs(inst.correct_si), 1e-12)
        if error <= tol and not unit_note:
            return CheckResult(
                "correct", True, message="Correct.", student_si=student_si, relative_error=error
            )

        for rule in item.malrules:  # 1. problem-specific mal-rules
            predicted = inst.malrule_values.get(rule.id)
            if predicted is not None and close(student_si, predicted, tol):
                return CheckResult(
                    "misconception",
                    False,
                    rule.misconception,
                    rule.id,
                    self._explain(rule.misconception) + unit_note,
                    student_si,
                    error,
                )
        for rule in self._generic_rules(item):  # 2. generic ratio mal-rules
            if close(student_si, inst.correct_si * rule.ratio, tol):
                status = (
                    "near_miss"
                    if rule.misconception == "MC_PrecisionOrRounding"
                    else "misconception"
                )
                return CheckResult(
                    status,
                    False,
                    rule.misconception,
                    rule.id,
                    self._explain(rule.misconception) + unit_note,
                    student_si,
                    error,
                )
        if error <= self.near_miss:  # 3. close, but outside tolerance
            return CheckResult(
                "near_miss",
                False,
                "MC_PrecisionOrRounding",
                None,
                "Very close. "
                + kb.misconceptions["MC_PrecisionOrRounding"].remediation
                + unit_note,
                student_si,
                error,
            )
        return CheckResult(
            "incorrect",
            False,
            None,
            None,
            "That is not the expected value, and it does not match a known error pattern. "
            "Check each step against the hint ladder." + unit_note,
            student_si,
            error,
        )

    def _explain(self, misconception_id: str) -> str:
        m = self.kb.misconceptions[misconception_id]
        return f"{m.label}. {m.remediation}"

    # ------------------------------------------------------------------ conceptual questions
    def check_option(self, item: ConceptualItem, option_id: str) -> CheckResult:
        option = next((o for o in item.options if o.id == option_id), None)
        if option is None:
            return CheckResult("invalid", False, message="Choose one of the options.")
        if option.correct:
            return CheckResult("correct", True, message=option.feedback)
        if option.misconception:
            m = self.kb.misconceptions[option.misconception]
            return CheckResult(
                "misconception",
                False,
                option.misconception,
                option.id,
                f"{option.feedback} {m.remediation}",
            )
        return CheckResult("incorrect", False, message=option.feedback)

    # ------------------------------------------------------------------ hints and worked solution
    def render(self, inst: ProblemInstance, text: str) -> str:
        """Fill a step or hint template: {x} -> stated value, {=expr} -> SI expression, {ans}/{unit}."""
        unit = self.kb.units[inst.display_unit]

        def expression(match: re.Match) -> str:  # intermediate values carry one guard digit
            return format_number(safe_eval(match.group(1), inst.env), sig=4, strip=True)

        out = re.sub(r"\{=([^{}]+)\}", expression, text)
        out = out.replace("{ans}", format_number(inst.correct_display)).replace(
            "{unit}", unit.symbol
        )
        for symbol, value in inst.raw.items():
            out = out.replace("{" + symbol + "}", format_raw(value))
        return out

    def hint(self, inst: ProblemInstance, level: int) -> str:
        """Hint ladder: 1 pointing, 2 teaching, 3 bottom-out (the substitution, not the final value)."""
        level = max(1, min(3, level))
        return self.render(inst, inst.item.hints[level - 1])

    def worked_solution(self, inst: ProblemInstance) -> list[str]:
        return [self.render(inst, step) for step in inst.item.steps]

    def diagram(self, inst: ProblemInstance) -> Drawing | None:
        """The free-body diagram or sketch of this instance, drawn from its description in the ontology."""
        spec = inst.item.diagram
        if spec is None:
            return None
        return draw(
            spec,
            lambda expr: safe_eval(expr, inst.env),
            lambda text: self.render(inst, text),
            uid=f"jt-{inst.item.id}-{inst.seed}",
        )

    def strategy_options(self, inst: ProblemInstance, n: int = 4) -> list[tuple[str, bool]]:
        """Options for the 'which principle applies?' scaffold: the required formula plus distractors
        taken from the formulas of neighbouring concepts in the ontology."""
        kb, item = self.kb, inst.item
        correct = item.principal_formula
        concept = kb.concepts[item.concept]
        neighbours = list(concept.direct_prereqs) + [
            c.id
            for c in kb.concepts.values()
            if item.concept in c.direct_prereqs or c.topic == concept.topic
        ]
        pool = []
        for cid in neighbours + list(kb.concepts):
            for f in kb.concepts[cid].formulas:
                if f not in item.formulas and f not in pool:
                    pool.append(f)
        rng = random.Random(inst.seed + 17)
        distractors = pool[: max(n - 1, 0) + 2]
        rng.shuffle(distractors)
        options = [(correct, True)] + [(f, False) for f in distractors[: n - 1]]
        rng.shuffle(options)
        return options
