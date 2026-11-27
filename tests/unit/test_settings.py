"""Tests for app/config/settings.py."""

import pytest

from app.config import settings


@pytest.fixture
def no_secrets_file(monkeypatch):
    """Make the tests ignore any real .env or secrets.toml on this laptop."""
    monkeypatch.setattr(settings, "load_dotenv", lambda **_: None)
    monkeypatch.setattr(settings.st.secrets, "load_if_toml_exists", lambda: False)


def test_missing_settings_are_named(monkeypatch, no_secrets_file):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    with pytest.raises(settings.SettingsError, match="SUPABASE_URL"):
        settings.load_settings()


def test_secret_key_is_refused(monkeypatch, no_secrets_file):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_secret_not_allowed")
    with pytest.raises(settings.SettingsError, match="SECRET"):
        settings.load_settings()


def test_valid_settings_load(monkeypatch, no_secrets_file):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    result = settings.load_settings()
    assert result.supabase_url == "https://example.supabase.co"
