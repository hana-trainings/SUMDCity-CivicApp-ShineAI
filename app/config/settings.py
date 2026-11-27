"""App settings: the OpenAI key and model, and where demo cases are saved.

Order of lookup (first match wins):
1. `.streamlit/secrets.toml` locally, or the Secrets box on Streamlit Cloud
2. `.env` file in the repo root (loaded with python-dotenv) or real environment variables

Values are NEVER printed or logged. A missing OpenAI key does not stop the app:
rule-based features keep working and chat pages show a "Setup needed" card (CORE-02).
"""

import os
from dataclasses import dataclass
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_CASES_DIR = REPO_ROOT / "data" / "submitted_cases"


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    cases_dir: Path

    @property
    def llm_configured(self) -> bool:
        """True when an OpenAI key is set. We never check or show the key itself."""
        return bool(self.openai_api_key)


def _read_value(name: str) -> str:
    """Return one setting from st.secrets or the environment, or "" if not set."""
    # load_if_toml_exists() returns False instead of raising when there is no secrets file.
    if st.secrets.load_if_toml_exists():
        value = st.secrets.get(name, "")
        if value:
            return str(value).strip()
    return os.environ.get(name, "").strip()


def load_settings() -> Settings:
    """Read the settings. Never raises for a missing key; callers check llm_configured."""
    load_dotenv(REPO_ROOT / ".env", override=False)  # never overwrite real environment variables
    cases_dir = _read_value("CASES_DIR")
    return Settings(
        openai_api_key=_read_value("OPENAI_API_KEY"),
        openai_model=_read_value("OPENAI_MODEL") or DEFAULT_MODEL,
        cases_dir=Path(cases_dir) if cases_dir else DEFAULT_CASES_DIR,
    )


def get_settings() -> Settings:
    """Settings for the running app. Kept as a function so tests can swap env values."""
    return load_settings()
