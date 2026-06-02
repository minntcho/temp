from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"
DEV_COMPOSE_SECRET_LINE = "- JWT_SECRET_KEY=${JWT_SECRET_KEY:-dev_jwt_secret_change_me}"


@pytest.mark.parametrize("env_value", [None, "", "   "])
def test_auth_service_requires_non_blank_jwt_secret_key(env_value: str | None):
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(BACKEND_ROOT), str(REPO_ROOT)])
    if env_value is None:
        env.pop("JWT_SECRET_KEY", None)
    else:
        env["JWT_SECRET_KEY"] = env_value

    result = subprocess.run(
        [sys.executable, "-c", "import services.auth_service"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "JWT_SECRET_KEY must be set" in result.stderr


def test_auth_service_imports_with_explicit_jwt_secret_key():
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(BACKEND_ROOT), str(REPO_ROOT)])
    env["JWT_SECRET_KEY"] = "explicit_test_secret"

    result = subprocess.run(
        [sys.executable, "-c", "import services.auth_service; print('auth service ok')"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "auth service ok" in result.stdout


def test_compose_backend_declares_dev_jwt_secret_key():
    assert DEV_COMPOSE_SECRET_LINE in COMPOSE_FILE.read_text(encoding="utf-8")
