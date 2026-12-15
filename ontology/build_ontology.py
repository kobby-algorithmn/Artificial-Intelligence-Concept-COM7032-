"""Build the JouleTutor ontology (OWL 2 DL, RDF/XML) with Owlready2.

Run:  python ontology/build_ontology.py

The schema (TBox) is declared explicitly below, in the same order in which it
appears in Protege's Classes, Object properties and Data properties tabs.  The
individuals (ABox) are generated from the reviewed content in
``content_domain.py`` and ``content_pedagogy.py``.  The output file
``jouletutor.owl`` opens directly in Protege 5.6, where it can be inspected,
edited and re-classified with HermiT.
"""

from __future__ import annotations

import sys
from pathlib import Path

from owlready2 import (
    AllDifferent,
    AllDisjoint,
    AsymmetricProperty,
    ConstrainedDatatype,
    DataProperty,
    FunctionalProperty,
    Imp,
    InverseFunctionalProperty,
    IrreflexiveProperty,
    ObjectProperty,
    PropertyChain,
    Thing,
    TransitiveProperty,
    World,
)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import content_domain as D  # noqa: E402
import content_pedagogy as PED  # noqa: E402

BASE_IRI = "http://www.semanticweb.org/jouletutor/ontologies/2026/wep-tutor#"
OUT_FILE = HERE / "jouletutor.owl"
VERSION = "1.0.0"


def probability():
    """A fresh xsd:decimal[>= 0, <= 1] data range (each use is its own blank node in RDF)."""
    return ConstrainedDatatype(float, min_inclusive=0.0, max_inclusive=1.0)


def difficulty():
    """A fresh xsd:integer[>= 1, <= 3] data range."""
    return ConstrainedDatatype(int, min_inclusive=1, max_inclusive=3)


def describe(entity, label: str, comment: str | None = None):
    """Attach an rdfs:label and rdfs:comment so the entity is readable in Protege."""
    entity.label = [label]
    if comment:
        entity.comment = [comment]
    return entity


def build(out_file: Path = OUT_FILE) -> Path:
    world = World()  # a private quad-store: building never touches other ontologies
    onto = world.get_ontology(BASE_IRI)

    with onto:
        # ==================================================================
        # 1. CLASS HIERARCHY
        # ==================================================================
        class DomainEntity(Thing):
            pass

        class PedagogicalEntity(Thing):
            pass

        class LearnerEntity(Thing):
            pass

        describe(
            DomainEntity,
            "Domain entity",
            "Physics subject matter: what is to be learned (the domain model of the ITS).",
        )
        describe(
            PedagogicalEntity,
            "Pedagogical entity",
            "Teaching material and tutoring knowledge: how the subject is taught and assessed (the tutoring model).",
        )
        describe(
            LearnerEntity,
            "Learner entity",
            "What the system believes about an individual learner (the student model).",
        )
        AllDisjoint([DomainEntity, PedagogicalEntity, LearnerEntity])

        # ---- domain model -------------------------------------------------
        class Topic(DomainEntity):
            pass

        class KnowledgeComponent(DomainEntity):
            pass

        class CoreConcept(KnowledgeComponent):
            pass

        class ExtensionConcept(KnowledgeComponent):
            pass

        class PhysicalQuantity(DomainEntity):
            pass

        class ScalarQuantity(PhysicalQuantity):
            pass

        class VectorQuantity(PhysicalQuantity):
            pass

        class BaseQuantity(PhysicalQuantity):
            pass

        class DerivedQuantity(PhysicalQuantity):
            pass

        class Unit(DomainEntity):
            pass

        class SIBaseUnit(Unit):
            pass

        class SIDerivedUnit(Unit):
            pass

        class ScaledUnit(Unit):
            pass

        class EnergyUnit(Unit):
            pass

        class PhysicalConstant(DomainEntity):
            pass

        class Formula(DomainEntity):
            pass

        class DefiningEquation(Formula):
            pass

        class DerivedRelation(Formula):
            pass

        class PhysicalPrinciple(Formula):
            pass

        class Misconception(DomainEntity):
            pass

        class ConceptualMisconception(Misconception):
            pass

        class ProceduralError(Misconception):
            pass

        class UnitError(Misconception):
            pass

        describe(
            Topic, "Topic", "A unit of the curriculum that groups related knowledge components."
        )
        describe(
            KnowledgeComponent,
            "Knowledge component",
            "A teachable, assessable concept or skill. The student model holds one mastery estimate per knowledge component.",
        )
        describe(
            CoreConcept,
            "Core concept",
            "A knowledge component in the core translational work-energy-power curriculum.",
        )
        describe(
            ExtensionConcept,
            "Extension concept",
            "A knowledge component that extends the core curriculum to rotation of a rigid body.",
        )
        describe(
            PhysicalQuantity, "Physical quantity", "A measurable property of a physical system."
        )
        describe(ScalarQuantity, "Scalar quantity", "A quantity with magnitude only.")
        describe(VectorQuantity, "Vector quantity", "A quantity with magnitude and direction.")
        describe(
            BaseQuantity,
            "Base quantity",
            "A quantity treated as given rather than calculated from others in this domain.",
        )
        describe(
            DerivedQuantity, "Derived quantity", "A quantity defined in terms of other quantities."
        )
        describe(Unit, "Unit", "A unit of measurement.")
        describe(
            SIBaseUnit,
            "SI base unit",
            "A unit of an SI base quantity; here the metre, the kilogram and the second.",
        )
        describe(SIDerivedUnit, "SI derived unit", "A coherent SI unit formed from base units.")
        describe(
            ScaledUnit,
            "Scaled unit",
            "A prefixed or non-SI unit with a fixed conversion factor to an SI unit.",
        )
        describe(
            EnergyUnit,
            "Energy unit",
            "A unit in which energy and work are measured: the joule and its scaled forms.",
        )
        describe(
            PhysicalConstant, "Physical constant", "A fixed numerical value used in calculations."
        )
        describe(Formula, "Formula", "A mathematical relationship between physical quantities.")
        describe(DefiningEquation, "Defining equation", "An equation that defines a quantity.")
        describe(
            DerivedRelation,
            "Derived relation",
            "A relationship obtained by combining defining equations.",
        )
        describe(
            PhysicalPrinciple, "Physical principle", "A general law such as conservation of energy."
        )
        describe(
            Misconception,
            "Misconception",
            "A systematic error or wrong idea that produces predictable wrong answers.",
        )
        describe(
            ConceptualMisconception, "Conceptual misconception", "A wrong idea about the physics."
        )
        describe(
            ProceduralError, "Procedural error", "A faulty step in an otherwise correct method."
        )
        describe(UnitError, "Unit error", "A slip in handling units or prefixes.")

        AllDisjoint(
            [
                Topic,
                KnowledgeComponent,
                PhysicalQuantity,
                Unit,
                PhysicalConstant,
                Formula,
                Misconception,
            ]
        )
        AllDisjoint([CoreConcept, ExtensionConcept])
        AllDisjoint([ScalarQuantity, VectorQuantity])
        AllDisjoint([BaseQuantity, DerivedQuantity])
        AllDisjoint([SIBaseUnit, SIDerivedUnit, ScaledUnit])
        AllDisjoint([DefiningEquation, DerivedRelation, PhysicalPrinciple])
        AllDisjoint([ConceptualMisconception, ProceduralError, UnitError])

        # ---- tutoring model -----------------------------------------------
        class LearningResource(PedagogicalEntity):
            pass

        class Explanation(LearningResource):
            pass

        class Analogy(LearningResource):
            pass

        class WorkedExample(LearningResource):
            pass

        class AssessmentItem(PedagogicalEntity):
            pass

        class NumericProblem(AssessmentItem):
            pass

        class ConceptualQuestion(AssessmentItem):
            pass

        class ProblemParameter(PedagogicalEntity):
            pass

        class SolutionStep(PedagogicalEntity):
            pass

        class Hint(PedagogicalEntity):
            pass

        class PointingHint(Hint):
            pass

        class TeachingHint(Hint):
            pass

        class BottomOutHint(Hint):
            pass

        class MalRule(PedagogicalEntity):
            pass

        class SpecificMalRule(MalRule):
            pass

        class GenericMalRule(MalRule):
            pass

        class AnswerOption(PedagogicalEntity):
            pass

        class TutoringPolicy(PedagogicalEntity):
            pass

        # ---- diagrams: free-body diagrams and sketches of the situation ------
        class Diagram(PedagogicalEntity):
            pass

        class FreeBodyDiagram(Diagram):
            pass

        class SituationSketch(Diagram):
            pass

        class ForceArrow(PedagogicalEntity):
            pass

        class WeightArrow(ForceArrow):
            pass

        class NormalReactionArrow(ForceArrow):
            pass

        class FrictionArrow(ForceArrow):
            pass

        class BrakingForceArrow(FrictionArrow):
            pass

        class TensionArrow(ForceArrow):
            pass

        class AppliedForceArrow(ForceArrow):
            pass

        class DrivingForceArrow(ForceArrow):
            pass

        class ResistiveForceArrow(ForceArrow):
            pass

        class DiagramLabel(PedagogicalEntity):
            pass

        class DiagramLayout(PedagogicalEntity):
            pass

        describe(
            Diagram,
            "Diagram",
            "A drawing generated for a numeric problem from its parameters and offered as a scaffold; viewing it counts as help.",
        )
        describe(
            FreeBodyDiagram,
            "Free-body diagram",
            "Shows one body and every force that acts on it, each as an arrow.",
        )
        describe(
            SituationSketch,
            "Situation sketch",
            "Shows the situation of an energy or power problem (positions, heights, distances and speeds) without forces.",
        )
        describe(
            ForceArrow,
            "Force arrow",
            "An arrow in a free-body diagram that stands for one force acting on the body.",
        )
        describe(WeightArrow, "Weight arrow", "The pull of the Earth on the body, vertically downwards.")
        describe(
            NormalReactionArrow,
            "Normal-reaction arrow",
            "The push of a surface on the body, perpendicular to the surface.",
        )
        describe(
            FrictionArrow,
            "Friction arrow",
            "The force of a surface along itself that opposes sliding, or the tendency to slide.",
        )
        describe(
            BrakingForceArrow,
            "Braking-force arrow",
            "The friction of the road on a braking vehicle, opposing its motion.",
        )
        describe(TensionArrow, "Tension arrow", "The pull of a rope, strap or tow bar on the body.")
        describe(
            AppliedForceArrow,
            "Applied-force arrow",
            "A push or pull by a person or machine in direct contact with the body.",
        )
        describe(
            DrivingForceArrow,
            "Driving-force arrow",
            "The forward force on a vehicle or cyclist produced by its engine or rider.",
        )
        describe(
            ResistiveForceArrow,
            "Resistive-force arrow",
            "Air resistance and the other forces that oppose the motion of a vehicle or cyclist.",
        )
        describe(
            DiagramLabel,
            "Diagram label",
            "A labelled dimension, speed or note, placed in a named slot of the diagram's layout.",
        )
        describe(
            DiagramLayout,
            "Diagram layout",
            "The kind of scene a diagram shows; it tells the renderer where the body, the surface and each label slot go.",
        )
        AllDisjoint([FreeBodyDiagram, SituationSketch])
        AllDisjoint(
            [
                WeightArrow,
                NormalReactionArrow,
                FrictionArrow,
                TensionArrow,
                AppliedForceArrow,
                DrivingForceArrow,
                ResistiveForceArrow,
            ]
        )

        describe(
            LearningResource,
            "Learning resource",
            "Instructional content attached to a knowledge component.",
        )
        describe(Explanation, "Explanation", "The main expository text for a concept.")
        describe(Analogy, "Analogy", "An everyday comparison that makes a concept easier to grasp.")
        describe(WorkedExample, "Worked example", "A fully solved example problem.")
        describe(
            AssessmentItem,
            "Assessment item",
            "A task whose outcome is evidence about mastery of one or more knowledge components.",
        )
        describe(
            NumericProblem,
            "Numeric problem",
            "A parameterised calculation problem. New numerical instances are generated from its parameters each time it is presented.",
        )
        describe(
            ConceptualQuestion,
            "Conceptual question",
            "A multiple-choice question that probes understanding rather than calculation.",
        )
        describe(
            ProblemParameter,
            "Problem parameter",
            "A given quantity in a numeric problem, with the range of values it may take.",
        )
        describe(
            SolutionStep,
            "Solution step",
            "One step of the expert solution path of a numeric problem.",
        )
        describe(
            Hint, "Hint", "Help given on request. Hints are ordered from least to most specific."
        )
        describe(
            PointingHint,
            "Pointing hint",
            "Level 1: directs attention to the relevant feature of the problem.",
        )
        describe(TeachingHint, "Teaching hint", "Level 2: states the principle that applies.")
        describe(
            BottomOutHint,
            "Bottom-out hint",
            "Level 3: shows the substitution, leaving only the arithmetic.",
        )
        describe(
            MalRule,
            "Mal-rule",
            "A model of a specific wrong method. If a learner's answer equals the value a mal-rule predicts, the linked misconception is diagnosed.",
        )
        describe(
            SpecificMalRule,
            "Specific mal-rule",
            "A mal-rule written for one problem as an alternative answer expression.",
        )
        describe(
            GenericMalRule,
            "Generic mal-rule",
            "A mal-rule that applies to any problem: the wrong answer differs from the correct one by a fixed ratio.",
        )
        describe(AnswerOption, "Answer option", "One choice in a conceptual question.")
        describe(
            TutoringPolicy, "Tutoring policy", "The parameters that control the tutor's decisions."
        )

        AllDisjoint(
            [
                LearningResource,
                AssessmentItem,
                ProblemParameter,
                SolutionStep,
                Hint,
                MalRule,
                AnswerOption,
                TutoringPolicy,
                Diagram,
                ForceArrow,
                DiagramLabel,
                DiagramLayout,
            ]
        )
        AllDisjoint([Explanation, Analogy, WorkedExample])
        AllDisjoint([NumericProblem, ConceptualQuestion])
        AllDisjoint([PointingHint, TeachingHint, BottomOutHint])
        AllDisjoint([SpecificMalRule, GenericMalRule])

        # ---- student model ------------------------------------------------
        class Learner(LearnerEntity):
            pass

        class MasteryState(LearnerEntity):
            pass

        describe(
            Learner, "Learner", "A person using the tutor, identified only by a pseudonymous code."
        )
        describe(
            MasteryState,
            "Mastery state",
            "The system's current belief that one learner has mastered one knowledge component (a reified ternary relation).",
        )
        AllDisjoint([Learner, MasteryState])

        # ==================================================================
        # 2. OBJECT PROPERTIES
        # ==================================================================
        # ---- curriculum structure ------------------------------------------
        class hasPrerequisite(ObjectProperty, TransitiveProperty):
            domain = [KnowledgeComponent]
            range = [KnowledgeComponent]

        class hasDirectPrerequisite(hasPrerequisite, AsymmetricProperty, IrreflexiveProperty):
            domain = [KnowledgeComponent]
            range = [KnowledgeComponent]

        class isPrerequisiteOf(ObjectProperty, TransitiveProperty):
            domain = [KnowledgeComponent]
            range = [KnowledgeComponent]
            inverse_property = hasPrerequisite

        class isDirectPrerequisiteOf(isPrerequisiteOf):
            domain = [KnowledgeComponent]
            range = [KnowledgeComponent]
            inverse_property = hasDirectPrerequisite

        class belongsToTopic(ObjectProperty, FunctionalProperty):
            domain = [KnowledgeComponent]
            range = [Topic]

        class hasConcept(ObjectProperty):
            domain = [Topic]
            range = [KnowledgeComponent]
            inverse_property = belongsToTopic

        describe(
            hasPrerequisite,
            "has prerequisite",
            "Transitive: every concept that must be understood first, directly or indirectly. Inferred by the reasoner from hasDirectPrerequisite.",
        )
        describe(
            hasDirectPrerequisite,
            "has direct prerequisite",
            "The concepts that must be mastered immediately before this one. Asserted by the knowledge engineer; forms a directed acyclic graph.",
        )
        describe(
            isPrerequisiteOf,
            "is prerequisite of",
            "Inverse of hasPrerequisite: every concept that builds on this one, directly or indirectly. Inferred by the reasoner.",
        )
        describe(
            isDirectPrerequisiteOf,
            "is direct prerequisite of",
            "Inverse of hasDirectPrerequisite: a concept that builds directly on this one. Inferred by the reasoner.",
        )
        describe(
            belongsToTopic,
            "belongs to topic",
            "The topic under which the concept is taught. Each concept belongs to exactly one topic.",
        )
        describe(
            hasConcept,
            "has concept",
            "Inverse of belongsToTopic: a concept taught under the topic. Inferred by the reasoner.",
        )

        # ---- quantities, units and formulas --------------------------------
        class hasUnit(ObjectProperty):
            domain = [PhysicalQuantity]
            range = [Unit]

        class hasSIUnit(hasUnit, FunctionalProperty):
            domain = [PhysicalQuantity]
            range = [Unit]

        class hasAlternativeUnit(hasUnit):
            domain = [PhysicalQuantity]
            range = [ScaledUnit]

        class isScaledFormOf(ObjectProperty, FunctionalProperty):
            domain = [ScaledUnit]
            range = [Unit]

        class hasConstantUnit(ObjectProperty, FunctionalProperty):
            domain = [PhysicalConstant]
            range = [Unit]

        class isCommonlyConfusedWith(ObjectProperty):
            domain = [PhysicalQuantity]
            range = [PhysicalQuantity]

        class hasFormula(ObjectProperty):
            domain = [KnowledgeComponent]
            range = [Formula]

        class isFormulaFor(ObjectProperty):
            domain = [Formula]
            range = [KnowledgeComponent]
            inverse_property = hasFormula

        class hasKeyFormula(hasFormula, FunctionalProperty):
            domain = [KnowledgeComponent]
            range = [Formula]

        class definesQuantity(ObjectProperty, FunctionalProperty):
            domain = [Formula]
            range = [PhysicalQuantity]

        class involvesQuantity(ObjectProperty):
            domain = [Formula]
            range = [PhysicalQuantity]

        describe(hasUnit, "has unit", "Any unit in which the quantity may be expressed.")
        describe(
            hasSIUnit,
            "has SI unit",
            "The coherent SI unit of the quantity. Answers are checked in this unit.",
        )
        describe(
            hasAlternativeUnit,
            "has alternative unit",
            "A scaled unit that is also accepted for the quantity.",
        )
        describe(
            isScaledFormOf, "is scaled form of", "The SI unit to which a scaled unit converts."
        )
        describe(
            hasConstantUnit,
            "has constant unit",
            "The unit in which the value of the constant is stated.",
        )
        describe(
            isCommonlyConfusedWith,
            "is commonly confused with",
            "Quantities whose units are offered as distractors in the answer box.",
        )
        describe(
            hasFormula,
            "has formula",
            "A relation used with the concept. Its sub-property hasKeyFormula marks the defining one.",
        )
        describe(
            isFormulaFor,
            "is formula for",
            "Inverse of hasFormula: the concept with which the formula is used. Inferred by the reasoner.",
        )
        describe(
            hasKeyFormula,
            "has key formula",
            "The defining relation of the concept; any other formula of the concept is a supporting relation.",
        )
        describe(
            definesQuantity,
            "defines quantity",
            "The quantity on the left-hand side of the formula.",
        )
        describe(
            involvesQuantity,
            "involves quantity",
            "A quantity on the right-hand side of the formula.",
        )

        # ---- learning resources ---------------------------------------------
        class hasLearningResource(ObjectProperty):
            domain = [KnowledgeComponent]
            range = [LearningResource]

        class hasExplanation(hasLearningResource):
            domain = [KnowledgeComponent]
            range = [Explanation]

        class hasAnalogy(hasLearningResource):
            domain = [KnowledgeComponent]
            range = [Analogy]

        class hasWorkedExample(hasLearningResource):
            domain = [KnowledgeComponent]
            range = [WorkedExample]

        describe(

            hasLearningResource,

            "has learning resource",

            "Any teaching resource for the concept; the super-property of hasExplanation, hasAnalogy and hasWorkedExample.",

        )
        describe(
            hasExplanation,
            "has explanation",
            "The written explanation of the concept shown in its lesson.",
        )
        describe(hasAnalogy, "has analogy", "An everyday comparison that introduces the concept.")
        describe(hasWorkedExample, "has worked example", "A worked example that applies the concept.")

        # ---- assessment ------------------------------------------------------
        class assessesConcept(ObjectProperty):
            domain = [AssessmentItem]
            range = [KnowledgeComponent]

        class isAssessedBy(ObjectProperty):
            domain = [KnowledgeComponent]
            range = [AssessmentItem]
            inverse_property = assessesConcept

        class presupposesConcept(ObjectProperty):
            domain = [AssessmentItem]
            range = [KnowledgeComponent]

        class requiresFormula(ObjectProperty):
            domain = [NumericProblem]
            range = [Formula]

        class hasPrincipalFormula(requiresFormula, FunctionalProperty):
            domain = [NumericProblem]
            range = [Formula]

        class usesQuantity(ObjectProperty):
            domain = [NumericProblem]
            range = [PhysicalQuantity]

        class hasTargetQuantity(ObjectProperty, FunctionalProperty):
            domain = [NumericProblem]
            range = [PhysicalQuantity]

        class hasAnswerUnit(ObjectProperty, FunctionalProperty):
            domain = [NumericProblem]
            range = [Unit]

        class hasParameter(ObjectProperty, InverseFunctionalProperty):
            domain = [NumericProblem]
            range = [ProblemParameter]

        class representsQuantity(ObjectProperty, FunctionalProperty):
            domain = [ProblemParameter]
            range = [PhysicalQuantity]

        class hasParameterUnit(ObjectProperty, FunctionalProperty):
            domain = [ProblemParameter]
            range = [Unit]

        class hasSolutionStep(ObjectProperty, InverseFunctionalProperty):
            domain = [NumericProblem]
            range = [SolutionStep]

        class hasHint(ObjectProperty, InverseFunctionalProperty):
            domain = [NumericProblem]
            range = [Hint]

        class hasMalRule(ObjectProperty):
            domain = [NumericProblem]
            range = [SpecificMalRule]

        class hasAnswerOption(ObjectProperty, InverseFunctionalProperty):
            domain = [ConceptualQuestion]
            range = [AnswerOption]

        describe(
            assessesConcept,
            "assesses concept",
            "The knowledge components for which the item provides evidence.",
        )
        describe(
            isAssessedBy,
            "is assessed by",
            "Inverse of assessesConcept: an item that provides evidence about the concept. Inferred by the reasoner.",
        )
        describe(
            presupposesConcept,
            "presupposes concept",
            "Inferred: every prerequisite of the concepts an item assesses (property chain assessesConcept o hasPrerequisite).",
        )
        describe(requiresFormula, "requires formula", "Every formula needed to solve the problem.")
        describe(
            hasPrincipalFormula,
            "has principal formula",
            "The formula that embodies the principle being practised; the others are supporting relations.",
        )
        describe(
            usesQuantity,
            "uses quantity",
            "Inferred: a quantity that appears in a formula the problem requires (property chain requiresFormula o involvesQuantity).",
        )
        describe(
            hasTargetQuantity, "has target quantity", "The quantity the learner must calculate."
        )
        describe(
            hasAnswerUnit, "has answer unit", "The unit in which the model answer is displayed."
        )
        describe(
            hasParameter,
            "has parameter",
            "A given quantity of the problem, whose value is generated for each instance; each parameter belongs to exactly one problem.",
        )
        describe(
            representsQuantity,
            "represents quantity",
            "The physical quantity whose value the parameter gives, such as a mass or a speed.",
        )
        describe(
            hasParameterUnit,
            "has parameter unit",
            "The unit in which the parameter is stated in the question.",
        )
        describe(
            hasSolutionStep,
            "has solution step",
            "A step of the worked solution; each step belongs to exactly one problem.",
        )
        describe(
            hasHint,
            "has hint",
            "A hint offered on request while the problem is attempted; each hint belongs to exactly one problem.",
        )
        describe(
            hasMalRule,
            "has mal-rule",
            "A predicted wrong calculation for the problem: an answer that matches it evidences a misconception.",
        )
        describe(
            hasAnswerOption,
            "has answer option",
            "One choice of the conceptual question; each option belongs to exactly one question.",
        )

        # ---- diagrams ----------------------------------------------------------
        class hasDiagram(ObjectProperty, FunctionalProperty, InverseFunctionalProperty):
            domain = [NumericProblem]
            range = [Diagram]

        class showsForce(ObjectProperty, InverseFunctionalProperty):
            domain = [FreeBodyDiagram]
            range = [ForceArrow]

        class hasDiagramLabel(ObjectProperty, InverseFunctionalProperty):
            domain = [Diagram]
            range = [DiagramLabel]

        class hasLayout(ObjectProperty, FunctionalProperty):
            domain = [Diagram]
            range = [DiagramLayout]

        describe(
            hasDiagram,
            "has diagram",
            "The free-body diagram or sketch of the situation offered with the problem.",
        )
        describe(showsForce, "shows force", "A force that acts on the body, drawn as an arrow.")
        describe(
            hasDiagramLabel,
            "has diagram label",
            "A quantity or note written on the diagram, such as a length, an angle or a speed; each label belongs to exactly one diagram.",
        )
        describe(
            hasLayout,
            "has layout",
            "The kind of scene on which the diagram is drawn, such as a level surface or a slope.",
        )

        # ---- misconceptions --------------------------------------------------
        class evidencesMisconception(ObjectProperty, FunctionalProperty):
            domain = [MalRule | AnswerOption]
            range = [Misconception]

        class concernsConcept(ObjectProperty):
            domain = [Misconception]
            range = [KnowledgeComponent]

        class hasKnownMisconception(ObjectProperty):
            domain = [KnowledgeComponent]
            range = [Misconception]
            inverse_property = concernsConcept

        class mayAffectConcept(ObjectProperty):
            domain = [Misconception]
            range = [KnowledgeComponent]

        class canDiagnose(ObjectProperty):
            domain = [AssessmentItem]
            range = [Misconception]

        class remediatedBy(ObjectProperty):
            domain = [Misconception]
            range = [LearningResource]

        describe(
            evidencesMisconception,
            "evidences misconception",
            "The misconception revealed when a learner gives the answer predicted by this mal-rule or selects this option.",
        )
        describe(
            concernsConcept,
            "concerns concept",
            "A knowledge component in which the misconception is known to occur.",
        )
        describe(
            hasKnownMisconception,
            "has known misconception",
            "Inverse of concernsConcept: a misconception known to occur in the concept. Inferred by the reasoner.",
        )
        describe(
            mayAffectConcept,
            "may affect concept",
            "Inferred by SWRL rule: a misconception about a concept may resurface in the concepts that build directly on it.",
        )
        describe(
            canDiagnose,
            "can diagnose",
            "Inferred: an item can diagnose a misconception if one of its mal-rules or answer options evidences it (property chains).",
        )
        describe(
            remediatedBy,
            "remediated by",
            "The explanation offered to correct the misconception: that of each concept it concerns.",
        )

        # ---- student model ---------------------------------------------------
        class ofLearner(ObjectProperty, FunctionalProperty):
            domain = [MasteryState]
            range = [Learner]

        class aboutConcept(ObjectProperty, FunctionalProperty):
            domain = [MasteryState]
            range = [KnowledgeComponent]

        class hasMastered(ObjectProperty):
            domain = [Learner]
            range = [KnowledgeComponent]

        describe(ofLearner, "of learner", "The learner whose mastery this state records.")
        describe(aboutConcept, "about concept", "The knowledge component whose mastery this state records.")
        describe(
            hasMastered,
            "has mastered",
            "Inferred by SWRL rule from a mastery state whose probability reaches the mastery threshold.",
        )

        # ---- property chains (OWL 2 role-inclusion axioms) ---------------------
        presupposesConcept.property_chain.append(PropertyChain([assessesConcept, hasPrerequisite]))
        usesQuantity.property_chain.append(PropertyChain([requiresFormula, involvesQuantity]))
        canDiagnose.property_chain.append(PropertyChain([hasMalRule, evidencesMisconception]))
        canDiagnose.property_chain.append(PropertyChain([hasAnswerOption, evidencesMisconception]))

        # ==================================================================
        # 3. DATA PROPERTIES
        # ==================================================================
        class hasSymbol(DataProperty, FunctionalProperty):
            domain = [PhysicalQuantity | Unit | PhysicalConstant | ProblemParameter]
            range = [str]

        class hasDefinition(DataProperty, FunctionalProperty):
            domain = [KnowledgeComponent | PhysicalQuantity | Unit | PhysicalConstant]
            range = [str]

        class hasKeyword(DataProperty):
            domain = [KnowledgeComponent]
            range = [str]

        class hasSequenceIndex(DataProperty, FunctionalProperty):
            domain = [KnowledgeComponent | Topic]
            range = [int]

        class hasConversionFactorToSI(DataProperty, FunctionalProperty):
            domain = [ScaledUnit]
            range = [float]

        class hasNumericValue(DataProperty, FunctionalProperty):
            domain = [PhysicalConstant]
            range = [float]

        class hasExpressionText(DataProperty, FunctionalProperty):
            domain = [Formula]
            range = [str]

        class hasLatex(DataProperty, FunctionalProperty):
            domain = [Formula]
            range = [str]

        class hasComputableExpression(DataProperty, FunctionalProperty):
            domain = [Formula]
            range = [str]

        class hasUsageNote(DataProperty, FunctionalProperty):
            domain = [Formula]
            range = [str]

        class hasContentText(DataProperty, FunctionalProperty):
            domain = [LearningResource]
            range = [str]

        class hasStem(DataProperty, FunctionalProperty):
            domain = [AssessmentItem]
            range = [str]

        class hasDifficultyLevel(DataProperty, FunctionalProperty):
            domain = [AssessmentItem]
            range = [difficulty()]

        class hasGuessRate(DataProperty, FunctionalProperty):
            domain = [AssessmentItem]
            range = [probability()]

        class hasAnswerExpression(DataProperty, FunctionalProperty):
            domain = [NumericProblem]
            range = [str]

        class hasMinValue(DataProperty, FunctionalProperty):
            domain = [ProblemParameter]
            range = [float]

        class hasMaxValue(DataProperty, FunctionalProperty):
            domain = [ProblemParameter]
            range = [float]

        class hasStepSize(DataProperty, FunctionalProperty):
            domain = [ProblemParameter]
            range = [float]

        class hasAllowedValue(DataProperty):
            domain = [ProblemParameter]
            range = [float]

        class hasStepOrder(DataProperty, FunctionalProperty):
            domain = [SolutionStep]
            range = [int]

        class hasStepText(DataProperty, FunctionalProperty):
            domain = [SolutionStep]
            range = [str]

        class hasHintText(DataProperty, FunctionalProperty):
            domain = [Hint]
            range = [str]

        class hasMalExpression(DataProperty, FunctionalProperty):
            domain = [SpecificMalRule]
            range = [str]

        class hasRatio(DataProperty, FunctionalProperty):
            domain = [GenericMalRule]
            range = [float]

        class appliesWhenExpressionMentions(DataProperty, FunctionalProperty):
            domain = [GenericMalRule]
            range = [str]

        class hasOptionText(DataProperty, FunctionalProperty):
            domain = [AnswerOption]
            range = [str]

        class hasOptionOrder(DataProperty, FunctionalProperty):
            domain = [AnswerOption]
            range = [int]

        class isCorrectOption(DataProperty, FunctionalProperty):
            domain = [AnswerOption]
            range = [bool]

        class hasFeedbackText(DataProperty, FunctionalProperty):
            domain = [AnswerOption]
            range = [str]

        class hasDescription(DataProperty, FunctionalProperty):
            domain = [Misconception | Topic]
            range = [str]

        class hasRemediationText(DataProperty, FunctionalProperty):
            domain = [Misconception]
            range = [str]

        # student-model parameters (Bayesian Knowledge Tracing)
        class hasPriorKnowledge(DataProperty, FunctionalProperty):
            domain = [KnowledgeComponent]
            range = [probability()]

        class hasLearnRate(DataProperty, FunctionalProperty):
            domain = [KnowledgeComponent]
            range = [probability()]

        class hasSlipRate(DataProperty, FunctionalProperty):
            domain = [KnowledgeComponent]
            range = [probability()]

        class hasMasteryProbability(DataProperty, FunctionalProperty):
            domain = [MasteryState]
            range = [probability()]

        class hasLearnerCode(DataProperty, FunctionalProperty):
            domain = [Learner]
            range = [str]

        # tutoring-policy parameters
        class hasMasteryThreshold(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        class hasReviewThreshold(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        class hasLevel2Threshold(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        class hasLevel3Threshold(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        class hasScaffoldFadeThreshold(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        class hasRemediationTrigger(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [int]

        class hasStruggleTrigger(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [int]

        class hasAnswerTolerance(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        class hasNearMissTolerance(DataProperty, FunctionalProperty):
            domain = [TutoringPolicy]
            range = [probability()]

        describe(

            hasSymbol,

            "has symbol",

            "The symbol of the quantity, unit, constant or parameter, as written in formulas and answers.",

        )
        describe(
            hasDefinition,
            "has definition",
            "A one-sentence definition of the concept, quantity, unit or constant.",
        )
        describe(
            hasKeyword,
            "has keyword",
            "A word or phrase by which learners refer to the concept; used to ground the tutor chat.",
        )
        describe(
            hasSequenceIndex, "has sequence index", "Position in the recommended teaching order."
        )
        describe(
            hasConversionFactorToSI,
            "has conversion factor to SI",
            "Multiply a value in this unit by the factor to obtain the value in the SI unit.",
        )
        describe(hasNumericValue, "has numeric value", "The value of the constant in its unit.")
        describe(hasExpressionText, "has expression text", "The formula as displayed to learners.")
        describe(hasLatex, "has LaTeX", "The formula in LaTeX, used to typeset it.")
        describe(
            hasComputableExpression,
            "has computable expression",
            "The formula in a form the tutor can evaluate.",
        )
        describe(hasUsageNote, "has usage note", "A note on how to apply the formula correctly.")
        describe(
            hasContentText,
            "has content text",
            "The text of the learning resource as shown to the learner.",
        )
        describe(
            hasStem,
            "has stem",
            "The question text. In numeric problems, {x} marks where the value of parameter x is inserted.",
        )
        describe(
            hasDifficultyLevel,
            "has difficulty level",
            "1 = single-step, 2 = requires a conversion or an extra consideration, 3 = multi-step.",
        )
        describe(
            hasGuessRate,
            "has guess rate",
            "P(correct | concept not known) for this item, used by the student model.",
        )
        describe(
            hasAnswerExpression,
            "has answer expression",
            "Expression for the correct answer in SI units, in terms of the parameter symbols.",
        )
        describe(hasMinValue, "has minimum value", "The smallest value the parameter may take.")
        describe(hasMaxValue, "has maximum value", "The largest value the parameter may take.")
        describe(
            hasStepSize,
            "has step size",
            "The interval between the values the parameter may take within its range.",
        )
        describe(
            hasAllowedValue,
            "has allowed value",
            "A value the parameter may take when its values come from a fixed list rather than a range.",
        )
        describe(hasStepOrder, "has step order", "The position of the step in the worked solution.")
        describe(
            hasStepText,
            "has step text",
            "The text of the solution step. {x} marks where the value of parameter x is inserted.",
        )
        describe(hasHintText, "has hint text", "The text of the hint.")
        describe(
            hasMalExpression,
            "has mal-expression",
            "Expression for the wrong answer this mal-rule predicts. raw_x denotes the unconverted value of parameter x.",
        )
        describe(hasRatio, "has ratio", "Ratio of the wrong answer to the correct answer.")
        describe(
            appliesWhenExpressionMentions,
            "applies when expression mentions",
            "Comma-separated symbols: the rule is only tried on problems whose answer expression uses one of them.",
        )
        describe(hasOptionText, "has option text", "The text of the option.")
        describe(
            hasOptionOrder,
            "has option order",
            "The position of the option in the list shown to the learner.",
        )
        describe(isCorrectOption, "is correct option", "True for the correct option of the question.")
        describe(
            hasFeedbackText,
            "has feedback text",
            "The feedback shown when the learner selects this option.",
        )
        describe(hasDescription, "has description", "A short description of the topic or misconception.")
        describe(
            hasRemediationText,
            "has remediation text",
            "A short refutation text shown when the misconception is diagnosed.",
        )
        describe(
            hasPriorKnowledge,
            "has prior knowledge",
            "BKT P(L0): probability the concept is known before any practice.",
        )
        describe(
            hasLearnRate,
            "has learn rate",
            "BKT P(T): probability of learning the concept at each practice opportunity.",
        )
        describe(
            hasSlipRate,
            "has slip rate",
            "BKT P(S): probability of a wrong answer although the concept is known.",
        )
        describe(
            hasMasteryProbability,
            "has mastery probability",
            "BKT P(L): the probability that the learner has mastered the concept, updated after each attempt.",
        )
        describe(
            hasLearnerCode,
            "has learner code",
            "The nickname under which the learner's progress is stored.",
        )
        describe(
            hasMasteryThreshold,
            "has mastery threshold",
            "The mastery probability at or above which a concept counts as mastered (rule R1).",
        )
        describe(
            hasReviewThreshold,
            "has review threshold",
            "Reserved: intended mastery probability below which a prerequisite would be reviewed. Not yet applied by the tutor.",
        )
        describe(
            hasLevel2Threshold,
            "has level-2 threshold",
            "The mastery probability from which level-2 problems are selected for a concept.",
        )
        describe(
            hasLevel3Threshold,
            "has level-3 threshold",
            "The mastery probability from which level-3 problems are selected for a concept.",
        )
        describe(
            hasScaffoldFadeThreshold,
            "has scaffold-fade threshold",
            "The mastery probability below which the 'choose the principle' step is shown.",
        )
        describe(
            hasRemediationTrigger,
            "has remediation trigger",
            "The number of times one misconception must be diagnosed before remediation is offered.",
        )
        describe(
            hasStruggleTrigger,
            "has struggle trigger",
            "The number of consecutive failures on a concept that triggers a review of its prerequisites.",
        )
        describe(
            hasAnswerTolerance,
            "has answer tolerance",
            "The relative error within which a numerical answer is marked correct, e.g. 0.01 for 1 %.",
        )
        describe(
            hasNearMissTolerance,
            "has near-miss tolerance",
            "The relative error within which a wrong numerical answer is reported as close, with a prompt to check the rounding.",
        )

        # diagrams: what the renderer needs to draw a free-body diagram or a sketch
        class depictsBody(DataProperty, FunctionalProperty):
            domain = [Diagram]
            range = [str]

        class hasSurfaceAngleExpression(DataProperty, FunctionalProperty):
            domain = [Diagram]
            range = [str]

        class hasDirectionExpression(DataProperty, FunctionalProperty):
            domain = [ForceArrow]
            range = [str]

        class isMeasuredFromSurface(DataProperty, FunctionalProperty):
            domain = [ForceArrow]
            range = [bool]

        class isDrawnTowardsBody(DataProperty, FunctionalProperty):
            domain = [ForceArrow]
            range = [bool]

        class hasMagnitudeExpression(DataProperty, FunctionalProperty):
            domain = [ForceArrow]
            range = [str]

        class hasAngleMarkerText(DataProperty, FunctionalProperty):
            domain = [ForceArrow]
            range = [str]

        class hasLabelText(DataProperty, FunctionalProperty):
            domain = [ForceArrow | DiagramLabel]
            range = [str]

        class hasLabelSlot(DataProperty, FunctionalProperty):
            domain = [DiagramLabel]
            range = [str]

        describe(depictsBody, "depicts body", "The name of the body drawn, e.g. 'sledge'.")
        describe(
            hasSurfaceAngleExpression,
            "has surface angle expression",
            "The angle of an inclined surface to the horizontal, in degrees, as an expression in the problem's parameters.",
        )
        describe(
            hasDirectionExpression,
            "has direction expression",
            "The direction of the force in degrees, anticlockwise from the horizontal pointing forwards (or from the slope pointing uphill), as an expression in the problem's parameters.",
        )
        describe(
            isMeasuredFromSurface,
            "is measured from surface",
            "True if the direction is measured from the inclined surface rather than from the horizontal.",
        )
        describe(
            isDrawnTowardsBody,
            "is drawn towards body",
            "True for a push: the arrow ends at the body instead of starting from it.",
        )
        describe(
            hasMagnitudeExpression,
            "has magnitude expression",
            "The size of the force as an SI expression. Arrows are drawn roughly to scale only when every force in the diagram has one.",
        )
        describe(
            hasAngleMarkerText,
            "has angle marker text",
            "The text of the angle marked between the force and its reference line.",
        )
        describe(hasLabelText, "has label text", "The text drawn with an arrow or in a label slot.")
        describe(hasLabelSlot, "has label slot", "The place in the layout where the label is drawn.")

        # ==================================================================
        # 4. RESTRICTIONS (necessary conditions written as subclass axioms)
        # ==================================================================
        # Note: cardinality restrictions use the plain datatype (float, int).  The tighter bounds
        # (a probability lies in [0, 1], a difficulty level in 1..3) are declared once, on the
        # property ranges above.  A qualified cardinality over a *constrained* datatype is written
        # by Owlready2 with owl:onClass instead of owl:onDataRange, which the OWL API (and
        # therefore Protege) cannot parse.
        KnowledgeComponent.is_a += [
            belongsToTopic.exactly(1, Topic),
            hasFormula.some(Formula),
            hasExplanation.some(Explanation),
            hasSequenceIndex.exactly(1, int),
            hasPriorKnowledge.exactly(1, float),
            hasLearnRate.exactly(1, float),
            hasSlipRate.exactly(1, float),
        ]
        PhysicalQuantity.is_a += [hasSIUnit.exactly(1, Unit), hasSymbol.exactly(1, str)]
        ScaledUnit.is_a += [
            isScaledFormOf.exactly(1, Unit),
            hasConversionFactorToSI.exactly(1, float),
        ]
        Formula.is_a += [
            definesQuantity.exactly(1, PhysicalQuantity),
            involvesQuantity.some(PhysicalQuantity),
            hasComputableExpression.exactly(1, str),
        ]
        Misconception.is_a += [
            concernsConcept.some(KnowledgeComponent),
            hasRemediationText.exactly(1, str),
        ]
        LearningResource.is_a += [hasContentText.exactly(1, str)]
        AssessmentItem.is_a += [
            assessesConcept.some(KnowledgeComponent),
            hasStem.exactly(1, str),
            hasDifficultyLevel.exactly(1, int),
            hasGuessRate.exactly(1, float),
        ]
        NumericProblem.is_a += [
            hasParameter.some(ProblemParameter),
            hasAnswerExpression.exactly(1, str),
            hasAnswerUnit.exactly(1, Unit),
            hasTargetQuantity.exactly(1, PhysicalQuantity),
            requiresFormula.some(Formula),
            hasSolutionStep.min(3, SolutionStep),
            hasHint.some(PointingHint),
            hasHint.some(TeachingHint),
            hasHint.some(BottomOutHint),
        ]
        ConceptualQuestion.is_a += [
            hasAnswerOption.min(3, AnswerOption),
            hasAnswerOption.some(AnswerOption & isCorrectOption.value(True)),
        ]
        ProblemParameter.is_a += [
            representsQuantity.exactly(1, PhysicalQuantity),
            hasParameterUnit.exactly(1, Unit),
            hasSymbol.exactly(1, str),
        ]
        SolutionStep.is_a += [hasStepOrder.exactly(1, int), hasStepText.exactly(1, str)]
        Hint.is_a += [hasHintText.exactly(1, str)]
        MalRule.is_a += [evidencesMisconception.exactly(1, Misconception)]
        SpecificMalRule.is_a += [hasMalExpression.exactly(1, str)]
        GenericMalRule.is_a += [hasRatio.exactly(1, float)]
        AnswerOption.is_a += [hasOptionText.exactly(1, str), isCorrectOption.exactly(1, bool)]
        MasteryState.is_a += [
            ofLearner.exactly(1, Learner),
            aboutConcept.exactly(1, KnowledgeComponent),
            hasMasteryProbability.exactly(1, float),
        ]
        Diagram.is_a += [hasLayout.exactly(1, DiagramLayout), depictsBody.exactly(1, str)]
        FreeBodyDiagram.is_a += [showsForce.some(WeightArrow)]  # every body here has weight
        ForceArrow.is_a += [
            hasDirectionExpression.exactly(1, str),
            hasLabelText.exactly(1, str),
            isMeasuredFromSurface.exactly(1, bool),
            isDrawnTowardsBody.exactly(1, bool),
        ]
        DiagramLabel.is_a += [hasLabelSlot.exactly(1, str), hasLabelText.exactly(1, str)]

        # ==================================================================
        # 5. DEFINED CLASSES (necessary and sufficient: classified by the reasoner)
        # ==================================================================
        class EnergyQuantity(PhysicalQuantity):
            # Defined through the class EnergyUnit rather than the nominal {joule}: an earlier version used
            # hasSIUnit value joule, and that single nominal made HermiT take minutes instead of seconds.
            equivalent_to = [PhysicalQuantity & hasSIUnit.some(EnergyUnit)]

        class IntroductoryProblem(AssessmentItem):
            equivalent_to = [AssessmentItem & hasDifficultyLevel.value(1)]

        class IntermediateProblem(AssessmentItem):
            equivalent_to = [AssessmentItem & hasDifficultyLevel.value(2)]

        class ChallengeProblem(AssessmentItem):
            equivalent_to = [AssessmentItem & hasDifficultyLevel.value(3)]

        class MultiConceptItem(AssessmentItem):
            equivalent_to = [AssessmentItem & assessesConcept.min(2, KnowledgeComponent)]

        class DiagnosticItem(AssessmentItem):
            equivalent_to = [AssessmentItem & canDiagnose.some(Misconception)]

        class UnitConversionProblem(NumericProblem):
            equivalent_to = [
                NumericProblem
                & hasParameter.some(ProblemParameter & hasParameterUnit.some(ScaledUnit))
            ]

        class MasteredState(MasteryState):
            equivalent_to = [
                MasteryState
                & hasMasteryProbability.some(
                    ConstrainedDatatype(
                        float, min_inclusive=PED.TUTORING_POLICY["mastery_threshold"]
                    )
                )
            ]

        class FrictionProblem(NumericProblem):
            equivalent_to = [NumericProblem & hasDiagram.some(showsForce.some(FrictionArrow))]

        class InclinedPlaneProblem(NumericProblem):
            equivalent_to = [NumericProblem & hasDiagram.some(hasSurfaceAngleExpression.some(str))]

        describe(
            EnergyQuantity,
            "Energy quantity",
            "Defined class: any quantity whose SI unit is an energy unit. The reasoner classifies work together with the energy stores, showing that work is an energy transfer.",
        )
        describe(IntroductoryProblem, "Introductory problem", "Defined class: difficulty level 1.")
        describe(IntermediateProblem, "Intermediate problem", "Defined class: difficulty level 2.")
        describe(ChallengeProblem, "Challenge problem", "Defined class: difficulty level 3.")
        describe(
            MultiConceptItem,
            "Multi-concept item",
            "Defined class: an item that assesses at least two knowledge components.",
        )
        describe(
            DiagnosticItem,
            "Diagnostic item",
            "Defined class: an item that can diagnose at least one misconception.",
        )
        describe(
            UnitConversionProblem,
            "Unit-conversion problem",
            "Defined class: a numeric problem with at least one parameter stated in a scaled unit.",
        )
        describe(
            MasteredState,
            "Mastered state",
            "Defined class: a mastery state whose probability is at or above the mastery threshold.",
        )
        describe(
            FrictionProblem,
            "Friction problem",
            "Defined class: a numeric problem whose free-body diagram shows a friction force (braking included).",
        )
        describe(
            InclinedPlaneProblem,
            "Inclined-plane problem",
            "Defined class: a numeric problem whose diagram shows an inclined surface.",
        )

        # ==================================================================
        # 6. SWRL RULES
        # ==================================================================
        rule_mastery = Imp()
        rule_mastery.set_as_rule(
            "MasteredState(?s), ofLearner(?s, ?l), aboutConcept(?s, ?c) -> hasMastered(?l, ?c)"
        )
        rule_mastery.label = [
            "R1: a learner has mastered a concept when the corresponding mastery state is a MasteredState"
        ]
        rule_spread = Imp()
        rule_spread.set_as_rule(
            "Misconception(?m), concernsConcept(?m, ?c), isDirectPrerequisiteOf(?c, ?d) "
            "-> mayAffectConcept(?m, ?d)"
        )
        rule_spread.label = [
            "R2: a misconception about a concept may affect the concepts that build directly on it"
        ]

        # ==================================================================
        # 7. INDIVIDUALS (generated from the reviewed content modules)
        # ==================================================================
        # ---- units -----------------------------------------------------------
        unit = {}
        kind_class = {"base": SIBaseUnit, "derived": SIDerivedUnit, "scaled": ScaledUnit}
        for u in D.UNITS:
            ind = kind_class[u["kind"]](u["id"])
            ind.label = [u["label"]]
            ind.hasSymbol = u["symbol"]
            if u.get("definition"):
                ind.hasDefinition = u["definition"]
            unit[u["id"]] = ind
        for u in D.UNITS:
            if u["kind"] == "scaled":
                unit[u["id"]].isScaledFormOf = unit[u["of"]]
                unit[u["id"]].hasConversionFactorToSI = float(u["factor"])
            if u["id"] == "joule" or u.get("of") == "joule":
                unit[u["id"]].is_a.append(EnergyUnit)

        # ---- constants -------------------------------------------------------
        for c in D.CONSTANTS:
            ind = PhysicalConstant(c["id"])
            ind.label = [c["label"]]
            ind.hasSymbol = c["symbol"]
            ind.hasNumericValue = float(c["value"])
            ind.hasConstantUnit = unit[c["unit"]]
            ind.hasDefinition = c["definition"]

        # ---- quantities ------------------------------------------------------
        quantity = {}
        for q in D.QUANTITIES:
            nature = ScalarQuantity if q["nature"] == "scalar" else VectorQuantity
            origin = BaseQuantity if q["origin"] == "base" else DerivedQuantity
            ind = nature(q["id"])
            ind.is_a.append(origin)
            ind.label = [_split_camel(q["id"])]
            ind.hasSymbol = q["symbol"]
            ind.hasDefinition = q["definition"]
            ind.hasSIUnit = unit[q["si"]]
            ind.hasAlternativeUnit = [unit[a] for a in q["alt"]]
            quantity[q["id"]] = ind
        for a, b in D.CONFUSABLE:
            quantity[a].isCommonlyConfusedWith.append(quantity[b])

        # ---- topics ----------------------------------------------------------
        topic = {}
        for t in D.TOPICS:
            ind = Topic(t["id"])
            ind.label = [t["label"]]
            ind.hasDescription = t["description"]
            ind.hasSequenceIndex = t["order"]
            topic[t["id"]] = ind

        # ---- formulas --------------------------------------------------------
        formula = {}
        formula_class = {
            "DefiningEquation": DefiningEquation,
            "DerivedRelation": DerivedRelation,
            "PhysicalPrinciple": PhysicalPrinciple,
        }
        for f in D.FORMULAS:
            ind = formula_class[f["kind"]](f["id"])
            ind.label = [f["text"]]
            ind.hasExpressionText = f["text"]
            ind.hasLatex = f["latex"]
            ind.hasComputableExpression = f["expr"]
            ind.hasUsageNote = f["note"]
            ind.definesQuantity = quantity[f["defines"]]
            ind.involvesQuantity = [quantity[x] for x in f["involves"]]
            formula[f["id"]] = ind

        # ---- knowledge components and their learning resources ----------------
        kc = {}
        for c in D.CONCEPTS:
            cls = CoreConcept if c["tier"] == "core" else ExtensionConcept
            ind = cls("KC_" + c["id"])
            ind.label = [c["label"]]
            ind.hasDefinition = c["definition"]
            ind.hasSequenceIndex = c["seq"]
            ind.hasKeyword = list(c["keywords"])
            ind.belongsToTopic = topic[c["topic"]]
            ind.hasFormula = [formula[f] for f in c["formulas"]]
            # an RDF graph is unordered, so the first (key) formula of a concept is recorded explicitly
            ind.hasKeyFormula = formula[c["formulas"][0]]
            ind.hasPriorKnowledge = c["bkt"]["L0"]
            ind.hasLearnRate = c["bkt"]["T"]
            ind.hasSlipRate = c["bkt"]["S"]
            exp = Explanation("Explanation_" + c["id"])
            exp.label = ["Explanation: " + c["label"]]
            exp.hasContentText = c["explanation"]
            ana = Analogy("Analogy_" + c["id"])
            ana.label = ["Analogy: " + c["label"]]
            ana.hasContentText = c["analogy"]
            wex = WorkedExample("Example_" + c["id"])
            wex.label = ["Worked example: " + c["label"]]
            wex.hasContentText = c["example"].replace("|", "\n")
            ind.hasExplanation = [exp]
            ind.hasAnalogy = [ana]
            ind.hasWorkedExample = [wex]
            kc[c["id"]] = ind
        for c in D.CONCEPTS:  # second pass: the prerequisite graph
            kc[c["id"]].hasDirectPrerequisite = [kc[p] for p in c["prereq"]]

        # ---- misconceptions --------------------------------------------------
        misc = {}
        misc_class = {
            "Conceptual": ConceptualMisconception,
            "Procedural": ProceduralError,
            "Unit": UnitError,
        }
        for m in PED.MISCONCEPTIONS:
            ind = misc_class[m["kind"]]("MC_" + m["id"])
            ind.label = [m["label"]]
            ind.hasDescription = m["description"]
            ind.hasRemediationText = m["remediation"]
            ind.concernsConcept = [kc[k] for k in m["concerns"]]
            ind.remediatedBy = [kc[k].hasExplanation[0] for k in m["concerns"]]
            misc[m["id"]] = ind
        for g in PED.GENERIC_MALRULES:
            ind = GenericMalRule(g["id"])
            ind.label = [f"answer is {g['ratio']:g} x the correct value"]
            ind.hasRatio = float(g["ratio"])
            ind.evidencesMisconception = misc[g["misconception"]]
            if g["needs"]:
                ind.appliesWhenExpressionMentions = g["needs"]

        # ---- numeric problems --------------------------------------------------
        for t in PED.TEMPLATES:
            item = NumericProblem(t["id"])
            item.label = [f"{t['id']}: {kc[t['kc']].label[0]} (level {t['level']})"]
            item.hasStem = t["stem"]
            item.hasDifficultyLevel = t["level"]
            item.hasGuessRate = PED.TUTORING_POLICY["numeric_guess"]
            item.hasAnswerExpression = t["answer"]
            item.assessesConcept = [kc[t["kc"]]] + [kc[k] for k in t.get("also", [])]
            item.requiresFormula = [formula[f] for f in t["formulas"]]
            item.hasPrincipalFormula = formula[t["formulas"][0]]
            item.hasTargetQuantity = quantity[t["target"]]
            item.hasAnswerUnit = unit[t["unit"]]
            for p in t["params"]:
                par = ProblemParameter(f"{t['id']}_param_{p['symbol']}")
                par.label = [f"{p['symbol']} in {t['id']}"]
                par.hasSymbol = p["symbol"]
                par.representsQuantity = quantity[p["quantity"]]
                par.hasParameterUnit = unit[p["unit"]]
                if p["choices"]:
                    par.hasAllowedValue = [float(v) for v in p["choices"]]
                else:
                    par.hasMinValue = float(p["lo"])
                    par.hasMaxValue = float(p["hi"])
                    par.hasStepSize = float(p["step"])
                item.hasParameter.append(par)
            for n, text in enumerate(t["steps"], start=1):
                step = SolutionStep(f"{t['id']}_step_{n}")
                step.label = [f"step {n} of {t['id']}"]
                step.hasStepOrder = n
                step.hasStepText = text
                item.hasSolutionStep.append(step)
            hint_texts = [
                (PointingHint, t["hints"][0]),
                (TeachingHint, t["hints"][1]),
                (BottomOutHint, t["steps"][-2]),
            ]  # the substitution step is the bottom-out hint
            for n, (cls, text) in enumerate(hint_texts, start=1):
                h = cls(f"{t['id']}_hint_{n}")
                h.label = [f"hint {n} of {t['id']}"]
                h.hasHintText = text
                item.hasHint.append(h)
            for n, (expr, m_id) in enumerate(t["malrules"], start=1):
                r = SpecificMalRule(f"{t['id']}_mal_{n}")
                r.label = [f"{t['id']}: {expr}"]
                r.hasMalExpression = expr
                r.evidencesMisconception = misc[m_id]
                item.hasMalRule.append(r)

        # ---- diagrams of the numeric problems -------------------------------------
        layout = {}
        for lay in PED.LAYOUTS:
            layout[lay["id"]] = DiagramLayout(lay["id"])
            describe(layout[lay["id"]], lay["label"], lay["description"])
        arrow_class = {c.name: c for c in ForceArrow.descendants()}
        for tid, d in PED.DIAGRAMS.items():
            kind = FreeBodyDiagram if d["kind"] == "FreeBodyDiagram" else SituationSketch
            diagram = kind(f"{tid}_diagram")
            diagram.label = [f"diagram of {tid}"]
            diagram.depictsBody = d["body"]
            diagram.hasLayout = layout[d["layout"]]
            if d["slope"]:
                diagram.hasSurfaceAngleExpression = d["slope"]
            for n, a in enumerate(d["forces"], start=1):
                arrow = arrow_class[a["kind"]](f"{tid}_force_{n}")
                arrow.label = [f"{arrow_class[a['kind']].label[0].lower()} in {tid}"]
                arrow.hasDirectionExpression = a["direction"]
                arrow.hasLabelText = a["label"]
                arrow.isMeasuredFromSurface = a["surface"]
                arrow.isDrawnTowardsBody = a["push"]
                if a["magnitude"]:
                    arrow.hasMagnitudeExpression = a["magnitude"]
                if a["angle"]:
                    arrow.hasAngleMarkerText = a["angle"]
                diagram.showsForce.append(arrow)
            for n, (slot, text) in enumerate(d["labels"], start=1):
                lab = DiagramLabel(f"{tid}_label_{n}")
                lab.label = [f"{slot} label of {tid}"]
                lab.hasLabelSlot = slot
                lab.hasLabelText = text
                diagram.hasDiagramLabel.append(lab)
            onto[tid].hasDiagram = diagram

        # ---- conceptual questions ----------------------------------------------
        for q in PED.CONCEPT_QUESTIONS:
            item = ConceptualQuestion(q["id"])
            item.label = [f"{q['id']}: {kc[q['kc']].label[0]} (conceptual)"]
            item.hasStem = q["stem"]
            item.hasDifficultyLevel = 1
            item.hasGuessRate = round(1.0 / len(q["options"]), 4)
            item.assessesConcept = [kc[q["kc"]]]
            for n, (text, correct, m_id, feedback) in enumerate(q["options"], start=1):
                o = AnswerOption(f"{q['id']}_opt_{'ABCDEF'[n - 1]}")
                o.label = [f"option {'ABCDEF'[n - 1]} of {q['id']}"]
                o.hasOptionText = text
                o.hasOptionOrder = n
                o.isCorrectOption = bool(correct)
                o.hasFeedbackText = feedback
                if m_id:
                    o.evidencesMisconception = misc[m_id]
                item.hasAnswerOption.append(o)

        # ---- tutoring policy ---------------------------------------------------
        pol = PED.TUTORING_POLICY
        policy = TutoringPolicy(pol["id"])
        policy.label = ["Default tutoring policy"]
        policy.hasMasteryThreshold = pol["mastery_threshold"]
        policy.hasReviewThreshold = pol["review_threshold"]
        policy.hasLevel2Threshold = pol["level2_threshold"]
        policy.hasLevel3Threshold = pol["level3_threshold"]
        policy.hasScaffoldFadeThreshold = pol["scaffold_fade_threshold"]
        policy.hasRemediationTrigger = pol["remediation_trigger"]
        policy.hasStruggleTrigger = pol["struggle_trigger"]
        policy.hasAnswerTolerance = pol["answer_tolerance"]
        policy.hasNearMissTolerance = pol["near_miss_tolerance"]

        # ---- a demonstration learner (lets the SWRL rule be seen firing in Protege) ----
        demo = Learner("DemoLearner")
        demo.label = ["Demonstration learner"]
        demo.hasLearnerCode = "demo"
        for cid, p in [
            ("ForceComponents", 0.97),
            ("KineticEnergy", 0.96),
            ("WorkByConstantForce", 0.62),
        ]:
            s = MasteryState(f"DemoLearner_state_{cid}")
            s.label = [f"Demo learner's mastery of {kc[cid].label[0]}"]
            s.ofLearner = demo
            s.aboutConcept = kc[cid]
            s.hasMasteryProbability = p

        # ---- unique-name assumptions (OWL does not assume them) -------------------
        for group in (unit, quantity, topic, formula, kc, misc, layout):
            AllDifferent(list(group.values()))

    # ---- ontology annotations ------------------------------------------------------
    onto.metadata.label.append("JouleTutor: Work, Energy and Power tutoring ontology")
    onto.metadata.comment.append(
        "Domain, tutoring and student-model knowledge for an intelligent tutoring system that teaches work, energy "
        "and power in introductory mechanics. The class hierarchy mirrors the classic ITS architecture: DomainEntity "
        "(domain model), PedagogicalEntity (tutoring model) and LearnerEntity (student model)."
    )
    onto.metadata.versionInfo.append(VERSION)

    onto.save(file=str(out_file), format="rdfxml")
    _check_lexical_forms(out_file)
    return out_file


def _split_camel(name: str) -> str:
    """'KineticEnergy' -> 'Kinetic energy' for readable labels."""
    out = []
    for ch in name:
        if ch.isupper() and out:
            out.append(" ")
        out.append(ch)
    text = "".join(out)
    return text[0] + text[1:].lower()


def _check_lexical_forms(path: Path) -> None:
    """Guard: xsd:decimal literals must not use exponent notation (invalid lexical form)."""
    import re

    bad = re.findall(r'XMLSchema#decimal">([^<]*[eE][^<]*)<', path.read_text(encoding="utf-8"))
    if bad:
        raise ValueError(f"exponent notation in xsd:decimal literals: {bad[:5]}")


if __name__ == "__main__":
    out = build()
    print(f"Ontology written to {out} ({out.stat().st_size / 1024:.0f} kB)")
