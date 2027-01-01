"""A server whose .env leaves out environment/debug must get production values."""

import pytest

from app.core.config import Settings


def _settings_without(monkeypatch: pytest.MonkeyPatch, *names: str) -> Settings:
    for name in names:
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    return Settings(_env_file=None)  # type: ignore[call-arg]


def test_missing_environment_means_production(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _settings_without(monkeypatch, "environment").environment == "production"


def test_missing_debug_means_off(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _settings_without(monkeypatch, "debug").debug is False


def test_development_has_to_be_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("environment", "dev")
    monkeypatch.setenv("debug", "true")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert (settings.environment, settings.debug) == ("dev", True)
