from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "tools" / "import_analysis_artifacts.py"


def test_import_analysis_cli_uses_analysis_artifact_importer(monkeypatch, capsys, tmp_path):
    assert SCRIPT_PATH.exists()
    module = load_cli_module()
    fake_db = FakeSession()
    calls = {}

    def fake_session_local():
        return fake_db

    def fake_analysis_importer(db, run_dir):
        calls["db"] = db
        calls["run_dir"] = run_dir
        return SimpleNamespace(
            bundle_id="anomaly_mvp_v1_seed_1",
            validated_artifact_count=13,
            record_counts={
                "analysis_runs": 2,
                "initial_analysis_results": 8,
                "review_queue_items": 7,
            },
        )

    monkeypatch.setattr(module, "SessionLocal", fake_session_local)
    monkeypatch.setattr(module, "import_analysis_artifact_bundle", fake_analysis_importer)

    assert module.main(["--run-dir", str(tmp_path)]) == 0

    assert calls == {"db": fake_db, "run_dir": tmp_path}
    assert fake_db.closed is True
    output = capsys.readouterr().out
    assert "[OK] imported analysis artifact bundle: anomaly_mvp_v1_seed_1" in output
    assert "[OK] validated_artifacts: 13" in output
    assert "[OK] analysis_runs: 2" in output
    assert "[OK] initial_analysis_results: 8" in output
    assert "[OK] review_queue_items: 7" in output


class FakeSession:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def load_cli_module():
    module_name = "import_analysis_artifacts_cli_under_test"
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
