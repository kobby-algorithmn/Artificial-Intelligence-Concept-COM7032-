"""Central configuration.  Every path and tunable default lives here."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# --- ontology ---------------------------------------------------------------
BASE_IRI = "http://www.semanticweb.org/jouletutor/ontologies/2026/wep-tutor#"
ONTOLOGY_PATH = Path(
    os.environ.get("JOULETUTOR_ONTOLOGY", PROJECT_ROOT / "ontology" / "jouletutor.owl")
)
# Materialised result of reasoning (asserted + inferred triples) and the digest of the
# asserted file it was derived from.  Together they form the inference cache.
INFERRED_PATH = ONTOLOGY_PATH.with_name(ONTOLOGY_PATH.stem + "_inferred.owl")
DIGEST_PATH = ONTOLOGY_PATH.with_name(ONTOLOGY_PATH.stem + "_inferred.sha256")

# --- learner data -----------------------------------------------------------
DATA_DIR = Path(os.environ.get("JOULETUTOR_DATA", PROJECT_ROOT / "data"))
DB_PATH = DATA_DIR / "jouletutor.sqlite3"

# --- generative-AI tutor (all optional; the app works without them) ---------
# provider: "offline" | "openai" (any OpenAI-compatible endpoint, e.g. OpenAI, GLM, Ollama) | "anthropic"
LLM_PROVIDER = os.environ.get("JOULETUTOR_LLM_PROVIDER", "offline").lower()
LLM_MODEL = os.environ.get("JOULETUTOR_LLM_MODEL", "")
LLM_BASE_URL = os.environ.get("JOULETUTOR_LLM_BASE_URL", "")
LLM_API_KEY = os.environ.get("JOULETUTOR_LLM_API_KEY", "")  # never written to disk or logged
LLM_TIMEOUT_S = float(os.environ.get("JOULETUTOR_LLM_TIMEOUT", "30"))
LLM_MAX_TOKENS = int(os.environ.get("JOULETUTOR_LLM_MAX_TOKENS", "500"))

# --- safety limits ----------------------------------------------------------
MAX_CHAT_CHARS = 600  # longest learner message accepted by the tutor chat
MAX_CHAT_TURNS_PER_MINUTE = 8  # simple rate limit per session
MAX_NICKNAME_CHARS = 24

APP_NAME = "JouleTutor"
APP_VERSION = "1.0.0"
