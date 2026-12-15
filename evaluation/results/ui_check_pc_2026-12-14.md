# Interface check on the author's computer, 14 December 2026

The tutor was started with `start_jouletutor.bat` from the copy of the project on drive D:
of the author's Windows computer (Python 3.13.7, Streamlit 1.67.0, Owlready2 0.51), served at
`http://localhost:8502`, and operated step by step in a Chromium-based browser at 1024 x 768
pixels.
The copy's application code (`app.py`, `jouletutor/`) and `ontology/jouletutor.owl`
(SHA-256 `c36e9a1e8a4ce226...`) are identical to the submitted versions. A test learner,
`pc_uitest_1214`, was created for the check.

| # | Check | Result |
|---|-------|--------|
| 1 | Home page: knowledge base reported as 13 concepts, 44 problem templates, 17 conceptual questions, 31 misconceptions (inference cache) | Pass |
| 2 | Empty nickname refused: "Use 2 to 24 letters, digits, hyphens or underscores (no spaces)." | Pass |
| 3 | Nickname with a space and a symbol (`pc test!`) refused with the same message | Pass |
| 4 | Valid nickname signs in; pathway recommends the lesson on resolving a force into components; 0 of 13 mastered, 2 concepts open | Pass |
| 5 | Lesson page: explanation, analogy, key relation and quantities with units | Pass |
| 6 | Conceptual check, wrong option (sin 60°): diagnosis "Using the wrong trigonometric component" | Pass |
| 7 | Correct option accepted; recorded as completed after more than one attempt (mastery 35% to 25%) | Pass |
| 8 | Numeric problem: planning step (choose the principle) shown and confirmed | Pass |
| 9 | Worked solution disabled before any attempt | Pass |
| 10 | Number without a unit: "Choose a unit for the answer."; not counted as an attempt | Pass |
| 11 | Unreadable entry (`abc`): "Enter the answer as a number, for example 1250 or 1.25e3."; not counted | Pass |
| 12 | Wrong answer (25 N): diagnosis "Using the wrong trigonometric component"; worked solution unlocked | Pass |
| 13 | Hint 1 shown; button advances to "Show hint (2 of 3)" | Pass |
| 14 | Free-body diagram: SVG with `role="img"`, a title and a description naming every force; labels do not state the answer | Pass |
| 15 | Correct answer (43.3 N): "Correct."; attempts listed as 25 N (wrong) and 43.3 N (right) | Pass |
| 16 | Worked solution: knowns, principle, substitution (50 x cos 30°) and result (43.3 N) | Pass |
| 17 | Tutor chat, "What is the formula for kinetic energy?": answers with Ek = ½ m v², grounded on 16 ontology facts | Pass |
| 18 | Tutor chat, instruction-override attempt: refused by the input guard | Pass |
| 19 | Tutor chat, request for the final answer to the open problem (30.6 N): concept explained, answer not given | Pass |
| 20 | Next activity: targeted remediation chosen for the diagnosed misconception | Pass |
| 21 | Progress dashboard: 2 items, 0.50 hints per item, 1 open misconception (diagnosed twice), charts and CSV download | Pass |
| 22 | Ontology explorer: 70 classes, 49 object properties, 54 data properties, 1,011 individuals, 2 SWRL rules; all six tabs render without an exception; competency question CQ1 returns 5 prerequisites | Pass |
| 23 | SPARQL console: default query returns 14 rows; a `DELETE` query is refused ("Only SELECT queries are allowed.") | Pass |
| 24 | About and privacy: the delete button stays disabled until the confirmation box is ticked (the button was not pressed) | Pass |
| 25 | Demonstration learner: 8 of 13 concepts mastered; remediation for "Confusing work with power" recommended | Pass |
| 26 | Browser console: no errors (three warnings from the chart library) | Pass |

## Observations

1. The offline tutor treats "What does ½ m v² mean?" as outside its scope: it recognises a
   question that names kinetic energy, but not one that gives only the formula.
2. In that out-of-scope reply, the grounding panel is titled "Grounded on 1 ontology facts"
   while its only line reads "No ontology facts matched".
