from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import AnalysisReviewQueueItem, AnalysisRun, InitialAnalysisResult, ValidationLog
from routes.auth import get_current_user
from routes.pcf import router


def test_pcf_submission_creates_analysis_runtime_rows():
    session = make_session()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    response = client.post(
        "/api/pcf/calculate",
        json={
            "reporting_month": "2026-06",
            "rawInputMaterial": "mystery laminate",
            "totalFactoryPower": 12000,
            "totalFactoryOutput": 1000,
            "targetLineOutput": 100,
            "lineRetentionTime": 24,
            "allocationMethod": "PHYSICAL_MASS",
        },
    )

    assert response.status_code == 200
    assert response.json()["data"]["analysis_run_id"] == "AR-0001"
    assert session.query(ValidationLog).count() == 2

    analysis_run = session.query(AnalysisRun).one()
    assert analysis_run.synthetic_bundle_id == "pcf_runtime"
    assert analysis_run.analysis_run_id == "AR-0001"
    assert analysis_run.artifact_run_id == "pcf-submission-1"
    assert analysis_run.profile_name == "pcf_submission"
    assert analysis_run.input_source == "pcf_calculate"
    assert analysis_run.status == "COMPLETED"

    initial_results = session.query(InitialAnalysisResult).order_by(InitialAnalysisResult.initial_result_id).all()
    assert [row.initial_result_id for row in initial_results] == ["IAR-0001", "IAR-0002"]
    assert {row.reason_code for row in initial_results} == {"evidence_required", "numeric_outlier"}

    material_result = next(row for row in initial_results if row.reason_code == "evidence_required")
    assert material_result.analysis_run_id == "AR-0001"
    assert material_result.target_type == "activity_data"
    assert material_result.target_id == "ACT-1:activity_data.raw_input"
    assert material_result.metric == "activity_data.raw_input"
    assert material_result.raw_value == "mystery laminate"
    assert material_result.auto_status == "AUTO_BLOCKED"

    queue_items = session.query(AnalysisReviewQueueItem).order_by(AnalysisReviewQueueItem.queue_item_id).all()
    assert [row.queue_item_id for row in queue_items] == ["RQ-0001", "RQ-0002"]
    assert {row.item_type for row in queue_items} == {"MATERIAL_REVIEW", "ANOMALY_REVIEW"}
    assert {row.review_status for row in queue_items} == {"UNREVIEWED"}
    assert {row.resolution_status for row in queue_items} == {"OPEN"}

    initial_results_by_id = {row.initial_result_id: row for row in initial_results}
    queue_items_by_metric = {
        initial_results_by_id[row.initial_result_id].metric: row for row in queue_items
    }
    validation_logs = session.query(ValidationLog).order_by(ValidationLog.log_id).all()
    validation_logs_by_field = {
        json.loads(row.rfi_template_draft)["field_path"]: row for row in validation_logs
    }

    assert {row.synthetic_bundle_id for row in validation_logs} == {"pcf_runtime"}
    assert {row.analysis_run_id for row in validation_logs} == {"AR-0001"}
    assert (
        validation_logs_by_field["activity_data.raw_input"].queue_item_id
        == queue_items_by_metric["activity_data.raw_input"].queue_item_id
    )
    assert (
        validation_logs_by_field["activity_data.total_power"].queue_item_id
        == queue_items_by_metric["activity_data.total_power"].queue_item_id
    )


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def fake_supplier_user():
    class Company:
        tier_level = 1

    class User:
        company_id = 101
        company = Company()

    return User()
