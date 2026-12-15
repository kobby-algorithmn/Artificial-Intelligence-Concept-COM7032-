"""Competency questions: what the ontology must be able to answer, each with its SPARQL query.

They are used three ways: as the requirements specification of the ontology, as
executable tests (tests/test_ontology.py) and as live demonstrations on the
'Ontology explorer' page of the application.
"""

from __future__ import annotations

COMPETENCY_QUESTIONS = [
    dict(
        id="CQ1",
        question="Which concepts must be understood, directly or indirectly, before rotational power?",
        uses="transitive property hasPrerequisite (inferred closure)",
        sparql="""SELECT DISTINCT ?prerequisite WHERE {
  { :KC_RotationalPower :hasPrerequisite ?prerequisite }
  UNION { :KC_RotationalPower :hasDirectPrerequisite ?prerequisite }
} ORDER BY ?prerequisite""",
    ),
    dict(
        id="CQ2",
        question="Which formula defines power from work, and which quantities does it involve?",
        uses="definesQuantity, involvesQuantity",
        sparql="""SELECT ?formula ?text ?quantity WHERE {
  ?formula :definesQuantity :Power . ?formula :hasExpressionText ?text .
  ?formula :involvesQuantity ?quantity . ?formula :involvesQuantity :Work
} ORDER BY ?quantity""",
    ),
    dict(
        id="CQ3",
        question="What is the SI unit of work, and which other units convert to it?",
        uses="hasSIUnit, isScaledFormOf, hasConversionFactorToSI",
        sparql="""SELECT ?unit ?symbol ?factor WHERE {
  :Work :hasSIUnit ?si . ?unit :isScaledFormOf ?si .
  ?unit :hasSymbol ?symbol . ?unit :hasConversionFactorToSI ?factor
} ORDER BY ?factor""",
    ),
    dict(
        id="CQ4",
        question="Which challenge-level problems assess the work-energy theorem?",
        uses="defined class ChallengeProblem (classified by the reasoner)",
        sparql="""SELECT ?item WHERE {
  ?item rdf:type :ChallengeProblem . ?item :assessesConcept :KC_WorkEnergyTheorem
} ORDER BY ?item""",
    ),
    dict(
        id="CQ5",
        question="Which misconceptions are known for kinetic energy, and what kind is each?",
        uses="concernsConcept, subclasses of Misconception",
        sparql="""SELECT ?misconception ?kind WHERE {
  ?misconception :concernsConcept :KC_KineticEnergy .
  ?misconception rdf:type ?kind . ?kind rdfs:subClassOf :Misconception
} ORDER BY ?misconception""",
    ),
    dict(
        id="CQ6",
        question="Which assessment items can diagnose the belief that kinetic energy is proportional to speed?",
        uses="canDiagnose (inferred by property chain)",
        sparql="""SELECT ?item WHERE { ?item :canDiagnose :MC_LinearSpeedEnergy } ORDER BY ?item""",
    ),
    dict(
        id="CQ7",
        question="What hints, from least to most specific, are available for problem WCF_2?",
        uses="hasHint, subclasses of Hint",
        sparql="""SELECT ?level ?text WHERE {
  :WCF_2 :hasHint ?hint . ?hint rdf:type ?level . ?level rdfs:subClassOf :Hint . ?hint :hasHintText ?text .
  BIND(IF(?level = :PointingHint, 1, IF(?level = :TeachingHint, 2, 3)) AS ?specificity)
} ORDER BY ?specificity""",
    ),
    dict(
        id="CQ8",
        question="Which concepts is the demonstration learner ready to study next?",
        uses="hasMastered (inferred by SWRL rule R1) with negation as failure",
        sparql="""SELECT ?concept WHERE {
  ?concept :belongsToTopic ?topic . ?concept :hasSequenceIndex ?n .
  FILTER NOT EXISTS { :DemoLearner :hasMastered ?concept }
  FILTER NOT EXISTS { ?concept :hasDirectPrerequisite ?p . FILTER NOT EXISTS { :DemoLearner :hasMastered ?p } }
} ORDER BY ?n""",
    ),
    dict(
        id="CQ9",
        question="Which physical quantities are forms of energy (share the joule)?",
        uses="defined class EnergyQuantity (classified by the reasoner)",
        sparql="""SELECT ?quantity WHERE { ?quantity rdf:type :EnergyQuantity } ORDER BY ?quantity""",
    ),
    dict(
        id="CQ10",
        question="Which earlier concepts does problem COE_4 presuppose?",
        uses="presupposesConcept (inferred by property chain over the prerequisite closure)",
        sparql="""SELECT ?concept WHERE { :COE_4 :presupposesConcept ?concept } ORDER BY ?concept""",
    ),
    dict(
        id="CQ11",
        question="Which learning resources exist for conservation of mechanical energy?",
        uses="hasLearningResource and its sub-properties",
        sparql="""SELECT ?resource ?kind WHERE {
  { :KC_ConservationOfMechanicalEnergy :hasExplanation ?resource } UNION
  { :KC_ConservationOfMechanicalEnergy :hasAnalogy ?resource } UNION
  { :KC_ConservationOfMechanicalEnergy :hasWorkedExample ?resource }
  ?resource rdf:type ?kind . ?kind rdfs:subClassOf :LearningResource
} ORDER BY ?kind""",
    ),
    dict(
        id="CQ12",
        question="What student-model parameters does the tutor assume for the work-energy theorem?",
        uses="data properties hasPriorKnowledge, hasLearnRate, hasSlipRate",
        sparql="""SELECT ?prior ?learn ?slip WHERE {
  :KC_WorkEnergyTheorem :hasPriorKnowledge ?prior . :KC_WorkEnergyTheorem :hasLearnRate ?learn .
  :KC_WorkEnergyTheorem :hasSlipRate ?slip }""",
    ),
    dict(
        id="CQ13",
        question="Which misconceptions from earlier concepts may resurface in work done against gravity?",
        uses="mayAffectConcept (inferred by SWRL rule R2)",
        sparql="""SELECT ?misconception WHERE { ?misconception :mayAffectConcept :KC_WorkAgainstGravity } ORDER BY ?misconception""",
    ),
    dict(
        id="CQ14",
        question="Which problems require a unit conversion before substitution?",
        uses="defined class UnitConversionProblem (classified by the reasoner)",
        sparql="""SELECT ?item WHERE { ?item rdf:type :UnitConversionProblem } ORDER BY ?item""",
    ),
]
