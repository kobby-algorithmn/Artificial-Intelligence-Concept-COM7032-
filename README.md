# JouleTutor

**An ontology-driven intelligent tutoring system for work, energy and power (introductory mechanics).**

Coursework for **COM7032M Artificial Intelligence Concept**, MSc Computer Science, York St John University (London).
Author: Benjamin Opoku Anane.

Everything the tutor knows about the subject is held in an OWL 2 DL ontology, `ontology/jouletutor.owl`,
which opens and classifies in Protégé. The Python code contains procedures but no physics: lessons,
problems, hints, misconceptions and free-body diagrams are all read from the ontology.

The zip submitted with the report contains the runnable system (`app.py`, `jouletutor/`, `ontology/`), its
tests, and the evaluation scripts and their results (`evaluation/`); only the figures used in the report and
the screen captures they were made from (`docs/figures/`) are left out of it.

## What it does

* **Adaptive pathway.** Bayesian knowledge tracing estimates mastery of each concept; a concept opens when
  its prerequisites are mastered, and the tutor recommends the next step and explains why.
* **Practice with diagnosis.** Problems are generated from parameterised templates; answers are checked with
  units and significant figures, and wrong answers are matched against known misconceptions (mal-rules),
  which trigger targeted remediation.
* **Scaffolding.** A planning step while a concept is new, graded hints, a worked solution after the first
  attempt, and free-body diagrams drawn as accessible SVG from their description in the ontology.
* **Tutor chat.** Answers are grounded in ontology facts and list them; input and output guards block
  instruction-override attempts and stop the chat from giving away answers. It works offline; a language
  model is optional.
* **Route to a goal.** On the progress page the learner chooses a concept to reach; A* search over the
  prerequisites in the ontology plans the cheapest order of study and states the least practice needed.
* **Ontology explorer.** Competency questions, inferred knowledge, the learner model and a read-only SPARQL
  console.
* **Appearance.** A Light / Night switch in the sidebar; the choice survives signing out and lasts until the
  page is reloaded.

| Knowledge base | |
|---|---|
| Curriculum | 13 concepts in 4 topics, 14 direct prerequisite links |
| Assessment | 44 problem templates, 17 conceptual questions, 31 misconceptions |
| Ontology | 70 classes, 49 object and 54 data properties, 1,011 individuals, 2 SWRL rules, 8,365 axioms |
| Checks | consistent (HermiT), within the OWL 2 DL profile (OWL API), all 14 competency questions answered |
| Tests | 292 automated tests |

## Quick start

Python 3.13 is required; a Java runtime is needed only to re-run the reasoner.

**Windows:** unzip or clone the repository and double-click `start_jouletutor.bat`. The first run creates
a private environment in `.venv` and installs the packages (about 110 MB); later runs start the tutor at
once. It is served on the first free port from 8502 and opens in the browser; closing the window stops it.
The script expects Python 3.13 in its default per-user location; otherwise, edit its `PY` line.

**Any system:**

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py                                 # http://localhost:8501
```

Sign in with any nickname, or explore the simulated demonstration learner. The inference cache
(`ontology/jouletutor_inferred.owl`) is included, so the tutor starts without Java.

## The ontology in Protégé

Open `ontology/jouletutor.owl` in Protégé 5.6 (*File > Open*), then *Reasoner > HermiT > Start reasoner*.
It loads and classifies without errors; the defined classes (for example `EnergyQuantity`) gain their
inferred members and rule R1 infers `hasMastered` for the demonstration learner. The OntoGraf, OWLViz,
DL Query and SWRLTab views were used to inspect it.

The file is generated from two data modules by `ontology/build_ontology.py`, so that its 1,011
interlinked individuals stay consistent; `python ontology/build_ontology.py` rebuilds it (optional).

## Reproducing the results

```bash
pip install -r requirements-dev.txt
python ontology/reason.py --owlapi      # consistency, OWL 2 DL profile, metrics; refreshes the cache (needs a JDK)
python -m pytest tests -q               # the automated tests
python evaluation/run_evaluation.py     # every measurement quoted in the report (about eight minutes)
python evaluation/make_figures.py       # charts and diagrams, from the results and the ontology
python evaluation/compose_protege_figures.py   # the Protégé figures, cut from the screen captures
```

The two figure scripts also need `docs/figures/`, which is not in the submitted zip.

The measurements were taken with Python 3.13, Owlready2 0.51 (bundled HermiT 1.3.8), OpenJDK 21,
Streamlit 1.67.0, pandas 3.0.5, Altair 6.3.0, rdflib 7.6.0, NumPy 2.5.3, SciPy 1.18.1 and axe-core 4.14.0;
the interactive check used Protégé 5.6.9 with HermiT 1.4.3.456 and OWL API 4.5.29.

## Repository layout

| Path | Contents |
|---|---|
| `ontology/` | `jouletutor.owl`; the build script and its two data modules; `reason.py` (HermiT) and `tools/OwlCheck.java` (OWL API validation); the inference cache |
| `app.py` | Streamlit interface: pathway, lessons, practice, progress, tutor chat, ontology explorer, privacy |
| `jouletutor/` | Ontology service (loading, reasoning, SPARQL, learner model), problem engine and evaluator, diagrams, student model, tutoring policy, search (A* route planner, breadth-first formula probe), tutor chat, storage, simulation, competency questions |
| `tests/` | Automated tests |
| `evaluation/` | Evaluation, figure, screenshot and accessibility scripts; results and Protégé session logs in `evaluation/results/` |
| `docs/` | Figures and screenshots used in the report (Protégé screen captures in `docs/figures/protege/`); notes on measurements |
| `start_jouletutor.bat`, `Dockerfile` | Windows launcher; container definition (not built or tested) |

## Optional language model

The tutor chat is offline by default. To use a model, set these environment variables before starting:

```bash
export JOULETUTOR_LLM_PROVIDER=openai        # any OpenAI-compatible endpoint, or: anthropic
export JOULETUTOR_LLM_MODEL=<model name>
export JOULETUTOR_LLM_BASE_URL=<endpoint>    # e.g. http://localhost:11434/v1 for a local model
export JOULETUTOR_LLM_API_KEY=<key>          # read from the environment, never stored
```

Only the chat question and the retrieved physics facts are sent to the provider, never the learner's
nickname or progress.

## Privacy

A learner is identified only by a self-chosen nickname. Answers and mastery estimates are kept in a local
SQLite file (`data/jouletutor.sqlite3`, created on first use) and can be erased from *About and privacy*.

## Limitations

* No learners took part in the evaluation: behaviour was studied with simulated learners and by inspection.
* Student-model parameters and policy thresholds are expert estimates, not fitted to data.
* The language-model path was tested with stub servers and simulated replies, not with a live model.
* The SPARQL console can read other learners' records on a shared server, and ontology text is rendered as
  HTML; both must be closed before any shared deployment. The `Dockerfile` has not been built or tested.
