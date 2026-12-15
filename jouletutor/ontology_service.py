"""The single gateway between the application and the OWL ontology.

Responsibilities
----------------
1. Load ``jouletutor.owl`` with Owlready2 and obtain its logical consequences
   from the HermiT reasoner (or from the inference cache, see below).
2. Read the knowledge base with SPARQL into immutable Python records, so that
   every lesson, problem, hint and mal-rule shown by the tutor comes from the
   ontology and none is hard-coded.
3. Answer learner-specific questions with live SPARQL queries, by writing the
   learner's state into the ontology's student-model classes.

Inference cache
---------------
Reasoning takes seconds and needs Java, so it is done once.  The asserted and
inferred triples are saved to ``jouletutor_inferred.owl`` together with the
SHA-256 digest of the asserted file.  On later starts the materialised file is
loaded directly; if the ontology has been edited (for example in Protege) the
digest no longer matches and the reasoner is run again.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from owlready2 import ThingClass, World, sync_reasoner_hermit

from . import config

PREFIXES = (
    f"PREFIX : <{config.BASE_IRI}>\n"
    "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>\n"
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
    "PREFIX owl: <http://www.w3.org/2002/07/owl#>\n"
)
LEARNER_IRI = "http://www.semanticweb.org/jouletutor/learners#"


# --------------------------------------------------------------------------
# Immutable records handed to the rest of the application
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Unit:
    id: str
    symbol: str
    label: str
    factor: float
    si_id: str
    scaled: bool


@dataclass(frozen=True)
class Quantity:
    id: str
    label: str
    symbol: str
    definition: str
    si_unit: str
    alt_units: tuple
    confused_with: tuple
    is_energy: bool


@dataclass(frozen=True)
class Formula:
    id: str
    text: str
    latex: str
    expr: str
    note: str
    defines: str
    involves: tuple


@dataclass(frozen=True)
class Concept:
    id: str
    label: str
    topic: str
    topic_label: str
    seq: int
    tier: str
    definition: str
    explanation: str
    analogy: str
    example: str
    keywords: tuple
    formulas: tuple
    direct_prereqs: tuple
    all_prereqs: tuple
    misconceptions: tuple
    inherited_misconceptions: tuple
    prior: float
    learn: float
    slip: float


@dataclass(frozen=True)
class Parameter:
    symbol: str
    quantity: str
    unit: str
    lo: float | None
    hi: float | None
    step: float | None
    choices: tuple


@dataclass(frozen=True)
class MalRule:
    id: str
    expr: str
    misconception: str


@dataclass(frozen=True)
class GenericRule:
    id: str
    ratio: float
    misconception: str
    needs: str


@dataclass(frozen=True)
class ForceSpec:
    """One arrow of a free-body diagram, as described in the ontology."""

    kind: str  # the most specific ForceArrow class, e.g. TensionArrow
    name: str  # its label without 'arrow', e.g. 'tension'
    direction: str  # expression, degrees anticlockwise from the horizontal (or from the slope)
    from_surface: bool
    towards_body: bool  # a push: the arrow ends at the body
    label: str
    magnitude: str | None  # SI expression, or None if the force is unknown
    angle_text: str | None  # text of the angle marked against the reference line


@dataclass(frozen=True)
class DiagramSpec:
    """A free-body diagram or a sketch of the situation, as described in the ontology."""

    id: str
    kind: str  # FreeBodyDiagram | SituationSketch
    layout: str
    layout_text: str
    body: str
    slope: str | None  # angle of an inclined surface (expression, degrees)
    forces: tuple  # ForceSpec, in the authored order
    labels: tuple  # (slot, text) pairs


@dataclass(frozen=True)
class NumericItem:
    id: str
    concept: str
    concepts: tuple
    level: int
    stem: str
    params: tuple
    answer_expr: str
    answer_unit: str
    target: str
    principal_formula: str
    formulas: tuple
    steps: tuple
    hints: tuple
    malrules: tuple
    guess: float
    presupposes: tuple
    can_diagnose: tuple
    needs_conversion: bool
    kind: str = "numeric"
    diagram: DiagramSpec | None = None


@dataclass(frozen=True)
class Option:
    id: str
    text: str
    correct: bool
    misconception: str | None
    feedback: str


@dataclass(frozen=True)
class ConceptualItem:
    id: str
    concept: str
    concepts: tuple
    stem: str
    options: tuple
    guess: float
    can_diagnose: tuple
    level: int = 1
    kind: str = "conceptual"


@dataclass(frozen=True)
class Misconception:
    id: str
    label: str
    kind: str
    description: str
    remediation: str
    concerns: tuple


@dataclass(frozen=True)
class Policy:
    mastery: float
    review: float
    level2: float
    level3: float
    fade: float
    remediation_trigger: int
    struggle_trigger: int
    tolerance: float
    near_miss: float


class OntologyUnavailable(RuntimeError):
    """The ontology file is missing or cannot be parsed."""


# --------------------------------------------------------------------------
class OntologyService:
    """Loads the ontology, reasons over it and exposes its contents."""

    def __init__(
        self,
        ontology_path: Path | str = config.ONTOLOGY_PATH,
        *,
        use_cache: bool = True,
        run_reasoner: bool = True,
    ):
        self.path = Path(ontology_path)
        if not self.path.exists():
            raise OntologyUnavailable(f"Ontology file not found: {self.path}")
        self.inferred_path = self.path.with_name(self.path.stem + "_inferred.owl")
        self.digest_path = self.path.with_name(self.path.stem + "_inferred.sha256")
        self.lock = threading.RLock()  # Streamlit serves each session from its own thread
        self.metrics: dict = {}
        self._load(use_cache, run_reasoner)
        t0 = time.perf_counter()
        self._read_knowledge_base()
        self.metrics["snapshot_s"] = time.perf_counter() - t0

    # ------------------------------------------------------------------ loading and reasoning
    def _load(self, use_cache: bool, run_reasoner: bool) -> None:
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.metrics["ontology_sha256"] = digest
        cache_ok = (
            use_cache
            and self.inferred_path.exists()
            and self.digest_path.exists()
            and self.digest_path.read_text().strip() == digest
        )
        self.world = World()
        t0 = time.perf_counter()
        source = self.inferred_path if cache_ok else self.path  # the cache needs no Java
        # an open file, not a file:// IRI, which Owlready2 turns into an invalid path on Windows
        with open(source, "rb") as fh:
            self.onto = self.world.get_ontology(source.as_uri()).load(fileobj=fh)
        if cache_ok:
            self.metrics.update(source="inference cache", reasoning_s=0.0, inferred=True)
        else:
            self.metrics.update(source="asserted only", reasoning_s=0.0, inferred=False)
        self.metrics["load_s"] = time.perf_counter() - t0
        self.metrics["triples_loaded"] = len(self.world.as_rdflib_graph())
        if not cache_ok and run_reasoner:
            self.reason()
        self.ns = self.world.get_namespace(config.BASE_IRI)
        self.learners = self.world.get_ontology(LEARNER_IRI)  # runtime ABox for the student model

    def reason(self) -> bool:
        """Run HermiT, materialise the inferences and refresh the cache.  Returns True on success."""
        if shutil.which("java") is None:
            self.metrics.update(source="asserted only (Java not found)", inferred=False)
            return False
        before = len(self.world.as_rdflib_graph())
        t0 = time.perf_counter()
        try:
            with self.lock, self.onto:
                sync_reasoner_hermit(self.world, infer_property_values=True, debug=0)
        except (
            Exception
        ) as exc:  # an inconsistent ontology raises OwlReadyInconsistentOntologyError
            self.metrics.update(
                source="asserted only (reasoner failed)",
                inferred=False,
                reasoner_error=f"{type(exc).__name__}: {str(exc)[:300]}",
            )
            return False
        self.metrics.update(
            source="live reasoner (HermiT)",
            inferred=True,
            reasoning_s=time.perf_counter() - t0,
            triples_asserted=before,
            triples_inferred=len(self.world.as_rdflib_graph()) - before,
            inconsistent_classes=[c.name for c in self.world.inconsistent_classes()],
        )
        try:  # the cache is an optimisation: failure to write it is not fatal
            self.onto.save(file=str(self.inferred_path), format="rdfxml")
            self.digest_path.write_text(self.metrics["ontology_sha256"])
        except OSError:
            pass
        return True

    # ------------------------------------------------------------------ SPARQL helpers
    def rows(self, query: str, params: list | None = None) -> list[list]:
        """Run a SELECT query with the standard prefixes and return its rows."""
        with self.lock:
            return [
                list(r)
                for r in self.world.sparql(
                    PREFIXES + query, params or [], error_on_undefined_entities=False
                )
            ]

    @staticmethod
    def _id(entity) -> str:
        return entity.name if hasattr(entity, "name") else str(entity)

    def _group(self, query: str) -> dict[str, list]:
        """Rows of a two-column query grouped by the first column (subject id -> list of values)."""
        out: dict[str, list] = {}
        for subject, value in self.rows(query):
            out.setdefault(self._id(subject), []).append(
                self._id(value) if hasattr(value, "name") else value
            )
        # A triple store returns rows in no guaranteed order (it differs between the asserted file, the
        # inference cache and a Protege round trip), so every multi-valued result is put in a fixed order.
        return {subject: sorted(set(values), key=str) for subject, values in out.items()}

    def _text(self, entity, prop: str, default: str = "") -> str:
        value = getattr(entity, prop, None)
        return default if value is None else str(value)

    # ------------------------------------------------------------------ reading the knowledge base
    def _read_diagrams(self) -> dict[str, DiagramSpec]:
        """The free-body diagram or sketch of each numeric problem, keyed by problem id."""
        root = self.ns.ForceArrow
        forces: dict[str, list] = {}
        for d, f in self.rows("SELECT ?d ?f WHERE { ?d :showsForce ?f }"):
            kinds = [c for c in f.is_a if isinstance(c, ThingClass) and issubclass(c, root)]
            kind = next(k for k in kinds if all(issubclass(k, other) for other in kinds))  # most specific
            order = int(f.name.rsplit("_", 1)[1])
            forces.setdefault(self._id(d), []).append(
                (
                    order,
                    ForceSpec(
                        kind=kind.name,
                        name=str(kind.label.first() or kind.name).removesuffix(" arrow").lower().replace("-", " "),
                        direction=str(f.hasDirectionExpression),
                        from_surface=bool(f.isMeasuredFromSurface),
                        towards_body=bool(f.isDrawnTowardsBody),
                        label=str(f.hasLabelText),
                        magnitude=f.hasMagnitudeExpression,
                        angle_text=f.hasAngleMarkerText,
                    ),
                )
            )
        labels: dict[str, list] = {}
        for d, slot, text in self.rows(
            "SELECT ?d ?s ?t WHERE { ?d :hasDiagramLabel ?l . ?l :hasLabelSlot ?s . ?l :hasLabelText ?t }"
        ):
            labels.setdefault(self._id(d), []).append((str(slot), str(text)))
        out: dict[str, DiagramSpec] = {}
        for i, d, layout, body in self.rows(
            "SELECT ?i ?d ?lay ?b WHERE { ?i :hasDiagram ?d . ?d :hasLayout ?lay . ?d :depictsBody ?b }"
        ):
            did = self._id(d)
            out[self._id(i)] = DiagramSpec(
                id=did,
                kind="FreeBodyDiagram" if isinstance(d, self.ns.FreeBodyDiagram) else "SituationSketch",
                layout=self._id(layout),
                layout_text=str(layout.comment.first() or ""),
                body=str(body),
                slope=d.hasSurfaceAngleExpression,
                forces=tuple(spec for _, spec in sorted(forces.get(did, []), key=lambda x: x[0])),
                labels=tuple(sorted(labels.get(did, []))),
            )
        return out

    def _read_knowledge_base(self) -> None:
        """Populate the immutable snapshot.  One SPARQL query per kind of entity."""
        ns = self.ns
        # --- units (competency question CQ3) ---------------------------------------
        scaled = {
            self._id(u): (float(f), self._id(b))
            for u, f, b in self.rows(
                "SELECT ?u ?f ?b WHERE { ?u :isScaledFormOf ?b . ?u :hasConversionFactorToSI ?f }"
            )
        }
        self.units: dict[str, Unit] = {}
        for u, symbol in self.rows(
            "SELECT DISTINCT ?u ?s WHERE { ?u rdf:type/rdfs:subClassOf* :Unit . ?u :hasSymbol ?s }"
        ):
            uid = self._id(u)
            factor, base = scaled.get(uid, (1.0, uid))
            self.units[uid] = Unit(uid, symbol, (u.label or [uid])[0], factor, base, uid in scaled)

        # --- constants ---------------------------------------------------------------
        self.constants: dict[str, float] = {
            s: float(v)
            for s, v in self.rows(
                "SELECT ?s ?v WHERE { ?c rdf:type :PhysicalConstant . ?c :hasSymbol ?s . ?c :hasNumericValue ?v }"
            )
        }

        # --- quantities (CQ3, CQ9) ---------------------------------------------------
        alt = self._group("SELECT ?q ?u WHERE { ?q :hasAlternativeUnit ?u }")
        confused = self._group("SELECT ?q ?o WHERE { ?q :isCommonlyConfusedWith ?o }")
        energy = {
            self._id(r[0]) for r in self.rows("SELECT ?q WHERE { ?q rdf:type :EnergyQuantity }")
        }
        self.quantities: dict[str, Quantity] = {}
        for q, symbol, si in self.rows(
            "SELECT DISTINCT ?q ?s ?u WHERE { ?q :hasSIUnit ?u . ?q :hasSymbol ?s }"
        ):
            qid = self._id(q)
            self.quantities[qid] = Quantity(
                qid,
                (q.label or [qid])[0],
                symbol,
                self._text(q, "hasDefinition"),
                self._id(si),
                tuple(alt.get(qid, [])),
                tuple(confused.get(qid, [])),
                qid in energy,
            )

        # --- formulas (CQ2) ------------------------------------------------------------
        involves = self._group("SELECT ?f ?q WHERE { ?f :involvesQuantity ?q }")
        self.formulas: dict[str, Formula] = {}
        for f, text, latex, expr, defines in self.rows(
            "SELECT ?f ?t ?l ?e ?q WHERE { ?f :hasExpressionText ?t . ?f :hasLatex ?l . "
            "?f :hasComputableExpression ?e . ?f :definesQuantity ?q }"
        ):
            fid = self._id(f)
            self.formulas[fid] = Formula(
                fid,
                text,
                latex,
                expr,
                self._text(f, "hasUsageNote"),
                self._id(defines),
                tuple(involves.get(fid, [])),
            )

        # --- misconceptions (CQ5) --------------------------------------------------------
        concerns = self._group("SELECT ?m ?c WHERE { ?m :concernsConcept ?c }")
        self.misconceptions: dict[str, Misconception] = {}
        for m, kind, desc, remedy in self.rows(
            "SELECT ?m ?k ?d ?r WHERE { ?m rdf:type ?k . ?k rdfs:subClassOf :Misconception . "
            "?m :hasDescription ?d . ?m :hasRemediationText ?r }"
        ):
            mid = self._id(m)
            self.misconceptions[mid] = Misconception(
                mid,
                (m.label or [mid])[0],
                self._id(kind),
                desc,
                remedy,
                tuple(concerns.get(mid, [])),
            )
        self.generic_rules = tuple(
            sorted(
                (
                    GenericRule(
                        self._id(r),
                        float(ratio),
                        self._id(m),
                        self._text(r, "appliesWhenExpressionMentions"),
                    )
                    for r, ratio, m in self.rows(
                        "SELECT ?r ?x ?m WHERE { ?r rdf:type :GenericMalRule . ?r :hasRatio ?x . "
                        "?r :evidencesMisconception ?m }"
                    )
                ),
                key=lambda g: g.id,
            )
        )

        # --- knowledge components (CQ1, CQ11, CQ12) -----------------------------------------
        direct = self._group("SELECT ?c ?p WHERE { ?c :hasDirectPrerequisite ?p }")
        # Transitive closure.  The union covers both materialised hasPrerequisite triples (from the
        # reasoner) and the asserted sub-property triples, which SPARQL does not entail by itself.
        closure = self._group("SELECT ?c ?p WHERE { ?c :hasPrerequisite ?p }")
        for c, p in self.rows(
            "SELECT DISTINCT ?c ?p WHERE { ?c :hasSequenceIndex ?n . ?c :hasDirectPrerequisite+ ?p }"
        ):
            closure.setdefault(self._id(c), []).append(self._id(p))
        forms = self._group("SELECT ?c ?f WHERE { ?c :hasFormula ?f }")
        key_formula = {
            self._id(c): self._id(f)
            for c, f in self.rows("SELECT ?c ?f WHERE { ?c :hasKeyFormula ?f }")
        }
        keywords = self._group("SELECT ?c ?k WHERE { ?c :hasKeyword ?k }")
        known = self._group("SELECT ?c ?m WHERE { ?m :concernsConcept ?c }")
        inherited = self._group("SELECT ?c ?m WHERE { ?m :mayAffectConcept ?c }")
        self.concepts: dict[str, Concept] = {}
        rows = self.rows(
            "SELECT ?c ?seq ?t ?kind WHERE { ?c :hasSequenceIndex ?seq . ?c :belongsToTopic ?t . "
            "?c rdf:type ?kind . ?kind rdfs:subClassOf :KnowledgeComponent } ORDER BY ?seq"
        )
        order = {self._id(c): int(seq) for c, seq, _, _ in rows}  # curriculum order of the concepts
        by_sequence = lambda ids: tuple(
            sorted(set(ids), key=lambda k: order.get(k, 0))
        )  # noqa: E731
        for c, seq, topic, kind in rows:
            cid = self._id(c)
            key = key_formula[cid]
            resource = lambda prop: (
                getattr(c, prop)[0].hasContentText if getattr(c, prop) else ""
            )  # noqa: E731
            self.concepts[cid] = Concept(
                id=cid,
                label=(c.label or [cid])[0],
                topic=self._id(topic),
                topic_label=(topic.label or [""])[0],
                seq=int(seq),
                tier="core" if self._id(kind) == "CoreConcept" else "extension",
                definition=self._text(c, "hasDefinition"),
                explanation=resource("hasExplanation"),
                analogy=resource("hasAnalogy"),
                example=resource("hasWorkedExample"),
                keywords=tuple(keywords.get(cid, [])),
                formulas=(key, *[f for f in forms.get(cid, []) if f != key]),  # key formula first
                direct_prereqs=by_sequence(direct.get(cid, [])),
                all_prereqs=by_sequence(closure.get(cid, [])),
                misconceptions=tuple(sorted(known.get(cid, []))),
                inherited_misconceptions=tuple(
                    sorted(set(inherited.get(cid, [])) - set(known.get(cid, [])))
                ),
                prior=float(c.hasPriorKnowledge),
                learn=float(c.hasLearnRate),
                slip=float(c.hasSlipRate),
            )
        seq_of = {cid: c.seq for cid, c in self.concepts.items()}

        # --- assessment items (CQ4, CQ6, CQ7, CQ10) -----------------------------------------
        assesses = self._group("SELECT ?i ?c WHERE { ?i :assessesConcept ?c }")
        presupposes = self._group("SELECT ?i ?c WHERE { ?i :presupposesConcept ?c }")
        diagnoses = self._group("SELECT ?i ?m WHERE { ?i :canDiagnose ?m }")
        requires = self._group("SELECT ?i ?f WHERE { ?i :requiresFormula ?f }")
        conversion = {
            self._id(r[0])
            for r in self.rows("SELECT ?i WHERE { ?i rdf:type :UnitConversionProblem }")
        }
        params: dict[str, list] = {}
        for i, p, symbol, q, u in self.rows(
            "SELECT ?i ?p ?s ?q ?u WHERE { ?i :hasParameter ?p . ?p :hasSymbol ?s . "
            "?p :representsQuantity ?q . ?p :hasParameterUnit ?u }"
        ):
            choices = tuple(sorted(float(v) for v in p.hasAllowedValue))
            params.setdefault(self._id(i), []).append(
                Parameter(
                    symbol,
                    self._id(q),
                    self._id(u),
                    None if choices else float(p.hasMinValue),
                    None if choices else float(p.hasMaxValue),
                    None if choices else float(p.hasStepSize),
                    choices,
                )
            )
        steps: dict[str, list] = {}
        for i, order, text in self.rows(
            "SELECT ?i ?n ?t WHERE { ?i :hasSolutionStep ?s . ?s :hasStepOrder ?n . ?s :hasStepText ?t }"
        ):
            steps.setdefault(self._id(i), []).append((int(order), text))
        hints: dict[str, dict] = {}
        for i, kind, text in self.rows(
            "SELECT ?i ?k ?t WHERE { ?i :hasHint ?h . ?h rdf:type ?k . "
            "?k rdfs:subClassOf :Hint . ?h :hasHintText ?t }"
        ):
            hints.setdefault(self._id(i), {})[self._id(kind)] = text
        malrules: dict[str, list] = {}
        for i, r, expr, m in self.rows(
            "SELECT ?i ?r ?e ?m WHERE { ?i :hasMalRule ?r . ?r :hasMalExpression ?e . "
            "?r :evidencesMisconception ?m }"
        ):
            malrules.setdefault(self._id(i), []).append(MalRule(self._id(r), expr, self._id(m)))

        diagrams = self._read_diagrams()

        self.numeric_items: dict[str, NumericItem] = {}
        for i, stem, level, guess, expr, unit, target, principal in self.rows(
            "SELECT ?i ?stem ?lvl ?g ?e ?u ?q ?f WHERE { ?i rdf:type :NumericProblem . ?i :hasStem ?stem . "
            "?i :hasDifficultyLevel ?lvl . ?i :hasGuessRate ?g . ?i :hasAnswerExpression ?e . "
            "?i :hasAnswerUnit ?u . ?i :hasTargetQuantity ?q . ?i :hasPrincipalFormula ?f }"
        ):
            iid = self._id(i)
            kcs = tuple(
                sorted(assesses.get(iid, []), key=lambda k: -seq_of.get(k, 0))
            )  # most advanced concept first
            hint = hints.get(iid, {})
            self.numeric_items[iid] = NumericItem(
                id=iid,
                concept=kcs[0],
                concepts=kcs,
                level=int(level),
                stem=stem,
                params=tuple(
                    sorted(params.get(iid, []), key=lambda p: stem.find("{" + p.symbol + "}"))
                ),
                answer_expr=expr,
                answer_unit=self._id(unit),
                target=self._id(target),
                principal_formula=self._id(principal),
                formulas=tuple(sorted(set(requires.get(iid, [])))),
                steps=tuple(t for _, t in sorted(steps.get(iid, []))),
                hints=(
                    hint.get("PointingHint", ""),
                    hint.get("TeachingHint", ""),
                    hint.get("BottomOutHint", ""),
                ),
                malrules=tuple(sorted(malrules.get(iid, []), key=lambda r: r.id)),
                guess=float(guess),
                presupposes=tuple(sorted(presupposes.get(iid, []))),
                can_diagnose=tuple(sorted(diagnoses.get(iid, []))),
                needs_conversion=iid in conversion,
                diagram=diagrams.get(iid),
            )

        options: dict[str, list] = {}
        for i, o, order, text, correct in self.rows(
            "SELECT ?i ?o ?n ?t ?ok WHERE { ?i :hasAnswerOption ?o . ?o :hasOptionOrder ?n . "
            "?o :hasOptionText ?t . ?o :isCorrectOption ?ok }"
        ):
            m = o.evidencesMisconception
            options.setdefault(self._id(i), []).append(
                (
                    int(order),
                    Option(
                        self._id(o),
                        text,
                        bool(correct),
                        self._id(m) if m is not None else None,
                        self._text(o, "hasFeedbackText"),
                    ),
                )
            )
        self.conceptual_items: dict[str, ConceptualItem] = {}
        for i, stem, guess in self.rows(
            "SELECT ?i ?stem ?g WHERE { ?i rdf:type :ConceptualQuestion . "
            "?i :hasStem ?stem . ?i :hasGuessRate ?g }"
        ):
            iid = self._id(i)
            kcs = tuple(sorted(assesses.get(iid, []), key=lambda k: -seq_of.get(k, 0)))
            self.conceptual_items[iid] = ConceptualItem(
                id=iid,
                concept=kcs[0],
                concepts=kcs,
                stem=stem,
                options=tuple(o for _, o in sorted(options.get(iid, []), key=lambda x: x[0])),
                guess=float(guess),
                can_diagnose=tuple(sorted(diagnoses.get(iid, []))),
            )

        # --- tutoring policy -------------------------------------------------------------------
        p = ns.DefaultTutoringPolicy
        self.policy = Policy(
            float(p.hasMasteryThreshold),
            float(p.hasReviewThreshold),
            float(p.hasLevel2Threshold),
            float(p.hasLevel3Threshold),
            float(p.hasScaffoldFadeThreshold),
            int(p.hasRemediationTrigger),
            int(p.hasStruggleTrigger),
            float(p.hasAnswerTolerance),
            float(p.hasNearMissTolerance),
        )
        self.topics = [
            (self._id(t), (t.label or [""])[0], self._text(t, "hasDescription"))
            for t, _ in self.rows(
                "SELECT ?t ?n WHERE { ?t rdf:type :Topic . ?t :hasSequenceIndex ?n } ORDER BY ?n"
            )
        ]
        # Rows come back in file order, and the serialiser does not write an ontology in the same order
        # twice.  Sorting every dictionary by identifier makes behaviour (and the evaluation) repeatable.
        for name in ("units", "quantities", "formulas", "misconceptions", "numeric_items", "conceptual_items"):
            setattr(self, name, dict(sorted(getattr(self, name).items())))
        self.metrics.update(
            n_concepts=len(self.concepts),
            n_numeric_items=len(self.numeric_items),
            n_conceptual_items=len(self.conceptual_items),
            n_misconceptions=len(self.misconceptions),
            n_formulas=len(self.formulas),
            n_units=len(self.units),
            n_quantities=len(self.quantities),
        )

    # ------------------------------------------------------------------ convenience look-ups
    def items_for(self, concept_id: str, level: int | None = None) -> list[NumericItem]:
        return sorted(
            (
                i
                for i in self.numeric_items.values()
                if i.concept == concept_id and (level is None or i.level == level)
            ),
            key=lambda i: i.id,
        )

    def conceptual_for(self, concept_id: str) -> list[ConceptualItem]:
        return sorted(
            (i for i in self.conceptual_items.values() if i.concept == concept_id),
            key=lambda i: i.id,
        )

    def item(self, item_id: str):
        return self.numeric_items.get(item_id) or self.conceptual_items[item_id]

    def diagnostic_items(
        self, misconception_id: str, allowed_concepts: set[str] | None = None
    ) -> list:
        """Items that can diagnose a misconception (inferred relation canDiagnose), easiest first."""
        pool = [
            i
            for i in list(self.numeric_items.values()) + list(self.conceptual_items.values())
            if misconception_id in i.can_diagnose
            and (allowed_concepts is None or i.concept in allowed_concepts)
        ]
        return sorted(pool, key=lambda i: (i.level, i.kind != "conceptual", i.id))

    def answer_units(self, item: NumericItem) -> list[Unit]:
        """Units offered in the answer box: every unit of the target quantity plus the SI units of
        quantities that learners commonly confuse with it (ontology-driven distractors)."""
        q = self.quantities[item.target]
        ids = [q.si_unit, *q.alt_units]
        ids += [self.quantities[o].si_unit for o in q.confused_with]
        seen, out = set(), []
        for uid in ids:
            if uid not in seen:
                seen.add(uid)
                out.append(self.units[uid])
        return out

    def commensurable(self, unit_id: str, quantity_id: str) -> bool:
        """True if a value in ``unit_id`` can express ``quantity_id`` (same SI unit after conversion)."""
        return self.units[unit_id].si_id == self.quantities[quantity_id].si_unit

    # ------------------------------------------------------------------ student model in the ontology
    def sync_learner(
        self,
        code: str,
        mastery: dict[str, float],
        *,
        threshold: float | None = None,
        full: bool = False,
    ) -> None:
        """Write a learner's state into the ontology's student-model classes.

        ``hasMastered`` is always kept up to date (it drives the pathway query).  Rule R1 of the ontology
        (MasteredState -> hasMastered) is applied here directly, because calling the Java reasoner after
        every answer would take seconds; a unit test checks that this fast path derives exactly what
        HermiT derives for the demonstration learner.  With ``full=True`` the MasteryState individuals and
        their probabilities are written as well (used by the transparency page).
        """
        ns = self.ns
        threshold = self.policy.mastery if threshold is None else threshold
        mastered_ids = sorted(cid for cid, p in mastery.items() if p >= threshold)
        with self.lock:
            learner = self.world[LEARNER_IRI + f"L_{code}"]
            if (
                learner is not None
                and not full
                and sorted(c.name for c in learner.hasMastered) == mastered_ids
            ):
                return  # nothing changed: skip the write
            with self.learners:
                if learner is None:
                    learner = ns.Learner(f"L_{code}", namespace=self.learners)
                    learner.hasLearnerCode = code
                learner.hasMastered = [ns[cid] for cid in mastered_ids]
                if full:
                    for cid, p in mastery.items():
                        state = ns.MasteryState(f"L_{code}_state_{cid}", namespace=self.learners)
                        state.ofLearner = learner
                        state.aboutConcept = ns[cid]
                        state.hasMasteryProbability = round(float(p), 4)

    def unlocked_concepts(self, code: str) -> list[str]:
        """CQ8: concepts the learner has not mastered whose direct prerequisites are all mastered.

        The nested FILTER NOT EXISTS is negation as failure: a concept with no recorded mastery counts as
        not mastered.  This closed-world reading is right for a student model, and is the reason the
        question is answered in SPARQL rather than by the open-world OWL reasoner.
        """
        query = """SELECT ?c WHERE {
            ?c :belongsToTopic ?t . ?c :hasSequenceIndex ?n .
            FILTER NOT EXISTS { ??1 :hasMastered ?c }
            FILTER NOT EXISTS { ?c :hasDirectPrerequisite ?p . FILTER NOT EXISTS { ??1 :hasMastered ?p } }
        } ORDER BY ?n"""
        with self.lock:
            learner = self.world[LEARNER_IRI + f"L_{code}"]
            if learner is None:
                return [c.id for c in self.concepts.values() if not c.direct_prereqs]
            return [self._id(r[0]) for r in self.rows(query, [learner])]

    def forget_learner(self, code: str) -> None:
        """Remove a learner's individuals from the ontology (used by 'delete my data')."""
        from owlready2 import destroy_entity

        with self.lock:
            for entity in list(self.learners.individuals()):
                if entity.name == f"L_{code}" or entity.name.startswith(f"L_{code}_state_"):
                    destroy_entity(entity)

    def learner_triples(self, code: str) -> list[tuple[str, str, str]]:
        """The learner's state as readable triples, shown on the transparency page."""
        out = []
        with self.lock:
            learner = self.world[LEARNER_IRI + f"L_{code}"]
            if learner is None:
                return out
            for c in learner.hasMastered:
                out.append((learner.name, "hasMastered", c.name))
            for s in self.learners.individuals():
                if s.name.startswith(f"L_{code}_state_"):
                    out.append(
                        (s.name, "hasMasteryProbability", f"{float(s.hasMasteryProbability):.3f}")
                    )
        return sorted(out)

    # ------------------------------------------------------------------ ad-hoc queries (explorer page)
    _WRITE = re.compile(r"\b(insert|delete|load|clear|drop|create|add|move|copy)\b", re.IGNORECASE)

    def run_select(self, query: str, limit: int = 200) -> tuple[list[str], list[list[str]]]:
        """Run a read-only SELECT query typed by the user and return (variables, rows) as text."""
        if self._WRITE.search(query) or not re.search(r"\bselect\b", query, re.IGNORECASE):
            raise ValueError("Only SELECT queries are allowed.")
        if len(query) > 2000:
            raise ValueError("Query too long.")
        head = re.search(r"select\s+(distinct\s+)?(.*?)\s*where", query, re.IGNORECASE | re.DOTALL)
        variables = re.findall(r"\?(\w+)", head.group(2)) if head else []
        rows = []
        for row in self.rows(query)[:limit]:
            rows.append(
                [self._id(v) if hasattr(v, "name") else ("" if v is None else str(v)) for v in row]
            )
        return variables, rows

    def statistics(self) -> dict:
        """Counts for the ontology metrics table."""
        with self.lock:
            o = self.onto
            return dict(
                classes=len(list(o.classes())),
                object_properties=len(list(o.object_properties())),
                data_properties=len(list(o.data_properties())),
                individuals=len(list(o.individuals())),
                swrl_rules=len(list(o.rules())),
                triples=len(self.world.as_rdflib_graph()),
            )
