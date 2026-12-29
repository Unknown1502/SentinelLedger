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


def test_no_two_services_build_the_same_image_name():
    """`up --build` builds them side by side; with Docker's containerd store the second fails "already exists"."""
    names = [service["image"] for service in services.values() if "build" in service and "image" in service]
    assert len(names) == len(set(names))


def test_ci_runs_on_a_named_runner_release():
    """`ubuntu-latest` moves to a new release, and a new Docker, without a commit here."""
    jobs = yaml.safe_load((ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8"))["jobs"]
    assert {job["runs-on"] for job in jobs.values()} == {"ubuntu-24.04"}
