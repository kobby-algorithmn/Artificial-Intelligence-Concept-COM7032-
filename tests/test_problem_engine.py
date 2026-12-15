"""The inner loop: problem generation, answer checking, misconception diagnosis, hints and solutions."""

import math

import pytest

from jouletutor.ontology_service import OntologyService
from jouletutor.problem_engine import close, format_number, format_raw, parse_number

SEEDS = range(20)
_kb = OntologyService()
ITEM_IDS = sorted(_kb.numeric_items)


@pytest.mark.parametrize("item_id", ITEM_IDS)
def test_generation_checking_and_diagnosis(kb, engine, item_id):
    item = kb.numeric_items[item_id]
    si_unit = kb.quantities[item.target].si_unit
    for seed in SEEDS:
        inst = engine.instantiate(item, seed)
        assert inst.correct_si > 0 and math.isfinite(inst.correct_si)
        assert engine._discriminating(inst), f"{item_id} seed {seed} cannot separate its mal-rules"
        assert "{" not in inst.stem

        # the model answer, rounded to 3 s.f. as a learner would enter it, is accepted
        assert engine.check(inst, format_number(inst.correct_display), inst.display_unit).correct
        assert engine.check(inst, repr(inst.correct_si), si_unit).correct
        # ... and in every other unit of the same kind (e.g. kJ, MJ, kWh for an energy)
        for unit in kb.answer_units(item):
            if kb.commensurable(unit.id, item.target):
                assert engine.check(
                    inst, repr(inst.correct_si / unit.factor), unit.id
                ).correct, unit.id

        # every mal-rule answer is diagnosed as the misconception it models
        for rule in item.malrules:
            result = engine.check(inst, repr(inst.malrule_values[rule.id]), si_unit)
            assert not result.correct
            assert result.misconception == rule.misconception, f"{item_id} seed {seed}: {rule.expr}"

        # a wrong value that is not close to any modelled error is rejected WITHOUT a diagnosis
        modelled = [
            *inst.malrule_values.values(),
            *(inst.correct_si * g.ratio for g in kb.generic_rules),
        ]
        clean = [
            inst.correct_si * k
            for k in (1.37, 1.61, 2.3, 0.57)
            if all(abs(inst.correct_si * k - v) > 0.05 * abs(v) for v in modelled)
        ]
        assert clean, f"{item_id} seed {seed}: no undiagnosable wrong value found"
        for value in clean:
            wrong = engine.check(inst, repr(value), si_unit)
            assert (
                wrong.status == "incorrect"
                and wrong.misconception is None
                and wrong.matched_rule is None
            )

        # hints and worked solution render completely and the solution ends with the answer
        texts = [engine.hint(inst, level) for level in (1, 2, 3)] + engine.worked_solution(inst)
        assert all(t and "{" not in t and "}" not in t for t in texts)
        answer = format_number(inst.correct_display)
        assert answer in texts[-1]
        # the bottom-out hint is the substitution step: it must stop short of stating the result
        bottom_out = engine.hint(inst, 3)
        stated = bottom_out.rsplit("=", 1)[-1].strip(" .")
        assert (
            bottom_out != texts[-1] and not stated.startswith(answer + " ") and stated != answer
        ), "bottom-out hint reveals the answer"


@pytest.mark.parametrize("item_id", ITEM_IDS)
def test_generation_is_deterministic(kb, engine, item_id):
    item = kb.numeric_items[item_id]
    assert engine.instantiate(item, 42).raw == engine.instantiate(item, 42).raw
    assert any(
        engine.instantiate(item, s).raw != engine.instantiate(item, 42).raw for s in range(1, 6)
    )


def test_wrong_kind_of_unit_is_reported(kb, engine):
    inst = engine.instantiate(kb.numeric_items["WCF_1"], 3)
    result = engine.check(inst, repr(inst.correct_si), "watt")  # right number, unit of power
    assert result.status == "unit_error" and result.misconception == "MC_WrongUnitDimension"


def test_near_miss_and_unknown_error(kb, engine):
    inst = engine.instantiate(kb.numeric_items["KE_1"], 5)
    assert engine.check(inst, repr(inst.correct_si * 1.03), "joule").status == "near_miss"
    assert engine.check(inst, repr(inst.correct_si * 1.6), "joule").status == "incorrect"


def test_generic_ratio_rules(kb, engine):
    inst = engine.instantiate(kb.numeric_items["WCF_1"], 1)  # no specific unit mal-rule here
    assert (
        engine.check(inst, repr(inst.correct_si * 1000), "joule").misconception
        == "MC_PrefixOrUnitNotConverted"
    )
    assert engine.check(inst, repr(-inst.correct_si), "joule").misconception == "MC_SignError"
    inst = engine.instantiate(kb.numeric_items["WAG_1"], 1)
    assert (
        engine.check(inst, repr(inst.correct_si / 9.81 * 10), "joule").status == "near_miss"
    )  # used g = 10
    inst = engine.instantiate(kb.numeric_items["EFF_1"], 1)  # 0.42 entered as '0.42 %'
    assert (
        engine.check(inst, repr(inst.correct_si), "percent").misconception
        == "MC_PercentNotConverted"
    )


def test_invalid_entries_do_not_crash(kb, engine):
    inst = engine.instantiate(kb.numeric_items["KE_1"], 5)
    for text in ["", "abc", "1.2.3", "__import__('os')", "1e999", "5 J", None, "9" * 60]:
        assert engine.check(inst, text, "joule").status == "invalid"
    assert engine.check(inst, "10", "not_a_unit").status == "invalid"


@pytest.mark.parametrize(
    "text, value",
    [
        ("1250", 1250.0),
        (" 1 250 ", 1250.0),
        ("1,250.5", 1250.5),
        ("3,5", 3.5),
        ("1.25e3", 1250.0),
        ("1.25 x 10^3", 1250.0),
        ("1.25×10^-2", 0.0125),
        ("−4.2", -4.2),
        (".5", 0.5),
        ("+7", 7.0),
    ],
)
def test_parse_number_accepts_common_formats(text, value):
    assert parse_number(text) == pytest.approx(value)


@pytest.mark.parametrize(
    "value, sig, strip, expected",
    [
        (9.9045, 3, False, "9.90"),
        (135000, 3, False, "135 000"),
        (0.62531, 3, False, "0.625"),
        (120.0, 4, True, "120"),
        (886.506, 4, True, "886.5"),
        (1006.5, 4, True, "1 007"),
        (0.000123456, 3, False, "0.000123"),
        (47123.9, 3, False, "47 100"),
    ],
)
def test_format_number(value, sig, strip, expected):
    assert format_number(value, sig, strip) == expected


def test_format_raw_and_close():
    assert (
        format_raw(0.15) == "0.15"
        and format_raw(1500.0) == "1500"
        and format_raw(12000.0) == "12 000"
    )
    assert close(100.5, 100, 0.01) and not close(102, 100, 0.01) and close(0.0, 0.0, 0.01)


def test_conceptual_questions(kb, engine):
    for q in kb.conceptual_items.values():
        for option in q.options:
            result = engine.check_option(q, option.id)
            assert result.correct == option.correct
            assert result.misconception == option.misconception
            assert result.message
        assert engine.check_option(q, "no_such_option").status == "invalid"


def test_strategy_options_contain_the_principal_formula_once(kb, engine):
    for item in kb.numeric_items.values():
        options = engine.strategy_options(engine.instantiate(item, 9))
        assert len(options) == 4 and len({f for f, _ in options}) == 4
        assert [f for f, ok in options if ok] == [item.principal_formula]
