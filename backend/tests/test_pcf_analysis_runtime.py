from __future__ import annotations

import json
import re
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
from database.models import (
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
    SubmissionAnalysisQueueLink,
    ValidationLog,
    XResolutionTask,
)
from routes.auth import get_current_user
from routes.pcf import router


def test_pcf_submit_creates_runtime_analysis_and_bridge():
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
    analysis_run_id = response.json()["data"]["analysis_run_id"]
    assert_runtime_id(analysis_run_id, "AR")
    assert session.query(ValidationLog).count() == 2
    assert session.query(SubmissionAnalysisQueueLink).count() == 2

    analysis_run = session.query(AnalysisRun).one()
    assert analysis_run.synthetic_bundle_id == "pcf_runtime"
    assert analysis_run.analysis_run_id == analysis_run_id
    assert analysis_run.artifact_run_id == "pcf-submission-1"
    assert analysis_run.profile_name == "pcf_submission"
    assert analysis_run.input_source == "pcf_calculate"
    assert analysis_run.status == "COMPLETED"

    initial_results = session.query(InitialAnalysisResult).order_by(InitialAnalysisResult.initial_result_id).all()
    assert len(initial_results) == 2
    assert {row.initial_result_id for row in initial_results}
    for row in initial_results:
        assert_runtime_id(row.initial_result_id, "IAR")
    assert {row.reason_code for row in initial_results} == {"evidence_required", "numeric_outlier"}

    material_result = next(row for row in initial_results if row.reason_code == "evidence_required")
    assert material_result.analysis_run_id == analysis_run_id
    assert material_result.target_type == "activity_data"
    assert material_result.target_id == "ACT-1:activity_data.raw_input"
    assert material_result.metric == "activity_data.raw_input"
    assert material_result.raw_value == "mystery laminate"
    assert material_result.auto_status == "AUTO_BLOCKED"

    queue_items = session.query(AnalysisReviewQueueItem).order_by(AnalysisReviewQueueItem.queue_item_id).all()
    assert len(queue_items) == 2
    for row in queue_items:
        assert_runtime_id(row.queue_item_id, "RQ")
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
    direct_links = session.query(SubmissionAnalysisQueueLink).order_by(SubmissionAnalysisQueueLink.link_id).all()
    direct_links_by_field = {row.field_path: row for row in direct_links}

    assert {row.synthetic_bundle_id for row in validation_logs} == {"pcf_runtime"}
    assert {row.analysis_run_id for row in validation_logs} == {analysis_run_id}
    assert {row.sub_id for row in direct_links} == {1}
    assert {row.act_id for row in direct_links} == {1}
    assert {row.synthetic_bundle_id for row in direct_links} == {"pcf_runtime"}
    assert {row.analysis_run_id for row in direct_links} == {analysis_run_id}
    assert {row.source for row in direct_links} == {"pcf_runtime"}
    assert set(direct_links_by_field) == {"activity_data.raw_input", "activity_data.total_power"}
    assert (
        direct_links_by_field["activity_data.raw_input"].queue_item_id
        == queue_items_by_metric["activity_data.raw_input"].queue_item_id
    )
    assert (
        direct_links_by_field["activity_data.total_power"].queue_item_id
        == queue_items_by_metric["activity_data.total_power"].queue_item_id
    )
    assert (
        direct_links_by_field["activity_data.raw_input"].initial_result_id
        == queue_items_by_metric["activity_data.raw_input"].initial_result_id
    )
    assert (
        direct_links_by_field["activity_data.total_power"].initial_result_id
        == queue_items_by_metric["activity_data.total_power"].initial_result_id
    )
    assert (
        validation_logs_by_field["activity_data.raw_input"].queue_item_id
        == queue_items_by_metric["activity_data.raw_input"].queue_item_id
    )
    assert (
        validation_logs_by_field["activity_data.total_power"].queue_item_id
        == queue_items_by_metric["activity_data.total_power"].queue_item_id
    )

    x_tasks = session.query(XResolutionTask).order_by(XResolutionTask.task_id).all()
    assert len(x_tasks) == 1
    material_task = x_tasks[0]
    assert material_task.synthetic_bundle_id == "pcf_runtime"
    assert_runtime_id(material_task.task_id, "XRT")
    assert material_task.x_type == "material"
    assert material_task.raw_value == "mystery laminate"
    assert material_task.target_governance_id_type == "material_id"
    assert material_task.program_status == "failed"
    assert material_task.failure_reason == "evidence_required"
    assert material_task.candidate_count == 0
    assert material_task.ai_recommendation == "recommended"
    assert material_task.ai_request_status == "not_requested"
    assert material_task.review_status == "pending"
    assert material_task.apply_status == "not_applied"
    assert material_task.impact_level == "medium"
    assert material_task.analysis_run_id == analysis_run_id
    assert material_task.queue_item_id == queue_items_by_metric["activity_data.raw_input"].queue_item_id
    assert material_task.validation_log_id == validation_logs_by_field["activity_data.raw_input"].log_id
    assert material_task.input_snapshot_schema_version == "x_resolution_packet_input_snapshot.v1"
    assert len(material_task.input_snapshot_hash_sha256) == 64
    input_snapshot = json.loads(material_task.input_snapshot_json)
    assert input_snapshot["review_item"]["field_path"] == "activity_data.raw_input"
    assert input_snapshot["raw_input"]["raw_value"] == "mystery laminate"


def test_pcf_submission_skips_x_resolution_for_resolved_material_alias():
    session = make_session()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    response = client.post(
        "/api/pcf/calculate",
        json={
            "reporting_month": "2026-07",
            "rawInputMaterial": "铝板",
            "totalFactoryPower": 12,
            "totalFactoryOutput": 1000,
            "targetLineOutput": 100,
            "lineRetentionTime": 24,
            "allocationMethod": "PHYSICAL_MASS",
        },
    )

    assert response.status_code == 200
    assert session.query(ValidationLog).count() == 1
    assert session.query(SubmissionAnalysisQueueLink).count() == 1
    assert session.query(XResolutionTask).count() == 0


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


def assert_runtime_id(value: str, prefix: str) -> None:
    assert re.fullmatch(rf"{prefix}-[0-9a-f]{{16}}", value)
