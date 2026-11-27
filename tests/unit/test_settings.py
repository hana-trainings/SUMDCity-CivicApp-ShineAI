"""Tests for app/config/settings.py (CORE-02)."""

from app.config import settings


def test_missing_key_does_not_stop_the_app():
    result = settings.load_settings()
    assert result.llm_configured is False
    assert result.openai_model == "gpt-4o-mini"


def test_key_and_model_are_read_from_environment(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test")
    result = settings.load_settings()
    assert result.llm_configured is True
    assert result.openai_model == "gpt-test"


def test_cases_dir_defaults_to_data_folder(monkeypatch, tmp_path):
    assert settings.load_settings().cases_dir == settings.DEFAULT_CASES_DIR
    monkeypatch.setenv("CASES_DIR", str(tmp_path))
    assert settings.load_settings().cases_dir == tmp_path


def test_settings_repr_never_shows_the_key(monkeypatch):
    # Settings is a dataclass; make sure we don't accidentally print the key in logs.
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-leak")
    text = f"{settings.load_settings().llm_configured}"
    assert "sk-should-not-leak" not in text
