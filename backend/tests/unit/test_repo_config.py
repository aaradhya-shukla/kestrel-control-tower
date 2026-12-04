"""Config files that otherwise only fail on GitHub or in Docker."""

import yaml

from app.core.config import REPO_ROOT


def test_ci_workflow_parses_and_has_both_jobs():
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    assert set(workflow["jobs"]) == {"test", "frontend", "docker"}
    frontend_steps = " ".join(s.get("run", "") for s in workflow["jobs"]["frontend"]["steps"])
    assert "npm run typecheck" in frontend_steps and "npm run build" in frontend_steps
    docker_steps = " ".join(s.get("run", "") for s in workflow["jobs"]["docker"]["steps"])
    assert "docker/partner-api.Dockerfile" in docker_steps
    assert "docker/app.Dockerfile" in docker_steps


def test_compose_file_parses_and_app_does_not_wait_for_partner_api():
    compose = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text())
    assert set(compose["services"]) == {"partner-api", "app"}
    assert "depends_on" not in compose["services"]["app"]
    assert compose["services"]["app"]["environment"]["PARTNER_API_URL"] == "http://partner-api:8088"


def test_host_ports_come_from_env_with_defaults():
    services = yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text())["services"]
    assert services["app"]["ports"] == ["${APP_PORT:-8000}:8000"]
    assert services["partner-api"]["ports"] == ["${PARTNER_API_PORT:-8088}:8088"]


def test_partner_api_requirements_are_pinned_to_the_lock():
    """A fresh partner-api build must not pull newer dependencies than the app is tested with."""
    import tomllib

    lock = tomllib.loads((REPO_ROOT / "backend" / "uv.lock").read_text())
    locked = {p["name"].lower().replace("_", "-"): p["version"] for p in lock["package"]}
    reqs = (REPO_ROOT / "docker" / "partner-api.requirements.txt").read_text().splitlines()
    pins = dict(line.split("==") for line in reqs if line and not line.startswith("#"))
    assert {"fastapi", "uvicorn", "starlette", "opentelemetry-api"} <= set(pins)
    for name, version in pins.items():
        assert locked[name.lower().replace("_", "-")] == version, name
