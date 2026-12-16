# Screenshots of the code figures

Each code figure is a crop of a full-screen grab (1920 × 1080 pixels, PNG) of the Spyder 6 editor, taken on
the author's Windows computer on 15 December 2026 with Spyder's own layout and dark theme left as they were.
The files were opened from the local clone of this repository, the editor pane was maximised, and the text
cursor was parked on a line just outside the range shown, so that the current-line highlight falls outside
the crop. The grabs were saved by a short helper running in Spyder's IPython console (`PIL.ImageGrab`); the
originals are kept by the author and are not in the repository, because they also show other windows.

A crop holds the line-number gutter and the code of exactly the lines named under the figure: its top and
bottom fall on line boundaries (15 pixels per line) and its right edge two character cells after the
longest line. Nothing was resampled or retouched. The strings in `code-template` and `code-misconception`
run to 225–235 characters, so those two crops stop after 120 characters, as their source lines in the
report state. `report/build_report.py` checks that line `a` of each file still matches the figure and that
each image is exactly as high as its number of lines.

The earlier screenshots (full-window Snipping Tool captures of 12–13 December 2026) remain in the history
of this folder.

`code-astar` was added on 16 December 2026 in the same way, with two differences that change neither the
font nor the line height: the editor pane was not maximised, and the file was opened from a copy outside
the clone that is identical to the repository's `jouletutor/search.py` (SHA-256 5d017f19c4072834…).

| Figure id | File | Lines | Grab | Crop box in the grab (x0, y0, x1, y1) | SHA-256 |
|---|---|---|---|---|---|
| code-template | `ontology/content_pedagogy.py` | 236–246 | grab_14.png | 288, 492, 1217, 657 | 7a8747315fdf2bbe… |
| code-classes | `ontology/build_ontology.py` | 71–111 | grab_03.png | 288, 267, 1203, 882 | 046cce5f04b0cf0a… |
| code-properties | `ontology/build_ontology.py` | 541–552 | grab_04.png | 288, 492, 1042, 672 | c9597137e66162db… |
| code-chains | `ontology/build_ontology.py` | 971–975 | grab_05.png | 288, 537, 1077, 612 | 22cf5cdc960923b7… |
| code-ranges | `ontology/build_ontology.py` | 45–52 | grab_02.png | 288, 522, 1035, 642 | 5aba7648b187746b… |
| code-restrictions | `ontology/build_ontology.py` | 1416–1428 | grab_06.png | 288, 477, 1070, 672 | 91be822b1e0b4c0f… |
| code-defined | `ontology/build_ontology.py` | 1495–1535 | grab_08.png | 288, 267, 1133, 882 | 31b54a2280685d9d… |
| code-rules | `ontology/build_ontology.py` | 1579–1593 | grab_09.png | 288, 462, 1126, 687 | 8b5f2c77c0f89f52… |
| code-diagram-content | `ontology/content_pedagogy.py` | 805–809 | grab_15.png | 288, 537, 1007, 612 | e6351d61b101fd49… |
| code-diagram-axioms | `ontology/build_ontology.py` | 1482–1490 | grab_07.png | 288, 507, 1028, 642 | f129d0d14754be8b… |
| code-diagram-build | `ontology/build_ontology.py` | 1771–1803 | grab_11.png | 288, 327, 1007, 822 | 7e24e2dd27394e7c… |
| code-individuals | `ontology/build_ontology.py` | 1669–1682 | grab_10.png | 288, 477, 1105, 687 | 6fd3833d4372be93… |
| code-alldifferent | `ontology/build_ontology.py` | 1838–1855 | grab_12.png | 288, 447, 1014, 717 | b0fffd2c7fbd6b7f… |
| code-owlcheck | `ontology/tools/OwlCheck.java` | 49–62 | grab_16.png | 288, 657, 922, 867 | 0a7dd1514a691f8b… |
| code-cq | `jouletutor/competency.py` | 112–115 | grab_17.png | 288, 792, 1308, 852 | c8c2d4222a39730e… |
| code-unlocked | `jouletutor/ontology_service.py` | 790–806 | grab_21.png | 288, 447, 1119, 702 | 54a7e89922b2516d… |
| code-core | `app.py` | 102–107 | grab_22.png | 288, 537, 1035, 627 | dd42ebf584bcac31… |
| code-answerform | `app.py` | 691–727 | grab_24.png | 288, 297, 1042, 852 | 267601cbdd7d7aef… |
| code-bkt | `jouletutor/student_model.py` | 21–38 | grab_26.png | 288, 447, 1049, 717 | 8055d91736d4569c… |
| code-outcome | `jouletutor/student_model.py` | 78–100 | grab_27.png | 288, 402, 1063, 747 | bf392b330292d650… |
| code-policy | `jouletutor/tutor_policy.py` | 135–156 | grab_28.png | 288, 417, 1189, 747 | 98eaec6c0af23efa… |
| code-misconception | `ontology/content_pedagogy.py` | 80–83 | grab_13.png | 288, 552, 1217, 612 | 17f921ea5c99c39c… |
| code-check | `jouletutor/problem_engine.py` | 240–268 | grab_30.png | 288, 357, 909, 792 | 2509f97a052bd605… |
| code-discriminating | `jouletutor/problem_engine.py` | 177–193 | grab_29.png | 288, 447, 1063, 702 | 1927995c8109734b… |
| code-dashboard | `app.py` | 852–878 | grab_25.png | 288, 372, 1021, 777 | 6105315d8726fce5… |
| code-reply | `jouletutor/genai_tutor.py` | 339–375 | grab_34.png | 288, 297, 1140, 852 | 3767b4c7f962de05… |
| code-prompt | `jouletutor/genai_tutor.py` | 37–50 | grab_32.png | 288, 477, 1182, 687 | a1560a49452bdbf5… |
| code-outputguard | `jouletutor/genai_tutor.py` | 293–319 | grab_33.png | 288, 372, 1042, 777 | 0ec843923e8b04b5… |
| code-read-diagrams | `jouletutor/ontology_service.py` | 369–389 | grab_19.png | 288, 417, 1119, 732 | ec389ab8a59e65ba… |
| code-engine-diagram | `jouletutor/problem_engine.py` | 337–347 | grab_31.png | 288, 492, 1126, 657 | 72b216b5cb1a566b… |
| code-forces | `jouletutor/diagrams.py` | 282–313 | grab_35.png | 288, 342, 1140, 822 | ccda94bc4f188a18… |
| code-load | `jouletutor/ontology_service.py` | 255–279 | grab_18.png | 288, 387, 1063, 762 | f33438cd1a1a8c4a… |
| code-finish | `app.py` | 264–300 | grab_23.png | 288, 297, 930, 852 | 26c8db1fadc3dfc8… |
| code-sync | `jouletutor/ontology_service.py` | 751–788 | grab_20.png | 288, 297, 1126, 867 | 488c799ed5eb80bb… |
| code-test | `tests/test_genai_tutor.py` | 89–110 | grab_36.png | 288, 417, 1098, 747 | 7131f73b4d19dda3… |
| code-simulated | `jouletutor/simulation.py` | 107–128 | grab_37.png | 288, 417, 965, 747 | f17ded40e98851cd… |
| code-paired | `evaluation/run_evaluation.py` | 80–88 | grab_38.png | 288, 507, 1084, 642 | f84937ae6e87f36a… |
| code-evaluate | `jouletutor/safe_eval.py` | 73–95 | grab_39.png | 288, 462, 1056, 807 | 8b5b3e9498101c2c… |
| code-storage | `jouletutor/storage.py` | 22–41 | grab_40.png | 288, 432, 1147, 732 | daf0baa6877cad2d… |
| code-erasure | `jouletutor/storage.py` | 248–252 | grab_41.png | 288, 897, 1049, 972 | f21531f00b9fd49b… |
| code-astar | `jouletutor/search.py` | 66–92 | capture_search_astar.png | 8, 267, 873, 672 | fdc8ed2aded82ca7… |
