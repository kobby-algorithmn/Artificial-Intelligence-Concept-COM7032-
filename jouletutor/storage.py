"""Persistence of learner data in a local SQLite file.

Design choices that follow from data-protection principles:
* data minimisation - a learner is known only by a self-chosen nickname; no
  name, e-mail address or other personal identifier is requested or stored;
* storage limitation and the right to erasure - ``delete_learner`` removes
  every row that belongs to a nickname;
* security - all SQL uses bound parameters, never string concatenation.
"""

from __future__ import annotations

import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from . import config
from .student_model import ConceptState, LearnerState

SCHEMA = """
CREATE TABLE IF NOT EXISTS learner (code TEXT PRIMARY KEY, created_at REAL NOT NULL, current_concept TEXT);
CREATE TABLE IF NOT EXISTS concept_state (
    code TEXT NOT NULL, concept TEXT NOT NULL, p REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
    first_correct INTEGER NOT NULL DEFAULT 0, consecutive_fail INTEGER NOT NULL DEFAULT 0,
    lesson_seen INTEGER NOT NULL DEFAULT 0, check_done INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (code, concept));
CREATE TABLE IF NOT EXISTS attempt (
    id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, ts REAL NOT NULL, item TEXT NOT NULL,
    concept TEXT NOT NULL, kind TEXT NOT NULL, level INTEGER NOT NULL, activity TEXT NOT NULL, seed INTEGER,
    unaided_correct INTEGER NOT NULL, solved INTEGER NOT NULL, tries INTEGER NOT NULL, hints INTEGER NOT NULL,
    solution_revealed INTEGER NOT NULL, misconception TEXT, p_before REAL, p_after REAL,
    diagram_shown INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS misconception_event (
    id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, ts REAL NOT NULL, misconception TEXT NOT NULL,
    item TEXT NOT NULL, concept TEXT NOT NULL, resolved INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL, ts REAL NOT NULL, role TEXT NOT NULL,
    mode TEXT NOT NULL, text TEXT NOT NULL, flagged INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_attempt_code ON attempt(code, ts);
"""

_NICKNAME = re.compile(r"[A-Za-z0-9_-]{2,%d}" % config.MAX_NICKNAME_CHARS)


def valid_nickname(text: str) -> bool:
    """Nicknames are restricted to letters, digits, '-' and '_' (also keeps them safe to use in IRIs)."""
    return bool(text) and bool(_NICKNAME.fullmatch(text))


class Store:
    def __init__(self, path: Path | str = config.DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)
            columns = {r["name"] for r in db.execute("PRAGMA table_info(attempt)")}
            if "diagram_shown" not in columns:  # a file created before diagrams were added
                db.execute("ALTER TABLE attempt ADD COLUMN diagram_shown INTEGER NOT NULL DEFAULT 0")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(
            self.path, timeout=10
        )  # one short-lived connection per operation: thread-safe
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        finally:
            db.close()

    # ------------------------------------------------------------------ learner state
    def load(self, code: str, kb) -> LearnerState:
        """Load a learner, creating the record with ontology priors on first use."""
        with self._db() as db:
            row = db.execute("SELECT * FROM learner WHERE code = ?", (code,)).fetchone()
            if row is None:
                db.execute(
                    "INSERT INTO learner (code, created_at) VALUES (?, ?)", (code, time.time())
                )
            saved = {
                r["concept"]: r
                for r in db.execute("SELECT * FROM concept_state WHERE code = ?", (code,))
            }
            unresolved = {
                r["misconception"]: r["n"]
                for r in db.execute(
                    "SELECT misconception, COUNT(*) AS n FROM misconception_event WHERE code = ? AND resolved = 0 "
                    "GROUP BY misconception",
                    (code,),
                )
            }
            recent = [
                r["item"]
                for r in db.execute(
                    "SELECT item FROM attempt WHERE code = ? ORDER BY ts DESC LIMIT 12", (code,)
                )
            ][::-1]
        state = LearnerState(
            code,
            unresolved=unresolved,
            recent_items=recent,
            current_concept=row["current_concept"] if row else None,
        )
        for (
            cid,
            concept,
        ) in kb.concepts.items():  # concepts added to the ontology later get their prior
            r = saved.get(cid)
            state.concepts[cid] = (
                ConceptState(
                    r["p"],
                    r["attempts"],
                    r["first_correct"],
                    r["consecutive_fail"],
                    bool(r["lesson_seen"]),
                    bool(r["check_done"]),
                )
                if r
                else ConceptState(concept.prior)
            )
        return state

    def save(self, state: LearnerState) -> None:
        with self._db() as db:
            db.execute(
                "UPDATE learner SET current_concept = ? WHERE code = ?",
                (state.current_concept, state.code),
            )
            db.executemany(
                "INSERT INTO concept_state (code, concept, p, attempts, first_correct, consecutive_fail, lesson_seen, check_done) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(code, concept) DO UPDATE SET p = excluded.p, "
                "attempts = excluded.attempts, first_correct = excluded.first_correct, "
                "consecutive_fail = excluded.consecutive_fail, lesson_seen = excluded.lesson_seen, check_done = excluded.check_done",
                [
                    (
                        state.code,
                        cid,
                        s.p,
                        s.attempts,
                        s.first_correct,
                        s.consecutive_fail,
                        int(s.lesson_seen),
                        int(s.check_done),
                    )
                    for cid, s in state.concepts.items()
                ],
            )

    # ------------------------------------------------------------------ logs
    def log_attempt(
        self,
        code: str,
        *,
        item: str,
        concept: str,
        kind: str,
        level: int,
        activity: str,
        seed: int | None,
        unaided_correct: bool,
        solved: bool,
        tries: int,
        hints: int,
        solution_revealed: bool,
        misconception: str | None,
        p_before: float,
        p_after: float,
        ts: float | None = None,
        diagram_shown: bool = False,
    ) -> None:
        with self._db() as db:
            db.execute(
                "INSERT INTO attempt (code, ts, item, concept, kind, level, activity, seed, unaided_correct, solved, tries, "
                "hints, solution_revealed, misconception, p_before, p_after, diagram_shown) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    code,
                    ts or time.time(),
                    item,
                    concept,
                    kind,
                    level,
                    activity,
                    seed,
                    int(unaided_correct),
                    int(solved),
                    tries,
                    hints,
                    int(solution_revealed),
                    misconception,
                    p_before,
                    p_after,
                    int(diagram_shown),
                ),
            )

    def log_misconception(
        self, code: str, misconception: str, item: str, concept: str, ts: float | None = None
    ) -> None:
        with self._db() as db:
            db.execute(
                "INSERT INTO misconception_event (code, ts, misconception, item, concept) VALUES (?,?,?,?,?)",
                (code, ts or time.time(), misconception, item, concept),
            )

    def resolve_misconception(self, code: str, misconception: str) -> None:
        with self._db() as db:
            db.execute(
                "UPDATE misconception_event SET resolved = 1 WHERE code = ? AND misconception = ?",
                (code, misconception),
            )

    def log_chat(self, code: str, role: str, mode: str, text: str, flagged: bool = False) -> None:
        with self._db() as db:
            db.execute(
                "INSERT INTO chat (code, ts, role, mode, text, flagged) VALUES (?,?,?,?,?,?)",
                (code, time.time(), role, mode, text[:4000], int(flagged)),
            )

    # ------------------------------------------------------------------ reading for the dashboard
    def attempts(self, code: str) -> list[dict]:
        with self._db() as db:
            return [
                dict(r)
                for r in db.execute("SELECT * FROM attempt WHERE code = ? ORDER BY ts", (code,))
            ]

    def misconception_events(self, code: str) -> list[dict]:
        with self._db() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM misconception_event WHERE code = ? ORDER BY ts", (code,)
                )
            ]

    def chat_count_since(self, code: str, since: float) -> int:
        with self._db() as db:
            return db.execute(
                "SELECT COUNT(*) FROM chat WHERE code = ? AND role = 'learner' AND ts >= ?",
                (code, since),
            ).fetchone()[0]

    # ------------------------------------------------------------------ erasure
    def delete_learner(self, code: str) -> None:
        with self._db() as db:
            for table in ("learner", "concept_state", "attempt", "misconception_event", "chat"):
                # table names are fixed literals; the learner code is always a bound parameter
                db.execute(f"DELETE FROM {table} WHERE code = ?", (code,))
