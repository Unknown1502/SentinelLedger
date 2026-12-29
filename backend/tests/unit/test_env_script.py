"""The generated .env must be accepted by the application as it stands."""
import importlib.util
from pathlib import Path

import pytest

from app.config import Settings
from app.security.content import Profiles

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("make_env", ROOT / "scripts" / "make_env.py")
make_env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_env)


def load(tmp_path, *, demo):
    path = tmp_path / ".env"
    path.write_text(make_env.render((ROOT / ".env.example").read_text(encoding="utf-8"), demo=demo),
                    encoding="utf-8")
    return Settings(_env_file=path)


@pytest.mark.parametrize("demo, mode, llm", [(False, "live", "none"), (True, "sim", "simulator")])
def test_generated_file_is_valid(tmp_path, monkeypatch, demo, mode, llm):
    for name in ("APP_ENV", "PROVIDER_MODE", "LLM_PROVIDER", "SENTINEL_API_TOKENS", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    settings = load(tmp_path, demo=demo)
    assert settings.provider_mode == mode and settings.llm_provider == llm
    assert {role for _, role, _ in settings.tokens()} == {"ingest", "viewer", "analyst", "admin"}
    assert settings.nvd_per_30s is None and settings.llm_input_usd_per_mtok is None


def test_the_template_itself_is_refused(tmp_path, monkeypatch):
    monkeypatch.delenv("SENTINEL_API_TOKENS", raising=False)
    with pytest.raises(ValueError):
        Settings(_env_file=ROOT / ".env.example").tokens()


def test_secrets_differ_between_runs():
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert make_env.render(template, demo=False) != make_env.render(template, demo=False)


@pytest.mark.parametrize("demo, approved", [(False, ""), (True, "eval/autoclose_profiles.json")])
def test_only_the_demo_approves_rules(tmp_path, monkeypatch, demo, approved):
    """Production starts with nothing approved, so nothing closes until an operator says so."""
    for name in ("SENTINEL_API_TOKENS", "AUTOCLOSE_PROFILES"):
        monkeypatch.delenv(name, raising=False)
    settings = load(tmp_path, demo=demo)
    assert settings.autoclose_profiles == approved and bool(len(Profiles.load(approved))) is demo


def test_the_service_role_gets_its_own_password():
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    values = dict(line.split("=", 1) for line in make_env.render(template, demo=False).splitlines()
                  if "=" in line and not line.startswith("#"))
    assert len(values["APP_DB_PASSWORD"]) >= 24 and values["APP_DB_PASSWORD"].isalnum()
    assert values["APP_DB_PASSWORD"] != values["POSTGRES_PASSWORD"]
