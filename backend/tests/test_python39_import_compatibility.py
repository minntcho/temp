from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"


def _python39_command() -> list[str]:
    if sys.version_info[:2] == (3, 9):
        return [sys.executable]

    candidates = []
    if shutil.which("py"):
        candidates.append(["py", "-3.9"])
    if shutil.which("python3.9"):
        candidates.append(["python3.9"])

    for candidate in candidates:
        probe = subprocess.run(
            candidate + ["-c", "import sys; print(sys.version_info[:2])"],
            capture_output=True,
            text=True,
        )
        if probe.returncode == 0:
            return candidate

    pytest.skip("Python 3.9 interpreter is not available for import compatibility smoke test")


def test_backend_security_modules_import_under_python39():
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(BACKEND_ROOT), str(REPO_ROOT)])

    result = subprocess.run(
        _python39_command()
        + [
            "-c",
            (
                "import security.principal; "
                "import routes.auth; "
                "import security.authz"
            ),
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
