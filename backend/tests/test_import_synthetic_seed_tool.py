from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "tools" / "import_synthetic_seed.py"


def test_import_cli_uses_artifact_bundle_bridge(monkeypatch, capsys, tmp_path):
    module = load_cli_module()
    fake_db = FakeSession()
    calls = {}

    def fake_session_local():
        return fake_db

    def fail_legacy_importer(*args, **kwargs):
        raise AssertionError("legacy seed importer should not be called")

    def fake_artifact_importer(db, run_dir):
        calls["db"] = db
        calls["run_dir"] = run_dir
        return SimpleNamespace(
            bundle_id="review_smoke_seed_1",
            manifest_hash="abc123",
            import_policy="replace_bundle",
            import_status="IMPORTED",
            record_counts={"submissions": 2, "companies": 1},
        )

    monkeypatch.setattr(module, "SessionLocal", fake_session_local)
    monkeypatch.setattr(module, "import_synthetic_seed_run", fail_legacy_importer, raising=False)
    monkeypatch.setattr(module, "import_synthetic_artifact_bundle", fake_artifact_importer, raising=False)

    assert module.main(["--run-dir", str(tmp_path)]) == 0

    assert calls == {"db": fake_db, "run_dir": tmp_path}
    assert fake_db.closed is True
    output = capsys.readouterr().out
    assert "[OK] imported synthetic artifact bundle: review_smoke_seed_1" in output
    assert "[OK] import_status: IMPORTED" in output
    assert "[OK] import_policy: replace_bundle" in output
    assert "[OK] manifest_hash: abc123" in output
    assert "[OK] companies: 1" in output
    assert "[OK] submissions: 2" in output


def test_import_cli_description_names_artifact_bundle_manifest_jsonl():
    module = load_cli_module()

    parser = module.build_parser()

    assert parser.description is not None
    assert "synthetic artifact bundle" in parser.description
    assert "manifest JSONL" in parser.description
    assert "DB seed run" not in parser.description


class FakeSession:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def load_cli_module():
    module_name = "import_synthetic_seed_cli_under_test"
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
