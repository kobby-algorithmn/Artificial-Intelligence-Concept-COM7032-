"""Free-body diagrams and sketches: their description in the ontology, the SVG drawn from it, and the
way the interface records that a learner looked at one."""

import math
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ontology"))
import content_pedagogy as PED  # noqa: E402

from jouletutor.storage import Store  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
FORCE_KINDS = {
    "WeightArrow",
    "NormalReactionArrow",
    "FrictionArrow",
    "BrakingForceArrow",
    "TensionArrow",
    "AppliedForceArrow",
    "DrivingForceArrow",
    "ResistiveForceArrow",
}
SLOTS = {
    "LevelSurface": {"displacement", "note"},
    "InclinedSurface": {"angle", "length", "height", "note"},
    "NoSurface": {"note"},
    "VerticalRise": {"height", "note"},
    "FreeFall": {"height", "speed_start", "speed_end"},
    "VerticalThrow": {"speed_start", "speed_end", "height"},
    "LevelMotion": {"speed", "note"},
    "SpeedChange": {"speed_start", "speed_end", "note"},
    "TrackDescent": {"height_start", "height_end", "speed_start", "speed_end"},
    "SlopeClimb": {"length", "height"},
    "Staircase": {"height", "note"},
}


def test_every_diagram_in_the_content_reaches_the_knowledge_base(kb):
    with_diagram = {i for i, item in kb.numeric_items.items() if item.diagram}
    assert with_diagram == set(PED.DIAGRAMS) and len(with_diagram) == 34
    kinds = [kb.numeric_items[i].diagram.kind for i in with_diagram]
    assert kinds.count("FreeBodyDiagram") == 19 and kinds.count("SituationSketch") == 15


def test_diagram_descriptions_are_complete(kb):
    for item in kb.numeric_items.values():
        d = item.diagram
        if d is None:
            continue
        assert d.layout in SLOTS, d.id
        assert {slot for slot, _ in d.labels} <= SLOTS[d.layout], d.id
        assert (d.slope is not None) == (d.layout in ("InclinedSurface", "SlopeClimb")), d.id
        if d.kind == "FreeBodyDiagram":
            assert d.layout in ("LevelSurface", "InclinedSurface", "NoSurface")
            kinds = [f.kind for f in d.forces]
            assert set(kinds) <= FORCE_KINDS and "WeightArrow" in kinds, d.id  # every body has weight
            weight = next(f for f in d.forces if f.kind == "WeightArrow")
            assert weight.direction == "-90" and not weight.from_surface  # always straight down
        else:
            assert not d.forces, d.id


def test_labels_never_give_the_answer_away(kb):
    for item in kb.numeric_items.values():
        if item.diagram is None:
            continue
        texts = [f.label for f in item.diagram.forces] + [t for _, t in item.diagram.labels]
        for text in texts:
            assert "{ans}" not in text and "{=" not in text, (item.id, text)
            for symbol in re.findall(r"\{(\w+)\}", text):  # placeholders are given values only
                assert symbol in {p.symbol for p in item.params}, (item.id, text)


@pytest.mark.parametrize("seed", range(12))
def test_every_diagram_draws_valid_accessible_svg(kb, engine, seed):
    for item in kb.numeric_items.values():
        if item.diagram is None:
            continue
        inst = engine.instantiate(item, seed)
        drawing = engine.diagram(inst)
        root = ET.fromstring(drawing.svg)  # well-formed XML
        assert root.get("role") == "img" and root.get("aria-labelledby")
        assert root.find(f"{SVG}title").text == drawing.title
        assert root.find(f"{SVG}desc").text == drawing.alt
        assert not re.search(r'[=",\s]-?(nan|inf)\b', drawing.svg), item.id  # every coordinate is finite
        assert "{" not in drawing.alt and "}" not in drawing.alt, item.id
        width, height = (float(v) for v in root.get("viewBox").split()[2:])
        assert 150 < width < 800 and 80 < height < 600, (item.id, width, height)
        for f in item.diagram.forces:
            assert f.name in drawing.alt  # every force is named in the text alternative
        assert not drawing.crowded, (item.id, drawing.crowded)


def test_no_label_is_left_on_top_of_another(kb, engine):
    """Labels move until they clear one another, over many instances of every diagram, including the
    sledge drawn to scale (WCF_3), whose short tension arrow brings its label close to the angle marker."""
    crowded = {
        (i, seed, label)
        for i, item in kb.numeric_items.items()
        if item.diagram
        for seed in range(60)
        for label in engine.diagram(engine.instantiate(item, seed)).crowded
    }
    assert not crowded, sorted(crowded)[:5]


def test_arrows_are_drawn_to_scale_only_when_every_force_is_known(kb, engine):
    expected = {
        i
        for i, d in PED.DIAGRAMS.items()
        if d["forces"] and all(f["magnitude"] for f in d["forces"])
    }
    drawn_to_scale = {
        i
        for i, item in kb.numeric_items.items()
        if item.diagram and engine.diagram(engine.instantiate(item, 3)).scaled
    }
    assert drawn_to_scale == expected and {"WCF_3", "WAF_3", "COE_4"} <= drawn_to_scale
    assert "FC_1" not in drawn_to_scale  # the sledge's weight is not given


def test_directions_are_evaluated_from_the_problem_numbers(kb, engine):
    item = kb.numeric_items["WCF_2"]
    inst = engine.instantiate(item, 5)
    drawing = engine.diagram(inst)
    theta = round(inst.raw["theta"])
    assert f"at {theta}° above the horizontal, forwards" in drawing.alt
    assert f"{theta}°" in drawing.svg  # the angle marker
    push = engine.diagram(engine.instantiate(kb.numeric_items["FC_2"], 5))
    assert "below the horizontal, forwards (a push)" in push.alt


def test_the_reasoner_classifies_problems_from_their_diagrams(kb):
    def members(cls):
        return {r[0] for r in kb.run_select(f"SELECT ?x WHERE {{ ?x rdf:type :{cls} }}", limit=200)[1]}

    friction = {
        i
        for i, d in PED.DIAGRAMS.items()
        if any(f["kind"] in ("FrictionArrow", "BrakingForceArrow") for f in d["forces"])
    }
    inclined = {i for i, d in PED.DIAGRAMS.items() if d["slope"]}
    assert members("FrictionProblem") == friction and "WET_3" in friction  # braking is friction
    assert members("InclinedPlaneProblem") == inclined


def test_an_older_database_gains_the_diagram_column(tmp_path):
    path = tmp_path / "old.sqlite3"
    with sqlite3.connect(path) as db:  # the attempt table as it was before diagrams were added
        db.execute(
            "CREATE TABLE attempt (id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, ts REAL NOT NULL, "
            "item TEXT NOT NULL, concept TEXT NOT NULL, kind TEXT NOT NULL, level INTEGER NOT NULL, "
            "activity TEXT NOT NULL, seed INTEGER, unaided_correct INTEGER NOT NULL, solved INTEGER NOT NULL, "
            "tries INTEGER NOT NULL, hints INTEGER NOT NULL, solution_revealed INTEGER NOT NULL, misconception TEXT, "
            "p_before REAL, p_after REAL)"
        )
    store = Store(path)
    store.log_attempt("old", item="FC_1", concept="KC_ForceComponents", kind="numeric", level=1,
                      activity="practice", seed=1, unaided_correct=False, solved=True, tries=1, hints=0,
                      solution_revealed=False, misconception=None, p_before=0.2, p_after=0.3, diagram_shown=True)
    assert store.attempts("old")[0]["diagram_shown"] == 1


def test_viewing_the_diagram_counts_as_help(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    from test_app import APP, button, no_errors, radio, sign_in

    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    sign_in(at, "ui_diagram")
    button(at, "Start").click().run()
    button(at, "I have read this").click().run()
    choice = radio(at, "Choose one answer")
    choice.set_value(choice.options[0])
    button(at, "Submit answer").click().run()
    button(at, "Next activity").click().run()
    no_errors(at)
    work, inst = at.session_state["work"], at.session_state["inst"]
    assert inst.item.concept == "KC_ForceComponents" and inst.item.diagram.kind == "FreeBodyDiagram"
    if work["options"]:
        pick = radio(at, "Select the relation")
        pick.set_value(next(f for f, ok in work["options"] if ok))
        button(at, "Confirm principle").click().run()
    button(at, "Show free-body diagram").click().run()
    no_errors(at)
    assert at.session_state["work"]["diagram"] is True
    title = f"Free-body diagram of the {inst.item.diagram.body}"
    assert any("<svg" in m.value and title in m.value for m in at.markdown)
    at.text_input[0].set_value(repr(inst.correct_si))
    at.selectbox[0].set_value(at.selectbox[0].options[0])
    button(at, "Check answer").click().run()
    no_errors(at)
    work = at.session_state["work"]
    assert work["solved"] and work["first"] is True and work["unaided"] is False  # right first time, but helped
    last = Store().attempts("ui_diagram")[-1]
    assert last["item"] == inst.item.id and last["diagram_shown"] == 1 and last["unaided_correct"] == 0
    assert math.isclose(last["p_after"], work["changes"]["KC_ForceComponents"][1])
