# Real measurements taken during development (cloud container: 2 vCPU, 7 GB RAM, OpenJDK 21, Owlready2 0.51 / bundled HermiT)

## Reasoner performance: nominal vs class-based definition of EnergyQuantity (11 Nov 2026)
- v0 ontology (EnergyQuantity == PhysicalQuantity and hasSIUnit value joule  -> nominal {joule}):
  843 individuals, 7,792 asserted triples; HermiT classify + realise + property values: 528.6 s (single run).
  Classification/realisation only (no property values): did not finish within 280 s (terminated).
- Ablation (in-memory removal of axioms, classification/realisation only):
  remove nominal definition only: 5.32 s; + remove InverseFunctional: 5.29 s; + remove all cardinality restrictions: 4.32 s
  => the nominal is the bottleneck; inverse-functionality and cardinalities cost ~1 s in total.
- With property values after removing the nominal: 6.43 s.
- v1 ontology (EnergyQuantity == PhysicalQuantity and hasSIUnit some EnergyUnit; no nominals):
  843 individuals, 7,800 asserted triples -> 8,486 after reasoning (686 inferred triples); HermiT full: 6.15 s. Same inferences.
- Pellet 2.3.1 (bundled with Owlready2) failed to load the ontology (Jena loader exception) -> HermiT used throughout.

## Reasoner performance after adding free-body diagrams and sketches (29 Nov 2026)
- v2 ontology (34 diagrams, 62 force arrows, 62 diagram labels, 11 layouts; 1,011 individuals, 9,234 asserted triples
  -> 693 inferred): HermiT full reasoning 9.30 s, mean of 5 runs (`evaluation/results/results.json`, performance section).
- Ablation (in-memory, full reasoning, single runs): as built 9.80 s; without the union domain of hasLabelText 9.63 s;
  without the inverse-functional characteristic of hasDiagram, showsForce and hasDiagramLabel 8.78 s;
  without the diagram individuals 6.59 s
  => the extra time comes from the additional individuals and their assertions, not from a single construct.

## Evaluation sections re-run after adding the diagrams (29 Nov 2026)
- `python evaluation/run_evaluation.py --only simulation,item_bank,chat` on the final ontology: the `simulation`,
  `item_bank` and `chat` sections of `results.json` and the files `simulation_runs.csv` and `predictions.csv` are
  identical to those computed before the diagrams were added (compared field by field and byte for byte; only
  `meta.generated` and `meta.duration_s` changed). The simulated learners never request hints or open diagrams.

## Protégé 5.6.9 check repeated after adding the diagrams (29 Nov 2026, author's Windows computer)
- Same set-up as on 25 Nov (Java 11.0.25, HermiT 1.4.3.456, OWL API 4.5.29). Loaded in 2,547 ms (25 Nov: 1,653 ms).
- Metrics pane: 8,310 axioms (5,812 logical), 71 classes including owl:Thing, 49 object and 54 data properties,
  1,011 individuals; 125 SubClassOf, 10 EquivalentClasses, 16 DisjointClasses: the OWL API counts in `results.json`.
- HermiT (Reasoner > Start reasoner): "Ontologies processed in 34357 ms by HermiT" (25 Nov, before the diagrams: 21258 ms).
- DL query `FrictionProblem` (Instances): COE_4, FC_3, WAF_1, WAF_2, WAF_3, WCF_3, WET_3, WET_4 (8), as with Owlready2.
- Log: `evaluation/results/protege_5.6.9_session_2026-11-29.log`, the verbatim lines of 29 Nov from Protégé's log file;
  no WARN or ERROR. Protégé was started twice by mistake (08:51 and 08:53): the ontology was opened in the first
  window and the second stayed empty; both were closed without saving.
- Captured again: raw_01_metrics_pane, raw_02_tree_1 and raw_02_tree_2 (the tree is taller than the window),
  raw_05_dlquery_friction. The OntoGraf drawing of the whole class hierarchy (raw_07, 25 Nov) was not redone and was
  removed from the figures: when the view was rebuilt, OntoGraf's expand command brought back property arcs that had
  to be filtered out again at every step, and classes added from the tree were drawn without their subclass arcs.
- Do the 25 Nov captures still show the final file?  `python evaluation/compare_ontology_versions.py OLD.owl
  ontology/jouletutor.owl`, with OLD.owl from `git show 9026e8d:ontology/jouletutor.owl` (the file opened on 25 Nov;
  unchanged since 12 Nov): 7 statements removed, all the tail of the member list of the pedagogical
  AllDisjointClasses axiom, which now also names Diagram, ForceArrow, DiagramLabel and DiagramLayout; the only
  statements added about entities that existed before are the 34 `hasDiagram` links of the problem templates.
  The captures of hasPrerequisite/hasDirectPrerequisite, EnergyQuantity, UnitConversionProblem, DemoLearner and its
  mastery states, the SWRL rules and the three OntoGraf views of 25 Nov are therefore unaffected.
- 25 Nov logs, now kept separately: `protege_5.6.9_session_2026-11-25.log` (the main session, 11:02 to 11:14; no WARN
  or ERROR) and `protege_5.6.9_ontograf_2026-11-25.log` (the OntoGraf session, 16:41 to 17:13): 34 ERROR and 11 WARN
  entries, every one an exception thrown inside OntoGraf (org.protege.ontograf) or the Zest/Draw2D layout code it
  uses: 15 "Cycle detected in graph" from the directed layout and 30 ConcurrentModificationException in OntoGraf's
  graph model when the arc filters changed.

## Comments and a domain added; Protégé check (8 Dec 2026)
- Change (`ontology/build_ontology.py`): an `rdfs:comment` on the 53 properties (24 object, 29 data) and the one
  class (SIBaseUnit) that had only a label, and a domain for `hasDefinition`, the only property without one:
  KnowledgeComponent or PhysicalQuantity or Unit or PhysicalConstant, the classes whose individuals carry it.
  Asserted statements 9,233 -> 9,298: 54 comments plus 11 statements for the domain and its union list.
- Same knowledge otherwise: the new file with those 65 statements removed is the same RDF graph as the file of
  29 Nov (`rdflib.compare.isomorphic`). `compare_ontology_versions.py` lists 9 removed and 19 added anonymous
  statements as well, an artefact of its canonical blank-node labels (the new union list resembles the tail of the
  member list of an existing disjointness axiom); the isomorphism test settles it. Same check on the inference
  cache written by HermiT through Owlready2: with the 65 statements removed it is the same graph as before, so the
  reasoner's conclusions did not change.
- OWL API (`results.json`, ontology section re-run): 8,365 axioms (5,813 logical); AnnotationAssertion 1,314 -> 1,368,
  DataPropertyDomain 53 -> 54; still in the OWL 2 DL profile with no violations, consistent. Every one of the 49
  object and 54 data properties now has one domain and one range axiom.
- Tests: 280 (new: `test_every_class_and_property_is_documented`; run against the file of 29 Nov it finds the 54
  entities without a comment and `hasDefinition` without a domain).
- CQ7 ("hints from least to most specific") ordered its rows with `ORDER BY DESC(?level)`, which compares entity
  identifiers, i.e. the order in which Owlready2 happened to store the hint classes. After the regeneration it
  returned BottomOutHint first. It now orders by an explicit specificity (1 to 3), and its test checks the order.
  The tutor orders hints by their class and was not affected.
- Performance not re-measured for the report: `results.json` keeps the performance section of 29 Nov. A re-run on
  8 Dec ran on a different container build (fc-v1362 instead of fc-v880) and was slower across the board, also for
  operations that never touch the ontology (median check_answer 0.0087 -> 0.0140 ms, instantiate_problem
  0.068 -> 0.102 ms), so it measured the machine, not the change. Same machine, full HermiT reasoning through
  OntologyService, five interleaved pairs: before 10.79 s (sd 0.94), after 10.40 s (sd 0.61); paired difference
  -0.39 s, p = 0.14 (paired t-test): no measurable effect of the change.
- Protégé session (author's Windows computer; Java 11.0.25, HermiT 1.4.3.456, OWL API 4.5.29), started with
  `run_temp_on_D.bat` because drive C: was full and Protégé unpacks its plug-ins into the temporary folder. The window
  first held `Downloads\jouletutor.owl` (the 12 Nov version: 45 object and 45 data properties, 842 individuals);
  the final file (`C:\Users\DELL\.Protege\jouletutor.owl`) was opened in a new window, because opening it in the
  same window was refused while an ontology with the same IRI was loaded, and the Downloads window was closed
  unchanged. The regenerated file was then copied over the open one and Protégé reloaded it: "Applying 55
  change(s)", the 54 comments and the domain. Metrics pane: 8,365 axioms (5,813 logical), other counts unchanged.
- Log: `evaluation/results/protege_5.6.9_session_2026-12-08.log`; no ERROR, one WARN at 23:00:42 ("Error whilst
  unregistering service: Service already unregistered.") while the empty workspace of the new window was disposed.
  The reasoner was not run in this session (the inferences are unchanged, see above).
- Captured: raw_01_metrics_pane (again); raw_12_op_tree (View > Expand all; the breadcrumb trail, View > Show
  breadcrumb trail, was hidden while capturing so that the whole tree fits the window, and shown again afterwards),
  raw_12_op_annotations and raw_12_op_desc (canDiagnose); raw_13_dp_tree_1 and raw_13_dp_tree_2 (the list is taller
  than the window), raw_13_dp_annotations and raw_13_dp_desc (hasMasteryProbability). The captures of 25 and 29 Nov
  are unaffected: none shows annotations of a changed entity or anything the data-property domain changes.
