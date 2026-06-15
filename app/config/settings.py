"""
app/config/settings.py
-----------------------
All environment-driven configuration in one place. Component code reads these
constants; it never reads os.environ directly. To change behaviour (model names,
timeouts), set the environment variable or edit here — not inside a component.

Why the API key is read with a default of "" rather than crashing on import:
    Importing this module (and therefore the gateway module) must be safe even
    when no key is set — tests import the gateway package to use the FakeGateway,
    which needs no key. The real OpenAIGateway validates the key in its
    constructor and fails clearly there. So a missing key fails at the point of
    actually trying to use OpenAI, not at import time.
"""

import os

# ── OpenAI ───────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")

# Concrete model names behind the two tiers (see ModelTier). Overridable via env
# so swapping models — or pointing at different deployments — is a config change.
MODEL_FAST: str = os.environ.get("MODEL_FAST", "gpt-4o-mini")        # cheap turns
MODEL_REASONING: str = os.environ.get("MODEL_REASONING", "gpt-4o")  # hard reasoning

# ── LLM call behaviour ───────────────────────────────────────────────────────
LLM_TIMEOUT_S: float = float(os.environ.get("LLM_TIMEOUT_S", "30"))
LLM_MAX_RETRIES: int = int(os.environ.get("LLM_MAX_RETRIES", "2"))   # retries after the first try
LLM_TEMPERATURE: float = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
