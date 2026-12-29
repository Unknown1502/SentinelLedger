"""Compose must run the service as the restricted database role, never as the owner (SEC-010)."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_the_service_connects_as_the_restricted_role():
    owner = services["db"]["environment"]["POSTGRES_USER"]
    url = services["api"]["environment"]["DATABASE_URL"]
    assert url.startswith("postgresql+asyncpg://sentinel_app:${APP_DB_PASSWORD") and owner != "sentinel_app"
    assert "POSTGRES_PASSWORD" not in url


def test_the_service_is_not_given_the_owner_password():
    """`env_file` hands every line of .env to the container, so the owner's must be blanked by name."""
    environment = services["api"]["environment"]
    assert environment["POSTGRES_PASSWORD"] == "" and "OWNER_DATABASE_URL" not in environment
    assert "POSTGRES_PASSWORD" not in str(services["web"])


def test_only_the_one_off_migration_uses_the_owner():
    migrate = services["migrate"]
    assert migrate["command"] == ["python", "/srv/deploy/provision_db.py"]
    assert "${POSTGRES_PASSWORD" in migrate["environment"]["OWNER_DATABASE_URL"]
    assert services["api"]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
