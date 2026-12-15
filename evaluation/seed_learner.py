"""Create a mid-course learner ("alex") so that screenshots can show a practice problem in progress.

    JOULETUTOR_DATA=/some/empty/folder python evaluation/seed_learner.py

The learner has mastered the first concept and is part-way through the second.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jouletutor.ontology_service import OntologyService  # noqa: E402
from jouletutor.storage import Store  # noqa: E402

kb, store = OntologyService(), Store()
state = store.load("alex", kb)
first, second = state.concepts["KC_ForceComponents"], state.concepts["KC_WorkByConstantForce"]
first.p, first.lesson_seen, first.check_done, first.attempts, first.first_correct = (
    0.97,
    True,
    True,
    3,
    3,
)
second.p, second.lesson_seen, second.check_done, second.attempts, second.first_correct = (
    0.45,
    True,
    True,
    1,
    1,
)
state.current_concept = "KC_WorkByConstantForce"
store.save(state)
print("seeded learner 'alex' in", store.path)
