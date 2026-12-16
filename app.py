"""JouleTutor: Streamlit user interface.

Run with:   streamlit run app.py

The interface holds no physics.  Every lesson, problem, hint, unit and
diagnosis shown here is read from the OWL ontology through OntologyService.
"""

from __future__ import annotations

import re
import secrets
import shutil
import time

import altair as alt
import pandas as pd
import streamlit as st

from jouletutor import config
from jouletutor.competency import COMPETENCY_QUESTIONS
from jouletutor.demo import DEMO_CODE, seed_demo
from jouletutor.genai_tutor import LLMSettings, TutorChat
from jouletutor.ontology_service import OntologyService
from jouletutor.problem_engine import ProblemEngine, format_number
from jouletutor.storage import Store, valid_nickname
from jouletutor.student_model import (
    mastery_band,
    record_misconception,
    record_outcome,
    resolve_misconception,
)
from jouletutor.tutor_policy import Activity, TutorPolicy

st.set_page_config(
    page_title="JouleTutor", page_icon="⚡", layout="wide", initial_sidebar_state="expanded"
)

PAGES = [
    "My pathway",
    "Learn",
    "Practise",
    "Progress",
    "Ask the tutor",
    "Ontology explorer",
    "About and privacy",
]
ICONS = {
    "My pathway": ":material/route:",
    "Learn": ":material/menu_book:",
    "Practise": ":material/edit_square:",
    "Progress": ":material/monitoring:",
    "Ask the tutor": ":material/forum:",
    "Ontology explorer": ":material/account_tree:",
    "About and privacy": ":material/shield_person:",
}
ACTIVITY_LABEL = {
    "lesson": "Lesson",
    "concept_check": "Conceptual check",
    "practice": "Practice problem",
    "remediation": "Targeted remediation",
    "review": "Prerequisite review",
    "complete": "Curriculum complete",
}

CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1180px;}
.jt-card {border: 1px solid #D5DEEA; border-radius: 12px; padding: 1.0rem 1.2rem; background: #FFFFFF; margin-bottom: .8rem;}
.jt-card.accent {border-left: 6px solid #C99A2E; background: #FBF7EC;}
.jt-chip {display:inline-block; padding: .12rem .6rem; border-radius: 999px; font-size: .78rem; font-weight: 600; margin-right:.35rem;}
.jt-chip.mastered {background:#DCFCE7; color:#14532D;} .jt-chip.open {background:#DBE4FF; color:#1E3A8A;}
.jt-chip.locked {background:#E5E7EB; color:#374151;} .jt-chip.kind {background:#FDF1D6; color:#7A4E00;}
.jt-stem {font-size: 1.08rem; line-height: 1.55;}
.jt-small {color:#475569; font-size:.86rem;} section[data-testid='stSidebar'] h2 {border-bottom: 3px solid #E3B341; padding-bottom: .35rem;}
/* symbols with subscripts inside a sentence are set at the size of the text; displayed equations keep theirs */
.katex {font-size: 1em;} .katex-display > .katex {font-size: 1.21em;}
/* a button label that does not fit wraps onto a second line instead of being cut short */
button [data-testid="stMarkdownContainer"], button [data-testid="stMarkdownContainer"] p {
  white-space: normal; overflow: visible; text-overflow: clip;}
</style>
"""

# E_k, F_f, ΔE_p, W_net and F∥: the plain notation for subscripts used in the ontology's texts
SUBSCRIPT = re.compile(r"(?<![A-Za-z0-9_$\\])(Δ?)([A-Za-z])(?:_([A-Za-z0-9]{1,3})|(∥))(?![A-Za-z0-9_])")


def maths(text: str) -> str:
    """Typeset the subscripts in a text from the ontology (F_f becomes F with a subscript f) as inline
    maths, in an upright sans-serif face that matches the surrounding text."""
    if "$" in text:  # already maths (a language-model reply, say): leave it alone
        return text

    def typeset(m: re.Match) -> str:
        sub = f"\\mathsf{{{m[3]}}}" if m[3] else "\\parallel"
        return "$" + ("\\Delta" if m[1] else "") + f"\\mathsf{{{m[2]}}}_{{{sub}}}$"

    return SUBSCRIPT.sub(typeset, text)


# --------------------------------------------------------------------------- shared resources
@st.cache_resource(show_spinner="Loading the ontology and checking it with the reasoner ...")
def core():
    """Built once per server process and shared by all sessions."""
    kb = OntologyService()
    engine = ProblemEngine(kb)
    return kb, engine, TutorPolicy(kb), Store()


def S():
    return st.session_state


def go(page: str) -> None:
    """Navigate.  The sidebar radio owns the key 'nav', so the change is applied at the start of the next run."""
    S().page = page
    S().goto = page


def pct(p: float) -> str:
    """A mastery estimate as a percentage.  Capped at 99 %: the model is never certain."""
    return f"{min(p, 0.99):.0%}"


def chip(text: str, kind: str) -> str:
    return f"<span class='jt-chip {kind}'>{text}</span>"


def concept_status(policy: TutorPolicy, state, unlocked: list[str], cid: str) -> str:
    if policy.is_mastered(state, cid):
        return "mastered"
    return "open" if cid in unlocked else "locked"


# --------------------------------------------------------------------------- sign-in
def page_sign_in(kb, engine, store) -> None:
    st.markdown("## ⚡ JouleTutor")
    st.markdown(
        "##### An intelligent tutor for **work, energy and power**, driven by an OWL ontology"
    )
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown(
            "JouleTutor adapts to each learner. It keeps an estimate of how well every concept is understood, "
            "unlocks new concepts when their prerequisites are mastered, chooses the difficulty of each problem, "
            "and recognises common misconceptions from the answers given."
        )
        with st.form("signin"):
            nickname = st.text_input(
                "Choose a nickname",
                max_chars=config.MAX_NICKNAME_CHARS,
                help="2 to 24 letters, digits, '-' or '_'. Do not use your real name.",
            )
            submitted = st.form_submit_button(
                "Start learning", type="primary", icon=":material/login:"
            )
        if submitted:
            if not valid_nickname(nickname):
                st.error("Use 2 to 24 letters, digits, hyphens or underscores (no spaces).")
            elif nickname.lower() == DEMO_CODE:
                st.error("That nickname is reserved for the demonstration learner.")
            else:
                sign_in(kb, store, nickname)
                st.rerun()
        if st.button(
            "Explore with a demonstration learner",
            icon=":material/science:",
            help="Loads a simulated learner with part-completed progress so that every screen has data.",
        ):
            seed_demo(kb, engine, store)
            sign_in(kb, store, DEMO_CODE)
            st.rerun()
    with right:
        st.markdown(
            "<div class='jt-card accent'><b>Your data</b><br><span class='jt-small'>Only your nickname, your answers "
            "and the tutor's estimates of your progress are stored, in a local file on this computer. "
            "Nothing is sent elsewhere unless you switch on the optional AI model. "
            "You can delete everything at any time from <i>About and privacy</i>.</span></div>",
            unsafe_allow_html=True,
        )
        m = kb.metrics
        st.markdown(
            f"<div class='jt-card'><b>Knowledge base</b><br><span class='jt-small'>{m['n_concepts']} concepts · "
            f"{m['n_numeric_items']} problem templates · {m['n_conceptual_items']} conceptual questions · "
            f"{m['n_misconceptions']} misconceptions<br>Source: {m['source']}</span></div>",
            unsafe_allow_html=True,
        )


def sign_in(kb, store, code: str) -> None:
    s = S()
    s.code = code
    s.state = store.load(code, kb)
    s.page = s.goto = "My pathway"
    s.act, s.inst, s.work, s.chat = None, None, None, []
    s.llm = LLMSettings()
    s.learn_concept = None


# --------------------------------------------------------------------------- activities
def new_work() -> dict:
    return dict(
        tries=0,
        hints=0,
        scaffold=None,
        checks=[],
        entries=[],
        first=None,
        near_miss_free=True,
        solved=False,
        revealed=False,
        diagram=False,
        done=False,
        changes=None,
        misconception=None,
        chat_help=False,
        options=None,
    )


def start_activity(kb, engine, policy, store, preferred: str | None = None) -> None:
    """Ask the tutoring policy for the next activity and prepare it."""
    s = S()
    state = s.state
    act = policy.next_activity(state, preferred)
    s.act, s.inst, s.work = act, None, new_work()
    if act.kind == "complete":
        go("My pathway")
        return
    if act.kind == "review" or (act.kind == "lesson" and "struggling_on" in act.evidence):
        policy.after_review(state, act.evidence["struggling_on"])
    if act.kind == "remediation":  # the count restarts once remediation is given
        resolve_misconception(state, act.misconception)
        store.resolve_misconception(state.code, act.misconception)
    if act.kind in ("lesson", "concept_check", "practice"):
        state.current_concept = act.concept
    store.save(state)
    if act.kind == "lesson":
        s.learn_concept = act.concept
        go("Learn")
        return
    if act.item_id:
        item = kb.item(act.item_id)
        if item.kind == "numeric":
            s.inst = engine.instantiate(item, secrets.randbelow(2**31))
            if policy.scaffolded(state.concepts[item.concept].p) and act.kind == "practice":
                s.work["options"] = engine.strategy_options(s.inst)
    go("Practise")


def note_misconception(kb, store, check, item) -> None:
    """Record a diagnosis once per item."""
    s = S()
    if (
        check.misconception
        and check.misconception != "MC_PrecisionOrRounding"
        and s.work["misconception"] is None
    ):
        s.work["misconception"] = check.misconception
        record_misconception(s.state, check.misconception)
        store.log_misconception(s.code, check.misconception, item.id, item.concept)


def finish_item(kb, store) -> None:
    """Close the current item: update the student model and write the logs."""
    s = S()
    w, act = s.work, s.act
    if w["done"]:
        return
    item = kb.item(act.item_id)
    unaided = (
        bool(w["first"])
        and w["hints"] == 0
        and w["scaffold"] is not False
        and not w["revealed"]
        and not w["diagram"]
        and not w["chat_help"]
    )
    w["changes"] = record_outcome(s.state, kb, item, unaided)
    w["done"], w["unaided"] = True, unaided
    before, after = w["changes"][item.concept]
    store.log_attempt(
        s.code,
        item=item.id,
        concept=item.concept,
        kind=item.kind,
        level=item.level,
        activity=act.kind,
        seed=s.inst.seed if s.inst else None,
        unaided_correct=unaided,
        solved=w["solved"],
        tries=w["tries"],
        hints=w["hints"],
        solution_revealed=w["revealed"],
        diagram_shown=w["diagram"],
        misconception=w["misconception"],
        p_before=before,
        p_after=after,
    )
    store.save(s.state)


# --------------------------------------------------------------------------- page: pathway
def page_pathway(kb, engine, policy, store) -> None:
    s = S()
    state = s.state
    unlocked = policy.unlocked(state)
    prog = policy.progress(state)
    st.markdown("### Your learning pathway")
    rec = policy.next_activity(state)
    with st.container(border=True):
        c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
        with c1:
            title = ACTIVITY_LABEL[rec.kind] + (
                f": {kb.concepts[rec.concept].label}" if rec.concept else ""
            )
            st.markdown(f"**Recommended next step**  \n#### {title}")
            st.markdown(rec.reason)
        with c2:
            if rec.kind != "complete":
                if st.button(
                    "Start",
                    type="primary",
                    icon=":material/play_arrow:",
                    width="stretch",
                    key="start_rec",
                ):
                    start_activity(kb, engine, policy, store)
                    st.rerun()
            else:
                if st.button("Challenge me", icon=":material/bolt:", width="stretch"):
                    hardest = max(kb.concepts.values(), key=lambda c: c.seq).id
                    start_activity(
                        kb,
                        engine,
                        policy,
                        store,
                        preferred=secrets.choice(list(kb.concepts)) or hardest,
                    )
                    st.rerun()
        with st.expander("Why this recommendation? (the evidence the tutor used)"):
            st.json(rec.evidence, expanded=True)
            st.caption(
                "The pathway is recomputed after every answer from the mastery estimates and a live SPARQL "
                "query over the prerequisite graph in the ontology."
            )

    m1, m2, m3 = st.columns(3)
    m1.metric("Concepts mastered", f"{prog['mastered']} / {prog['total']}")
    m2.metric("Average mastery estimate", f"{prog['mean_mastery']:.0%}")
    m3.metric("Open to study now", f"{len(unlocked)}")

    st.markdown("#### Knowledge map")
    st.caption(
        "Arrows point from a prerequisite to the concept that builds on it. A concept opens when all of its "
        "prerequisites are mastered.  ✓ mastered  ·  ● open  ·  ○ locked"
    )
    st.graphviz_chart(knowledge_map(kb, policy, state, unlocked), width="stretch")

    st.markdown("#### All concepts")
    for tid, tlabel, tdesc in kb.topics:
        st.markdown(f"**{tlabel}** <span class='jt-small'>- {tdesc}</span>", unsafe_allow_html=True)
        for c in [c for c in kb.concepts.values() if c.topic == tid]:
            status = concept_status(policy, state, unlocked, c.id)
            p = state.concepts[c.id].p
            a, b, d, e = st.columns([3.2, 2.2, 1, 1], vertical_alignment="center")
            a.markdown(f"{chip(status.capitalize(), status)} {c.label}", unsafe_allow_html=True)
            b.progress(min(p, 1.0), text=f"{mastery_band(p, kb.policy.mastery)} · {pct(p)}")
            if d.button("Lesson", key=f"les_{c.id}", width="stretch"):
                s.learn_concept = c.id
                go("Learn")
                st.rerun()
            if e.button(
                "Practise",
                key=f"pra_{c.id}",
                width="stretch",
                disabled=status == "locked",
                help="Locked until its prerequisites are mastered." if status == "locked" else None,
            ):
                start_activity(kb, engine, policy, store, preferred=c.id)
                st.rerun()


def knowledge_map(kb, policy, state, unlocked) -> str:
    style = {
        "mastered": 'fillcolor="#16A34A", fontcolor="white", color="#166534"',
        "open": 'fillcolor="#FDF1D6", fontcolor="#7A4E00", color="#C99A2E", penwidth=2',
        "locked": 'fillcolor="#F1F5F9", fontcolor="#475569", color="#94A3B8", style="rounded,filled,dashed"',
    }
    mark = {"mastered": "✓", "open": "●", "locked": "○"}
    lines = [
        "digraph G {",
        'rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.55;',
        'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, margin="0.12,0.07"];',
        'edge [color="#64748B", arrowsize=0.7];',
    ]
    for cid, c in kb.concepts.items():
        status = concept_status(policy, state, unlocked, cid)
        label = c.label.replace(" a ", " a\\n", 1) if len(c.label) > 24 else c.label
        if len(c.label) > 24 and "\\n" not in label:
            words = c.label.split()
            label = " ".join(words[: len(words) // 2]) + "\\n" + " ".join(words[len(words) // 2 :])
        lines.append(
            f'"{cid}" [label="{mark[status]} {label}\\n{pct(state.concepts[cid].p)}", {style[status]}];'
        )
    for cid, c in kb.concepts.items():
        for p in c.direct_prereqs:
            lines.append(f'"{p}" -> "{cid}";')
    lines.append("}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- page: learn
def page_learn(kb, engine, policy, store) -> None:
    s = S()
    state = s.state
    ids = list(kb.concepts)
    current = s.get("learn_concept") or state.current_concept or ids[0]
    cid = st.selectbox(
        "Concept",
        ids,
        index=ids.index(current),
        format_func=lambda i: f"{kb.concepts[i].seq}. {kb.concepts[i].label}",
    )
    s.learn_concept = cid
    c = kb.concepts[cid]
    unlocked = policy.unlocked(state)
    status = concept_status(policy, state, unlocked, cid)
    st.markdown(f"### {c.label}")
    st.markdown(
        f"{chip(c.topic_label, 'kind')}{chip(status.capitalize(), status)}"
        f"<span class='jt-small'>Mastery estimate {pct(state.concepts[cid].p)}</span>",
        unsafe_allow_html=True,
    )
    if c.direct_prereqs:
        st.markdown(
            "<span class='jt-small'>Builds on: "
            + " · ".join(
                f"{kb.concepts[p].label} ({'✓' if policy.is_mastered(state, p) else 'not yet mastered'})"
                for p in c.direct_prereqs
            )
            + "</span>",
            unsafe_allow_html=True,
        )
    st.info(maths(c.definition), icon=":material/lightbulb:")

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("##### Explanation")
        st.write(maths(c.explanation))
        tab_a, tab_e, tab_p = st.tabs(["Analogy", "Worked example", "Common pitfalls"])
        with tab_a:
            st.write(maths(c.analogy))
        with tab_e:
            lines = c.example.split("\n")
            st.markdown(f"**{maths(lines[0])}**")
            for n, line in enumerate(lines[1:], start=1):
                st.markdown(f"{n}. {maths(line)}")
        with tab_p:
            for mid in c.misconceptions:
                m = kb.misconceptions[mid]
                with st.expander(m.label):
                    st.write(maths(m.description))
                    st.success(maths(m.remediation), icon=":material/check_circle:")
            if c.inherited_misconceptions:
                st.caption(
                    "Carried over from earlier concepts (inferred by the reasoner from the prerequisite links): "
                    + "; ".join(kb.misconceptions[m].label for m in c.inherited_misconceptions)
                    + "."
                )
    with right:
        st.markdown("##### Key relations")
        for fid in c.formulas:
            f = kb.formulas[fid]
            with st.container(border=True):
                st.latex(f.latex)
                st.caption(maths(f.note))
                lines = []  # a list, which wraps in a narrow column and can typeset E_k
                for qid in dict.fromkeys((f.defines, *f.involves)):
                    q, unit = kb.quantities[qid], kb.units[kb.quantities[qid].si_unit].symbol
                    in_unit = f" {unit}" if unit.startswith("(") else f", in {unit}"  # "(no unit)"
                    lines.append(f"- {q.label}: {maths(q.symbol)}{in_unit}")
                st.markdown("\n".join(lines))
        energy = [
            kb.quantities[kb.formulas[f].defines]
            for f in c.formulas
            if kb.quantities[kb.formulas[f].defines].is_energy
        ]
        if energy:
            st.caption(
                f"{energy[0].label} is classified by the reasoner as an energy quantity: it is measured in joules, "
                "like every other form of energy."
            )

    st.divider()
    cs = state.concepts[cid]
    col1, col2 = st.columns([1.6, 4])
    if status == "locked":
        col2.warning(
            "Practice for this concept opens when its prerequisites are mastered. The lesson can be read at any time."
        )
    label = "I have read this: start practice" if not cs.lesson_seen else "Practise this concept"
    if col1.button(
        label, type="primary", icon=":material/arrow_forward:", disabled=status == "locked"
    ):
        cs.lesson_seen = True
        store.save(state)
        start_activity(kb, engine, policy, store, preferred=cid)
        st.rerun()


# --------------------------------------------------------------------------- page: practise
def page_practise(kb, engine, policy, store) -> None:
    s = S()
    act: Activity | None = s.act
    if (
        act is None
        or act.kind in ("lesson", "complete")
        or (act.item_id is None and act.kind != "remediation")
    ):
        st.markdown("### Practise")
        st.write("No problem is open. Ask the tutor to choose the next activity for you.")
        if st.button("Choose my next activity", type="primary", icon=":material/play_arrow:"):
            start_activity(kb, engine, policy, store)
            st.rerun()
        return

    state, w = s.state, s.work
    if act.kind == "remediation" and act.item_id is None:  # nothing to practise: explanation only
        m = kb.misconceptions[act.misconception]
        st.markdown(f"### Targeted remediation: {m.label}")
        st.error(maths(m.description))
        st.success(maths(m.remediation))
        if st.button("Continue", type="primary"):
            start_activity(kb, engine, policy, store)
            st.rerun()
        return

    item = kb.item(act.item_id)
    concept = kb.concepts[item.concept]
    p_now = state.concepts[item.concept].p
    head, meter = st.columns([3, 1.4], vertical_alignment="bottom")
    with head:
        st.markdown(f"### {concept.label}")
        level = f"Level {item.level}" if item.kind == "numeric" else "Conceptual"
        st.markdown(
            chip(ACTIVITY_LABEL[act.kind], "kind") + chip(level, "open"), unsafe_allow_html=True
        )
    with meter:
        st.progress(
            min(p_now, 1.0),
            text=f"Mastery: {mastery_band(p_now, kb.policy.mastery)} · {pct(p_now)}",
        )
    with st.expander("Why this activity?"):
        st.write(maths(act.reason))
        if getattr(item, "presupposes", ()):
            st.caption(
                "This problem presupposes (inferred from the prerequisite graph): "
                + ", ".join(kb.concepts[c].label for c in item.presupposes)
                + "."
            )

    if act.kind == "remediation":
        m = kb.misconceptions[act.misconception]
        st.warning(f"**{m.label}.** {maths(m.remediation)}", icon=":material/healing:")

    if item.kind == "conceptual":
        conceptual_question(kb, engine, store, item)
    else:
        numeric_problem(kb, engine, policy, store, item)

    if w["done"]:
        before, after = w["changes"][item.concept]
        delta = after - before
        st.divider()
        c1, c2, c3 = st.columns([2.2, 1.3, 1.3], vertical_alignment="center")
        verdict = (
            "solved unaided at the first attempt"
            if w["unaided"]
            else "completed with help or after more than one attempt"
        )
        c1.markdown(
            f"**Recorded:** {verdict}.  \nMastery estimate for *{concept.label}*: {pct(before)} → **{pct(after)}** "
            f"({'+' if delta >= 0 else ''}{delta * 100:.0f} points)"
        )
        if c2.button("Next activity", type="primary", icon=":material/skip_next:", width="stretch"):
            start_activity(kb, engine, policy, store)
            st.rerun()
        if c3.button("Back to pathway", icon=":material/route:", width="stretch"):
            s.act = None
            go("My pathway")
            st.rerun()


def show_check(kb, check) -> None:
    if check.status == "correct":
        st.success(maths(check.message or "Correct."), icon=":material/check_circle:")
    elif check.status == "near_miss":
        st.warning(maths(check.message), icon=":material/target:")
    elif check.status == "misconception":
        label = kb.misconceptions[check.misconception].label
        st.error(
            f"**Diagnosis: {label}.**  \n{maths(check.message.split('. ', 1)[-1] if check.message.startswith(label) else check.message)}",
            icon=":material/psychology_alt:",
        )
    elif check.status == "unit_error":
        st.warning(
            maths(check.message + " " + kb.misconceptions["MC_WrongUnitDimension"].remediation),
            icon=":material/straighten:",
        )
    elif check.status == "invalid":
        st.info(maths(check.message), icon=":material/info:")
    else:
        st.error(maths(check.message), icon=":material/cancel:")


def conceptual_question(kb, engine, store, item) -> None:
    s = S()
    w = s.work
    st.markdown(
        f"<div class='jt-card'><div class='jt-stem'>{item.stem}</div></div>", unsafe_allow_html=True
    )
    with st.form("mcq"):
        choice = st.radio(
            "Choose one answer",
            [o.id for o in item.options],
            index=None,
            format_func=lambda oid: maths(next(o.text for o in item.options if o.id == oid)),
            disabled=w["solved"],
        )
        submitted = st.form_submit_button("Submit answer", type="primary", disabled=w["solved"])
    if submitted and not w["solved"]:
        check = engine.check_option(item, choice) if choice else None
        if check is None:
            st.info("Choose one of the options first.")
        else:
            w["tries"] += 1
            w["checks"].append(check)
            if w["first"] is None:
                w["first"] = check.correct
            note_misconception(kb, store, check, item)
            if check.correct:
                w["solved"] = True
                finish_item(kb, store)
                st.rerun()
    for check in w["checks"][-1:]:
        show_check(kb, check)
    if not w["solved"] and w["tries"] >= 1:
        st.caption("Read the feedback, then choose again.")


def numeric_problem(kb, engine, policy, store, item) -> None:
    s = S()
    w, inst = s.work, s.inst
    st.markdown(
        f"<div class='jt-card'><div class='jt-stem'>{inst.stem}</div></div>", unsafe_allow_html=True
    )

    # --- scaffold: choose the principle (shown to novices, faded with mastery) ---------------
    if w["options"] and w["scaffold"] is None:
        st.markdown("**Step 1. Which principle applies?**")
        with st.form("scaffold"):
            pick = st.radio(
                "Select the relation that will solve this problem",
                [f for f, _ in w["options"]],
                index=None,
                format_func=lambda fid: maths(kb.formulas[fid].text),
            )
            ok = st.form_submit_button("Confirm principle")
        if ok and pick:
            w["scaffold"] = dict(w["options"])[pick]
            st.rerun()
        st.caption(
            "This planning step is shown while a concept is new and disappears as mastery grows."
        )
        return
    if w["scaffold"] is not None:
        f = kb.formulas[item.principal_formula]
        if w["scaffold"]:
            st.success(f"Principle confirmed: {maths(f.text)}", icon=":material/check_circle:")
        else:
            st.warning(
                f"The relation needed here is **{maths(f.text)}**. {maths(f.note)}", icon=":material/school:"
            )
        st.markdown("**Step 2. Calculate the answer**")

    # --- answer entry -----------------------------------------------------------------------
    units = kb.answer_units(item)
    closed = w["solved"] or w["revealed"]
    if not closed:
        with st.form("answer", clear_on_submit=False):
            c1, c2, c3 = st.columns([2.2, 1.3, 1.3], vertical_alignment="bottom")
            value = c1.text_input(
                "Your answer (3 significant figures)",
                key=f"ans_{inst.seed}",
                placeholder="e.g. 1250 or 1.25e3",
            )
            unit = c2.selectbox(
                "Unit",
                [u.id for u in units],
                format_func=lambda uid: kb.units[uid].symbol,
                index=None,
                placeholder="choose",
                key=f"unit_{inst.seed}",
            )
            submitted = c3.form_submit_button("Check answer", type="primary", width="stretch")
        if submitted:
            check = engine.check(inst, value, unit) if unit else None
            if check is None:
                st.info("Choose a unit for the answer.")
            elif check.status == "invalid":
                show_check(kb, check)
            else:
                free_retry = (
                    check.status == "near_miss" and w["near_miss_free"] and w["first"] is None
                )
                w["near_miss_free"] = False
                w["tries"] += 1
                w["checks"].append(check)
                w["entries"].append(f"{value.strip()} {kb.units[unit].symbol}")
                if w["first"] is None and not free_retry:
                    w["first"] = check.correct
                note_misconception(kb, store, check, item)
                if check.correct:
                    w["solved"] = True
                    finish_item(kb, store)
                st.rerun()

    if w["entries"]:  # the learner's own attempts, kept visible
        marks = {
            "correct": "✓",
            "near_miss": "≈",
            "misconception": "✗",
            "unit_error": "✗",
            "incorrect": "✗",
        }
        st.markdown(
            "**Your attempts:** "
            + " · ".join(
                f"{marks.get(c.status, '')} {e}" for e, c in zip(w["entries"], w["checks"])
            )
        )
    if w["checks"]:
        show_check(kb, w["checks"][-1])
    if (
        w["checks"]
        and not closed
        and len(w["checks"]) == 1
        and w["checks"][0].status == "near_miss"
        and w["first"] is None
    ):
        st.caption(
            "This first near miss does not count against you: refine the value and check again."
        )

    # --- help: hint ladder, diagram and worked solution --------------------------------------
    drawing = engine.diagram(inst)
    if not closed:
        row = st.container(horizontal=True)  # on a narrow screen the buttons wrap instead of cutting their labels
        if row.button(
            f"Show hint ({min(w['hints'] + 1, 3)} of 3)",
            icon=":material/lightbulb:",
            disabled=w["hints"] >= 3,
        ):
            w["hints"] += 1
            st.rerun()
        if drawing and row.button(
            "Show free-body diagram" if drawing.kind == "FreeBodyDiagram" else "Show sketch",
            icon=":material/draw:",
            disabled=w["diagram"],
            help="Drawn from the ontology for these numbers. Like a hint, it counts as help.",
        ):
            w["diagram"] = True
            st.rerun()
        if row.button(
            "Show worked solution",
            icon=":material/menu_book:",
            disabled=w["tries"] == 0,
            help="Available after you have made an attempt of your own.",
        ):
            w["revealed"] = True
            finish_item(kb, store)
            st.rerun()
    if drawing and w["diagram"] and not closed:
        show_drawing(drawing)
    for level in range(1, w["hints"] + 1):
        st.info(f"**Hint {level}.** {maths(engine.hint(inst, level))}", icon=":material/lightbulb:")
    if (w["hints"] or w["diagram"]) and not closed:
        st.caption(
            "Using a hint or a diagram is good practice, but the tutor then treats this problem as not yet mastered."
        )

    if closed:
        with st.expander("Worked solution", expanded=w["revealed"]):
            if drawing:
                show_drawing(drawing)
            for n, step in enumerate(engine.worked_solution(inst), start=1):
                st.markdown(f"{n}. {maths(step)}")


def show_drawing(drawing) -> None:
    """A free-body diagram or sketch, drawn from the ontology as SVG with a text alternative."""
    with st.container(border=True):
        st.markdown(f"**{drawing.title}**")
        st.markdown(f"<div class='jt-diagram'>{drawing.svg}</div>", unsafe_allow_html=True)
        if drawing.kind == "SituationSketch":
            note = "The sketch is not to scale."
        elif drawing.scaled:
            note = "Arrow lengths are roughly proportional to the forces; very small forces are drawn longer so that they can be seen."
        else:
            note = "The arrows show the directions of the forces; their lengths are not to scale."
        st.caption(note)


# --------------------------------------------------------------------------- page: progress dashboard
def page_progress(kb, policy, store) -> None:
    s = S()
    state = s.state
    attempts = pd.DataFrame(store.attempts(s.code))
    events = pd.DataFrame(store.misconception_events(s.code))
    st.markdown("### Progress dashboard")
    if s.code == DEMO_CODE:
        st.caption(
            "Demonstration learner: this history was generated by a simulated learner, not by a person."
        )
    prog = policy.progress(state)
    n = len(attempts)
    k = st.columns(6)
    k[0].metric("Concepts mastered", f"{prog['mastered']} / {prog['total']}")
    k[1].metric("Items completed", n)
    k[2].metric("Solved unaided", f"{attempts['unaided_correct'].mean():.0%}" if n else "-")
    k[3].metric("Hints per item", f"{attempts['hints'].mean():.2f}" if n else "-")
    k[4].metric(
        "Solutions revealed",
        int(attempts["solution_revealed"].sum()) if n else 0,
        help="How often the full worked solution was opened before solving: an indicator of over-reliance on help.",
    )
    k[5].metric("Open misconceptions", len(state.unresolved))

    data = pd.DataFrame(
        [
            {
                "Concept": c.label,
                "Mastery": state.concepts[cid].p,
                "Topic": c.topic_label,
                "order": c.seq,
                "Status": mastery_band(state.concepts[cid].p, kb.policy.mastery),
            }
            for cid, c in kb.concepts.items()
        ]
    )
    bars = (
        alt.Chart(data)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X(
                "Mastery:Q",
                scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format="%", title="Estimated probability of mastery"),
            ),
            y=alt.Y(
                "Concept:N",
                sort=alt.SortField("order"),
                title=None,
                axis=alt.Axis(labelLimit=300, labelOverlap=False),
            ),
            color=alt.Color(
                "Status:N",
                scale=alt.Scale(
                    domain=["Beginning", "Developing", "Proficient", "Mastered"],
                    range=["#CBD5E1", "#93C5FD", "#3B82F6", "#16A34A"],
                ),
                legend=alt.Legend(orient="bottom"),
            ),
            tooltip=["Concept", alt.Tooltip("Mastery:Q", format=".0%"), "Status", "Topic"],
        )
    )
    rule = (
        alt.Chart(pd.DataFrame({"x": [kb.policy.mastery]}))
        .mark_rule(color="#B91C1C", strokeDash=[5, 4])
        .encode(x="x:Q")
    )
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("##### Mastery by concept")
        st.altair_chart((bars + rule).properties(height=alt.Step(26)), width="stretch")
        st.caption(
            f"Dashed line: mastery threshold ({kb.policy.mastery:.0%}). Estimates come from Bayesian Knowledge Tracing."
        )
    with right:
        st.markdown("##### Misconceptions diagnosed")
        if len(events):
            table = (
                events.groupby("misconception")
                .agg(Diagnosed=("id", "count"), Open=("resolved", lambda r: int((r == 0).sum())))
                .reset_index()
            )
            table["Misconception"] = table["misconception"].map(
                lambda m: kb.misconceptions[m].label
            )
            table["Status"] = table["Open"].map(lambda o: "Open" if o else "Addressed")
            shown = table[["Misconception", "Diagnosed", "Status"]].sort_values(
                "Diagnosed", ascending=False
            )
            st.table(shown.rename(columns={"Diagnosed": "Times"}).set_index("Misconception"))
            st.caption(
                "A misconception is 'open' until a targeted remediation activity has been completed."
            )
        else:
            st.write("No misconceptions have been diagnosed so far.")

    route_panel(kb, state)

    if n:
        attempts["n"] = range(1, n + 1)
        attempts["Concept"] = attempts["concept"].map(lambda c: kb.concepts[c].label)
        st.markdown("##### How the mastery estimates have changed")
        line = (
            alt.Chart(attempts)
            .mark_line(point=True)
            .encode(
                x=alt.X("n:Q", title="Assessed item (in order)"),
                y=alt.Y(
                    "p_after:Q",
                    scale=alt.Scale(domain=[0, 1]),
                    axis=alt.Axis(format="%", title="Mastery after the item"),
                ),
                color=alt.Color(
                    "Concept:N",
                    sort=alt.SortField("n"),
                    legend=alt.Legend(orient="right", labelLimit=230, title=None),
                ),
                tooltip=["Concept", "item", alt.Tooltip("p_after:Q", format=".0%"), "activity"],
            )
        )
        threshold = (
            alt.Chart(pd.DataFrame({"y": [kb.policy.mastery]}))
            .mark_rule(color="#B91C1C", strokeDash=[5, 4])
            .encode(y="y:Q")
        )
        st.altair_chart((line + threshold).properties(height=300), width="stretch")

        c1, c2 = st.columns([2, 3], gap="large")
        with c1:
            st.markdown("##### Unaided success by difficulty")
            by_level = (
                attempts.groupby("level")["unaided_correct"].agg(["mean", "count"]).reset_index()
            )
            by_level["Level"] = by_level["level"].map(lambda v: f"Level {v}")
            st.altair_chart(
                alt.Chart(by_level)
                .mark_bar(color="#1E3A8A", cornerRadiusEnd=3)
                .encode(
                    x=alt.X("Level:N", title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y(
                        "mean:Q",
                        axis=alt.Axis(format="%", title="Solved unaided"),
                        scale=alt.Scale(domain=[0, 1]),
                    ),
                    tooltip=[alt.Tooltip("mean:Q", format=".0%"), "count"],
                )
                .properties(height=230),
                width="stretch",
            )
        with c2:
            st.markdown("##### Recent activity")
            recent = attempts.tail(6).iloc[::-1]
            st.table(
                pd.DataFrame(
                    {
                        "Item": recent["item"].values,
                        "Activity": recent["activity"].map(ACTIVITY_LABEL).values,
                        "Unaided": recent["unaided_correct"].map({1: "yes", 0: "no"}).values,
                        "Hints": recent["hints"].values,
                    }
                ).set_index("Item")
            )
        st.download_button(
            "Download my activity log (CSV)",
            attempts.drop(columns=["code"]).to_csv(index=False),
            file_name="jouletutor_activity.csv",
            mime="text/csv",
            icon=":material/download:",
        )
    else:
        st.info("Charts appear here once the first item has been completed.")


def route_panel(kb, state) -> None:
    """A route to a concept the learner chooses, planned by A* search over the prerequisite graph."""
    from jouletutor.search import plan_route  # imported here so the line numbers shown in the report stay fixed

    st.markdown("##### Plan a route to a goal")
    order = [c.id for c in sorted(kb.concepts.values(), key=lambda c: c.seq)]
    open_goals = [cid for cid in order if state.concepts[cid].p < kb.policy.mastery]
    goal = st.selectbox(
        "Concept you want to reach",
        order,
        index=order.index(open_goals[-1]) if open_goals else len(order) - 1,
        format_func=lambda cid: kb.concepts[cid].label,
        key="route_goal",
    )
    route = plan_route(kb, {cid: cs.p for cid, cs in state.concepts.items()}, goal)
    if not route.steps:
        st.success(f"{kb.concepts[goal].label} is already mastered.")
        return
    st.table(
        pd.DataFrame(
            {
                "Step": [str(i) for i in range(1, len(route.steps) + 1)],  # text, so the step is shown
                "Concept": [kb.concepts[s.concept].label for s in route.steps],
                "Mastery now": [pct(s.p_now) for s in route.steps],
                "Correct answers needed": [f"at least {s.items}" for s in route.steps],
            }
        ).set_index("Step")
    )
    st.caption(
        f"At least {route.total_items} correct answers in all. The route was planned by A* search over the "
        f"prerequisite graph in the ontology ({route.expanded} states expanded, against {route.expanded_ucs} "
        "for uniform-cost search). The count assumes every answer is correct and unaided, so real practice "
        "takes longer."
    )


# --------------------------------------------------------------------------- page: ask the tutor
def page_chat(kb, engine, store) -> None:
    s = S()
    st.markdown("### Ask the tutor")
    settings: LLMSettings = s.llm
    mode = (
        f"AI model: {settings.model} ({settings.provider})"
        if settings.live
        else "Offline tutor: answers are assembled directly from the ontology"
    )
    st.caption(
        f"{mode}. Every reply lists the ontology facts it was grounded on. Replies generated by an AI model can "
        "contain mistakes; check them against the lesson pages."
    )
    w, act = s.work, s.act
    active = s.inst if (s.inst is not None and w and not (w["solved"] or w["revealed"])) else None
    if active is not None:
        st.info(f"Current problem: {active.stem}", icon=":material/push_pin:")
        st.caption(
            "While a problem is open the tutor gives hints, not answers, and the problem is then recorded as assisted."
        )

    with st.expander("AI model settings (optional)"):
        st.write(
            "Without a model the offline tutor is used. A key typed here is kept only for this browser session."
        )
        c1, c2 = st.columns(2)
        provider = c1.selectbox(
            "Provider",
            ["offline", "openai", "anthropic"],
            index=(
                ["offline", "openai", "anthropic"].index(settings.provider)
                if settings.provider in ("offline", "openai", "anthropic")
                else 0
            ),
            format_func={
                "offline": "Offline (no model)",
                "openai": "OpenAI-compatible (OpenAI, GLM, Ollama ...)",
                "anthropic": "Anthropic",
            }.get,
        )
        model = c2.text_input("Model name", settings.model, placeholder="as listed by the provider")
        base = c1.text_input(
            "Base URL (blank for the provider's default)",
            settings.base_url,
            placeholder="e.g. http://localhost:11434/v1",
        )
        key = c2.text_input("API key", settings.api_key, type="password")
        if st.button("Apply settings"):
            s.llm = LLMSettings(provider, model.strip(), base.strip(), key.strip())
            st.rerun()

    for turn in s.chat:
        with st.chat_message("user" if turn["role"] == "user" else "assistant"):
            st.write(turn["content"] if turn["role"] == "user" else maths(turn["content"]))
            if turn.get("facts"):
                with st.expander(f"Grounded on {len(turn['facts'])} ontology facts"):
                    for f in turn["facts"]:
                        st.markdown(f"- `{f.source}` ({f.kind}): {maths(f.text)}")
            if turn.get("note"):
                st.caption(turn["note"])

    question = st.chat_input("Ask about work, energy or power ...", max_chars=config.MAX_CHAT_CHARS)
    if question:
        if store.chat_count_since(s.code, time.time() - 60) >= config.MAX_CHAT_TURNS_PER_MINUTE:
            st.warning(
                "That is a lot of questions in one minute. Please wait a moment before asking again."
            )
            return
        tutor = TutorChat(kb, engine, settings)
        history = [{"role": t["role"], "content": t["content"]} for t in s.chat]
        last = w["checks"][-1].message if (active is not None and w["checks"]) else ""
        reply = tutor.reply(
            question,
            history,
            s.state,
            active,
            hint_level=w["hints"] if active is not None else 0,
            last_feedback=last,
        )
        if active is not None and reply.mode != "blocked":
            w["chat_help"] = True
        notes = []
        if reply.redacted:
            notes.append("A number equal to the final answer was withheld.")
        if reply.note and reply.mode != "llm":
            notes.append(reply.note.capitalize() + ".")
        s.chat.append({"role": "user", "content": question})
        s.chat.append(
            {
                "role": "assistant",
                "content": reply.text,
                "facts": reply.facts,
                "note": " ".join(notes),
            }
        )
        store.log_chat(s.code, "learner", reply.mode, question, flagged=reply.mode == "blocked")
        store.log_chat(s.code, "tutor", reply.mode, reply.text)
        st.rerun()


# --------------------------------------------------------------------------- page: ontology explorer
def page_explorer(kb) -> None:
    s = S()
    st.markdown("### Ontology explorer")
    st.caption(
        "A window onto the knowledge base that drives the tutor. Nothing here is hard-coded: the tables are the "
        "results of SPARQL queries run against the ontology when the page is drawn."
    )
    tabs = st.tabs(
        [
            "Overview",
            "Competency questions",
            "Browse",
            "Inferred knowledge",
            "My learner model",
            "SPARQL",
        ]
    )
    with tabs[0]:
        stats, m = kb.statistics(), kb.metrics
        c = st.columns(5)
        c[0].metric("Classes", stats["classes"])
        c[1].metric("Object properties", stats["object_properties"])
        c[2].metric("Data properties", stats["data_properties"])
        c[3].metric("Individuals", stats["individuals"])
        c[4].metric("SWRL rules", stats["swrl_rules"])
        st.markdown(
            f"- **File:** `{kb.path.name}` (SHA-256 `{m['ontology_sha256'][:16]}...`)\n"
            f"- **Inferences obtained from:** {m['source']}\n"
            f"- **Load time:** {m['load_s'] * 1000:.0f} ms; **reasoning:** {m['reasoning_s']:.2f} s; "
            f"**reading the knowledge base (SPARQL):** {m['snapshot_s'] * 1000:.0f} ms\n"
            f"- **Triples in the working graph:** {stats['triples']:,}"
        )
        if not m.get("inferred"):
            st.warning(
                "The reasoner has not run, so inferred relations are missing. Install Java, or run "
                "`python ontology/reason.py`, and restart."
            )
        if st.button(
            "Re-run the HermiT reasoner now",
            icon=":material/refresh:",
            disabled=shutil.which("java") is None,
            help="Requires Java. Takes a few seconds.",
        ):
            with st.spinner("Reasoning ..."):
                ok = kb.reason()
            (
                st.success(
                    f"Reasoning finished in {kb.metrics['reasoning_s']:.2f} s; the ontology is consistent."
                )
                if ok
                else st.error(
                    f"Reasoning failed: {kb.metrics.get('reasoner_error', 'Java not available')}"
                )
            )
    with tabs[1]:
        pick = st.selectbox(
            "Competency question",
            COMPETENCY_QUESTIONS,
            format_func=lambda q: f"{q['id']}. {q['question']}",
        )
        st.caption("Ontology features used: " + pick["uses"])
        st.code(pick["sparql"], language="sparql")
        cols, rows = kb.run_select(pick["sparql"])
        st.dataframe(pd.DataFrame(rows, columns=cols), hide_index=True, width="stretch")
    with tabs[2]:
        kind = st.selectbox(
            "Show",
            [
                "Concepts",
                "Formulas",
                "Quantities and units",
                "Problem templates",
                "Conceptual questions",
                "Misconceptions",
            ],
        )
        if kind == "Concepts":
            df = pd.DataFrame(
                [
                    {
                        "Concept": c.label,
                        "Topic": c.topic_label,
                        "Direct prerequisites": ", ".join(
                            kb.concepts[p].label for p in c.direct_prereqs
                        )
                        or "-",
                        "P(L0)": c.prior,
                        "P(T)": c.learn,
                        "P(S)": c.slip,
                    }
                    for c in kb.concepts.values()
                ]
            )
        elif kind == "Formulas":
            df = pd.DataFrame(
                [
                    {
                        "Formula": f.text,
                        "Defines": kb.quantities[f.defines].label,
                        "Involves": ", ".join(kb.quantities[q].label for q in f.involves),
                        "Computable form": f.expr,
                    }
                    for f in kb.formulas.values()
                ]
            )
        elif kind == "Quantities and units":
            df = pd.DataFrame(
                [
                    {
                        "Quantity": q.label,
                        "Symbol": q.symbol,
                        "SI unit": kb.units[q.si_unit].symbol,
                        "Also accepted": ", ".join(kb.units[u].symbol for u in q.alt_units) or "-",
                        "Energy quantity (inferred)": "yes" if q.is_energy else "",
                    }
                    for q in kb.quantities.values()
                ]
            )
        elif kind == "Problem templates":
            df = pd.DataFrame(
                [
                    {
                        "Id": i.id,
                        "Concept": kb.concepts[i.concept].label,
                        "Level": i.level,
                        "Answer expression": i.answer_expr,
                        "Mal-rules": len(i.malrules),
                        "Can diagnose (inferred)": ", ".join(m[3:] for m in i.can_diagnose),
                    }
                    for i in sorted(kb.numeric_items.values(), key=lambda i: i.id)
                ]
            )
        elif kind == "Conceptual questions":
            df = pd.DataFrame(
                [
                    {
                        "Id": i.id,
                        "Concept": kb.concepts[i.concept].label,
                        "Question": i.stem,
                        "Can diagnose (inferred)": ", ".join(m[3:] for m in i.can_diagnose),
                    }
                    for i in kb.conceptual_items.values()
                ]
            )
        else:
            df = pd.DataFrame(
                [
                    {
                        "Misconception": m.label,
                        "Kind": m.kind,
                        "Concerns": ", ".join(kb.concepts[c].label for c in m.concerns),
                    }
                    for m in kb.misconceptions.values()
                ]
            )
        st.dataframe(df, hide_index=True, width="stretch", height=420)
    with tabs[3]:
        st.markdown(
            "Facts below were **not typed in**: the HermiT reasoner derived them from the axioms."
        )
        cid = st.selectbox(
            "Concept",
            list(kb.concepts),
            format_func=lambda i: kb.concepts[i].label,
            key="inf_c",
            index=len(kb.concepts) - 1,
        )
        c = kb.concepts[cid]
        indirect = [p for p in c.all_prereqs if p not in c.direct_prereqs]
        st.markdown(
            f"- **Asserted direct prerequisites:** {', '.join(kb.concepts[p].label for p in c.direct_prereqs) or 'none'}\n"
            f"- **Inferred indirect prerequisites** (transitivity of *hasPrerequisite*): {', '.join(kb.concepts[p].label for p in indirect) or 'none'}\n"
            f"- **Misconceptions inherited from prerequisites** (SWRL rule R2): {', '.join(kb.misconceptions[m].label for m in c.inherited_misconceptions) or 'none'}"
        )
        st.markdown(
            "**Membership of defined classes** (classified from necessary-and-sufficient conditions):"
        )
        defined = {
            "EnergyQuantity": "PhysicalQuantity and (hasSIUnit some EnergyUnit)",
            "ChallengeProblem": "AssessmentItem and (hasDifficultyLevel value 3)",
            "UnitConversionProblem": "NumericProblem and (hasParameter some (hasParameterUnit some ScaledUnit))",
            "MultiConceptItem": "AssessmentItem and (assessesConcept min 2 KnowledgeComponent)",
            "MasteredState": f"MasteryState and (hasMasteryProbability some decimal[>= {kb.policy.mastery}])",
            "FrictionProblem": "NumericProblem and (hasDiagram some (showsForce some FrictionArrow))",
            "InclinedPlaneProblem": "NumericProblem and (hasDiagram some (hasSurfaceAngleExpression some xsd:string))",
        }
        rows = []
        for cls, definition in defined.items():
            members = sorted(
                r[0]
                for r in kb.run_select(f"SELECT ?x WHERE {{ ?x rdf:type :{cls} }}", limit=500)[1]
            )
            rows.append(
                {
                    "Defined class": cls,
                    "Definition (Manchester syntax)": definition,
                    "Members": len(members),
                    "Examples": ", ".join(members[:5]),
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with tabs[4]:
        kb.sync_learner(s.code, s.state.mastery, full=True)
        st.markdown(
            "Your progress is written into the ontology's student-model classes (*Learner*, *MasteryState*) so that the "
            "pathway can be computed by a SPARQL query. These are the triples currently held for you:"
        )
        st.dataframe(
            pd.DataFrame(kb.learner_triples(s.code), columns=["Subject", "Property", "Value"]),
            hide_index=True,
            width="stretch",
            height=320,
        )
        st.markdown(
            "**Concepts open to you now** (competency question CQ8, answered live):  "
            + ", ".join(kb.concepts[c].label for c in kb.unlocked_concepts(s.code))
        )
    with tabs[5]:
        st.caption(
            "Read-only SELECT queries. The prefix `:` is the ontology namespace; `rdf:`, `rdfs:` and `owl:` are predefined."
        )
        query = st.text_area(
            "SPARQL query",
            "SELECT ?concept ?prerequisite WHERE {\n  ?concept :hasDirectPrerequisite ?prerequisite\n}",
            height=140,
        )
        if st.button("Run query", icon=":material/play_arrow:"):
            try:
                cols, rows = kb.run_select(query)
                st.dataframe(
                    pd.DataFrame(rows, columns=cols or None), hide_index=True, width="stretch"
                )
                st.caption(f"{len(rows)} rows")
            except Exception as exc:  # shown to the user: a malformed query must not crash the app
                st.error(f"The query could not be run: {exc}")


# --------------------------------------------------------------------------- page: about and privacy
def page_about(kb, store) -> None:
    s = S()
    st.markdown("### About and privacy")
    st.markdown(
        f"**{config.APP_NAME} {config.APP_VERSION}** is a prototype intelligent tutoring system for work, energy and power "
        "in introductory mechanics. Its domain, tutoring and student models are held in an OWL 2 ontology "
        "(`ontology/jouletutor.owl`) that can be opened and edited in Protégé."
    )
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown(
            "##### What is stored about you\n"
            "- the nickname you chose (no name, e-mail address or other identifier is requested);\n"
            "- each answer you check, the hints you open and the tutor's mastery estimates;\n"
            "- questions put to the tutor chat, so that misuse can be reviewed.\n\n"
            "Everything is kept in one local file (`data/jouletutor.sqlite3`). If an external AI model is switched on, "
            "the text of your chat questions and the retrieved physics facts are sent to that provider; "
            "your nickname and progress are not."
        )
    with c2:
        st.markdown(
            "##### How the tutor makes decisions\n"
            "- Mastery estimates use Bayesian Knowledge Tracing with parameters set by the designer, not fitted to "
            "data. They are estimates, not grades.\n"
            "- Misconception diagnoses are matches against known error patterns. A diagnosis can be wrong.\n"
            "- The pathway only recommends: any open concept can be chosen from *My pathway*."
        )
    st.divider()
    st.markdown("##### Delete my data")
    confirm = st.checkbox("I understand that this permanently removes my progress.")
    if st.button(
        "Delete everything stored for this nickname",
        type="primary",
        disabled=not confirm,
        icon=":material/delete:",
    ):
        store.delete_learner(s.code)
        kb.forget_learner(s.code)
        clear_session()
        st.rerun()


# --------------------------------------------------------------------------- sidebar: stored-energy gauge
METER_CSS = """
<style>
.jt-meter {margin: .15rem 0 .9rem;}
.jt-meter-head {display: flex; align-items: center; justify-content: space-between;
  font-size: .8rem; font-weight: 600; color: #E8EDF7; margin-bottom: .35rem;}
.jt-meter-head .jt-bolt {display: inline-flex; align-items: center; gap: .35rem;}
.jt-meter-head .jt-full {color: #F2C94C;}
.jt-battery {display: flex; align-items: center;}
.jt-cells {flex: 1; display: flex; gap: 2px; height: 22px; padding: 3px; box-sizing: border-box;
  border: 2px solid #E3B341; border-radius: 6px; background: #0B1730;}
.jt-cell {flex: 1; border-radius: 2px; background: #24375F;}
.jt-cell.on {background: linear-gradient(180deg, #F2C94C 0%, #D4A72C 100%);}
.jt-terminal {width: 4px; height: 10px; margin-left: 1px; background: #E3B341; border-radius: 0 2px 2px 0;}
.jt-meter-text {font-size: .8rem; color: #B8C3D9; margin-top: .35rem;}
</style>
"""
# The colours above are drawn for the navy sidebar set in .streamlit/config.toml (navy and gold theme).
BOLT = (
    "<svg width='11' height='14' viewBox='0 0 11 14' aria-hidden='true' focusable='false'>"
    "<path d='M7 0 0 8h4.4L3.3 14 11 5.6H6.6L8.2 0Z' fill='#F2C94C'/></svg>"
)


def energy_meter(mastered: int, total: int) -> str:
    """Overall progress drawn as the charge of a battery: one cell per concept, charged once the concept is
    mastered.  The battery itself is the progress bar for assistive technology; the visible text repeats it."""
    cells = "".join(f"<span class='jt-cell{' on' if i < mastered else ''}'></span>" for i in range(total))
    full = "<span class='jt-full'>Fully charged</span>" if mastered >= total else ""
    text = f"{mastered} of {total} concepts mastered"
    return (
        METER_CSS
        + "<div class='jt-meter'>"
        + f"<div class='jt-meter-head' aria-hidden='true'><span class='jt-bolt'>{BOLT}Stored energy</span>{full}</div>"
        + "<div class='jt-battery' role='progressbar' aria-label='Stored energy' aria-valuemin='0' "
        + f"aria-valuemax='{total}' aria-valuenow='{mastered}' aria-valuetext='{text}' "
        + "title='Each cell is one concept; it charges when you master the concept.'>"
        + f"<div class='jt-cells'>{cells}</div><span class='jt-terminal'></span></div>"
        + f"<div class='jt-meter-text' aria-hidden='true'>{text}</div></div>"
    )


# --------------------------------------------------------------------------- appearance: light and night
# Streamlit cannot change its own theme from the script, so the night appearance is a stylesheet laid over the
# light theme of .streamlit/config.toml.  Charts, data tables, code and diagrams are drawn by components whose
# colours a stylesheet cannot reach; they keep their light colours and sit on light panels instead.
APPEARANCES = ["Light", "Night"]
APPEARANCE_ICONS = {"Light": ":material/light_mode:", "Night": ":material/dark_mode:"}
NIGHT_CSS = """
<style>
/* page, header and the bar that holds the chat box */
[data-testid="stApp"], [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"],
[data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {
  background-color: #121418; color: #F2EFE6;}
/* text */
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3, [data-testid="stMain"] h4,
[data-testid="stMain"] h5, [data-testid="stMain"] h6, [data-testid="stMain"] [data-testid="stMarkdownContainer"],
[data-testid="stMain"] [data-testid="stWidgetLabel"], [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
[data-testid="stMain"] label, [data-testid="stMain"] [data-testid="stMetricValue"] {color: #F2EFE6;}
[data-testid="stMain"] [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stCaptionContainer"] p,
[data-testid="stMain"] [data-testid="stMetricLabel"], [data-testid="stMain"] [data-testid="stMetricLabel"] p {color: #B8B2A4;}
[data-testid="stMain"] [data-testid="stCaptionContainer"] {opacity: 1;}
[data-testid="stMain"] a {color: #F2C94C;}
[data-testid="stMain"] hr {border-color: #2E333D; background-color: #2E333D;}
[data-testid="stMain"] :not(pre) > code {background-color: #1C1F26; color: #F2C94C;}
/* text boxes, drop-down lists and the chat box */
[data-testid="stMain"] div:has(> input[type="text"]), [data-testid="stMain"] div:has(> input[type="number"]),
[data-testid="stMain"] div:has(> textarea), [data-testid="stBottom"] div:has(> textarea),
[data-testid="stBottom"] [data-testid="stChatInput"], [data-testid="stBottom"] [data-testid="stChatInput"] div {
  background-color: #1C1F26 !important; border-color: #3A404C !important;}
[data-testid="stMain"] input, [data-testid="stMain"] textarea, [data-testid="stBottom"] textarea {
  color: #F2EFE6 !important; -webkit-text-fill-color: #F2EFE6; caret-color: #F2C94C;}
[data-testid="stMain"] input::placeholder, [data-testid="stMain"] textarea::placeholder, [data-testid="stBottom"] textarea::placeholder {
  color: #A8A294 !important; -webkit-text-fill-color: #A8A294;}
.react-aria-Popover, [role="listbox"] {background-color: #1C1F26 !important;}
[role="listbox"] [role="option"], [role="listbox"] [role="option"] * {color: #F2EFE6 !important;}
[role="listbox"] [role="option"]:hover, [role="listbox"] [role="option"][data-focused="true"],
[role="listbox"] [role="option"][aria-selected="true"] {background-color: #2A2F3A !important;}
/* buttons: gold for the main action, dark for the rest */
[data-testid="stMain"] button[data-testid^="stBaseButton-secondary"] {background-color: #1C1F26; color: #F2EFE6; border-color: #3A404C;}
[data-testid="stMain"] button[data-testid^="stBaseButton-secondary"]:hover {border-color: #E3B341; color: #F2C94C;}
[data-testid="stMain"] button[data-testid^="stBaseButton-primary"] {background-color: #E3B341; border-color: #E3B341; color: #121418;}
[data-testid="stMain"] button[data-testid^="stBaseButton-primary"]:hover {background-color: #F2C94C; border-color: #F2C94C; color: #121418;}
[data-testid="stMain"] button[data-testid^="stBaseButton-primary"] p {color: #121418;}
[data-testid="stMain"] button:disabled, [data-testid="stMain"] button:disabled p {background-color: #16191E; color: #8F8A80; border-color: #2A2F3A;}
/* radio buttons, check boxes and progress bars take the gold of the night actions */
[data-testid="stMain"] label[data-baseweb="radio"]:has(input:checked) > div:first-child {background-color: #E3B341 !important;}
[data-testid="stMain"] label[data-baseweb="radio"]:has(input:checked) > div:first-child > div {background-color: #121418 !important;}
[data-testid="stMain"] label[data-baseweb="checkbox"]:has(input:checked) > span:first-child {
  background-color: #E3B341 !important; border-color: #E3B341 !important;}
[data-testid="stMain"] [data-testid="stProgressBarTrack"] {background-color: #2E333D !important;}
[data-testid="stMain"] [data-testid="stProgressBarTrack"] > div {background-color: #E3B341 !important;}
/* panels: expanders, bordered boxes, forms, chat messages, tabs */
[data-testid="stMain"] [data-testid="stExpander"] details {background-color: #181B21; border-color: #2E333D;}
[data-testid="stMain"] [data-testid="stExpander"] summary:hover, [data-testid="stMain"] [data-testid="stExpander"] summary:hover p {color: #F2C94C;}
[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"], [data-testid="stMain"] [data-testid="stForm"] {border-color: #2E333D;}
[data-testid="stMain"] [data-testid="stChatMessage"] {background-color: #181B21;}
[data-testid="stMain"] [data-baseweb="tab"] {color: #B8B2A4;}
[data-testid="stMain"] [data-baseweb="tab"][aria-selected="true"], [data-testid="stMain"] [data-baseweb="tab"][aria-selected="true"] p {color: #F2C94C;}
[data-testid="stMain"] [data-baseweb="tab-highlight"] {background-color: #E3B341;}
[data-testid="stMain"] [data-baseweb="tab-border"] {background-color: #2E333D;}
/* messages: dark tints with light text */
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {background-color: #123321;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {background-color: #172554;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {background-color: #3A2F0B;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {background-color: #3B1A1D;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) * {color: #86EFAC;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) * {color: #BFDBFE;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) * {color: #FCD34D;}
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) * {color: #FCA5A5;}
/* simple tables */
[data-testid="stMain"] [data-testid="stTable"] th, [data-testid="stMain"] [data-testid="stTable"] td {
  color: #F2EFE6; border-color: #2E333D; background-color: transparent;}
/* light panels for what a stylesheet cannot recolour */
[data-testid="stMain"] [data-testid="stVegaLiteChart"], [data-testid="stMain"] [data-testid="stGraphVizChart"],
[data-testid="stMain"] [data-testid="stDataFrame"], [data-testid="stMain"] .jt-diagram {
  background-color: #FFFFFF; border-radius: 10px; padding: .5rem;}
[data-testid="stMain"] [data-testid="stCode"] pre {background-color: #F6F7F9 !important;}
/* the tutor's own elements */
.jt-card {background: #181B21; border-color: #2E333D;}
.jt-card.accent {border-left-color: #E3B341; background: #1F1B10;}
.jt-chip.mastered {background: #123321; color: #86EFAC;} .jt-chip.open {background: #1E2A4A; color: #BFDBFE;}
.jt-chip.locked {background: #2A2F3A; color: #CBD5E1;} .jt-chip.kind {background: #3A2F0B; color: #FCD34D;}
.jt-small {color: #B8B2A4;}
</style>
"""


def set_appearance() -> None:
    """Keep the switch on one of its two modes: clicking the selected mode again would otherwise clear it."""
    s = S()
    if s.appearance_pick is None:
        s.appearance_pick = s.get("appearance", APPEARANCES[0])
    s.appearance = s.appearance_pick


def clear_session() -> None:
    """Forget everything about the session (sign-out, deletion) except the chosen appearance."""
    appearance = st.session_state.get("appearance", APPEARANCES[0])
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.appearance = appearance


# --------------------------------------------------------------------------- main
def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    if S().get("appearance") == "Night":
        st.markdown(NIGHT_CSS, unsafe_allow_html=True)
    try:
        kb, engine, policy, store = core()
    except Exception as exc:  # a missing or broken ontology must give a clear message
        st.error(f"JouleTutor could not start because the ontology could not be loaded: {exc}")
        st.stop()
    s = S()
    if "code" not in s:
        page_sign_in(kb, engine, store)
        return

    with st.sidebar:
        st.markdown("## ⚡ JouleTutor")
        st.caption(
            f"Signed in as **{s.code}**"
            + (" (simulated demonstration learner)" if s.code == DEMO_CODE else "")
        )
        prog = policy.progress(s.state)
        st.markdown(energy_meter(prog["mastered"], prog["total"]), unsafe_allow_html=True)
        if s.get("goto") or "nav" not in s:  # apply a pending navigation before the radio is drawn
            s.nav = s.get("goto") or s.page
            s.goto = None
        st.radio(
            "Go to",
            PAGES,
            key="nav",
            format_func=lambda p: f"{ICONS[p]} {p}",
            label_visibility="collapsed",
        )
        s.page = s.nav
        st.divider()
        if "appearance_pick" not in s:
            s.appearance_pick = s.get("appearance", APPEARANCES[0])
        st.segmented_control(
            "Appearance",
            APPEARANCES,
            key="appearance_pick",
            on_change=set_appearance,
            format_func=lambda m: f"{APPEARANCE_ICONS[m]} {m}",
            width="stretch",
            help="Night is a dark appearance for low light. Charts, tables and diagrams keep light panels.",
        )
        st.caption(f"Ontology: {kb.metrics['source']}")
        st.caption("Tutor chat: " + ("AI model" if s.llm.live else "offline"))
        if st.button("Sign out", icon=":material/logout:"):
            clear_session()
            st.rerun()

    page = s.page
    if page == "My pathway":
        page_pathway(kb, engine, policy, store)
    elif page == "Learn":
        page_learn(kb, engine, policy, store)
    elif page == "Practise":
        page_practise(kb, engine, policy, store)
    elif page == "Progress":
        page_progress(kb, policy, store)
    elif page == "Ask the tutor":
        page_chat(kb, engine, store)
    elif page == "Ontology explorer":
        page_explorer(kb)
    else:
        page_about(kb, store)


main()
