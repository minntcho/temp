from sqlalchemy import Column, Integer, String, Float, ForeignKey, Boolean, DateTime, Text, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
import json
from .connection import Base

# 1. 기업 테이블 (Companies)
class Company(Base):
    __tablename__ = "companies"
    
    company_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    company_name = Column(String(100), nullable=False)
    tier_level = Column(Integer, default=1) # 0: 원청사, 1: 1차, 2: 2차
    synthetic_bundle_id = Column(String(100), index=True, nullable=True)

    users = relationship("User", back_populates="company")
    submissions = relationship("Submission", back_populates="company")
    sites = relationship("Site", back_populates="company")  # [P6]

# 2. 권한 테이블 (Roles)
class Role(Base):
    __tablename__ = "roles"
    
    role_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    role_name = Column(String(50), unique=True, nullable=False) # 'Buyer Admin', 'Supplier Admin', 'Operator'

# 3. 사용자 테이블 (Users)
class User(Base):
    __tablename__ = "users"
    
    user_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.company_id"))
    role_id = Column(Integer, ForeignKey("roles.role_id"))
    is_active = Column(Boolean, default=True)
    
    company = relationship("Company", back_populates="users")
    role = relationship("Role")  # [P9] RBAC 관계

# 4. 제품 테이블 (Products)
class Product(Base):
    __tablename__ = "products"
    
    product_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    product_name = Column(String(100), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.company_id"))
    synthetic_bundle_id = Column(String(100), index=True, nullable=True)

    submissions = relationship("Submission", back_populates="product")

# 5. BOM (Product Structure) 테이블 - 계층형 Roll-up용
class ProductStructure(Base):
    __tablename__ = "product_structures"
    
    struct_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    parent_product_id = Column(Integer, ForeignKey("products.product_id"))
    child_product_id = Column(Integer, ForeignKey("products.product_id"))
    quantity = Column(Float, default=1.0) # 상위 제품 1단위당 소요되는 하위 제품 수량

    # [P10] 질량 정합성 및 수율 표현 확장
    required_mass_ton = Column(Float, nullable=True) # BOM 요구 질량 (ton)
    yield_loss_rate = Column(Float, default=0.0)     # 수율 Loss 비율 (0.05 = 5%)

# 6. PCF 제출 테이블 (Submissions)
class Submission(Base):
    __tablename__ = "submissions"
    
    sub_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.company_id"))
    product_id = Column(Integer, ForeignKey("products.product_id"))
    
    # [P1·P6] 캠페인 및 사업장 귀속
    campaign_id = Column(Integer, ForeignKey("campaigns.campaign_id"), nullable=True)
    site_id = Column(Integer, ForeignKey("sites.site_id"), nullable=True)
    
    # [P8] 상태값 및 DQR 표준화
    workflow_status = Column(String(20), default="DRAFT") # DRAFT, SUBMITTED, ACCEPTED, RFI_REQUESTED, OVERDUE
    dqr_level = Column(String(10), default="High")       # Proxy, Low, Medium, High
    dqr_reason = Column(String(255), nullable=True)      # 등급 판정 근거
    rfi_reason = Column(Text, nullable=True)
    
    # [P3·P4·P5] 제출 타입 및 할당 방식 분기
    submission_type = Column(String(20), default="ACTIVITY") # ACTIVITY, EPD, COMPOSITION, PROXY
    allocation_method = Column(String(20), nullable=True)    # PHYSICAL_MASS, PHYSICAL_MASS_TIME, ECONOMIC, DIRECT
    
    total_tco2eq = Column(Float, default=0.0)
    reporting_month = Column(String(7), nullable=False) # "YYYY-MM" 형식
    deadline = Column(DateTime)
    is_proxy = Column(Boolean, default=False)
    factor_snapshot = Column(JSON, nullable=True) # WORM: 계산 시점 EF 박제
    synthetic_bundle_id = Column(String(100), index=True, nullable=True)

    company = relationship("Company", back_populates="submissions")
    product = relationship("Product", back_populates="submissions")
    campaign = relationship("Campaign", back_populates="submissions")
    site = relationship("Site")
    activities = relationship("ActivityData", back_populates="submission")
    audit_trail = relationship("AuditTrail", back_populates="submission", uselist=False)
    validation_logs = relationship("ValidationLog", back_populates="submission")
    epd_certificate = relationship("EpdCertificate", back_populates="submission", uselist=False)
    composition_recipes = relationship("CompositionRecipe", back_populates="submission")

# 7. 활동 데이터 테이블 (ActivityData)
class ActivityData(Base):
    __tablename__ = "activity_data"
    
    act_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"))
    raw_input = Column(String(100))
    normalized_material = Column(String(100))
    raw_input_data = Column(Float) # 실제 투입량
    total_power = Column(Float)    # 실제 전력량
    
    # [P3] LNG 및 할당률 확장
    total_lng = Column(Float, nullable=True)     # LNG 사용량 (Nm3)
    allocated_ratio = Column(Float, nullable=True) # 도출된 할당률 (%)
    
    synthetic_bundle_id = Column(String(100), index=True, nullable=True)
    submission = relationship("Submission", back_populates="activities")
    lines = relationship("ActivityLine", back_populates="activity")

# 8. 라인별 활동 데이터 (Activity Lines) - [P3]
class ActivityLine(Base):
    __tablename__ = "activity_lines"
    
    line_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    act_id = Column(Integer, ForeignKey("activity_data.act_id"))
    line_name = Column(String(50))   # "Line A"
    is_target = Column(Boolean, default=False)
    mass_ton = Column(Float)         # 질량
    retention_h = Column(Float, nullable=True) # 체류시간
    weight = Column(Float, nullable=True)      # 가중치 (mass * time)
    
    activity = relationship("ActivityData", back_populates="lines")

# 9. 캠페인 테이블 (Campaigns) - [P1]
class Campaign(Base):
    __tablename__ = "campaigns"
    
    campaign_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    campaign_code = Column(String(50), unique=True) # "CMP-2025-ANNUAL-001"
    target_sku = Column(String(50))                # "EV-Pouch-Gen3"
    target_qty = Column(Integer)                   # 100,000
    pack_capacity_kwh = Column(Float, default=75.0)
    site_id = Column(Integer, ForeignKey("sites.site_id"), nullable=True)
    deadline = Column(DateTime)
    status = Column(String(20), default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    site = relationship("Site")
    submissions = relationship("Submission", back_populates="campaign")

# 10. 배출계수 테이블 (Emission Factors) - [P2]
class EmissionFactor(Base):
    __tablename__ = "emission_factors"
    
    ef_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String(50), unique=True) # "ELEC_KR"
    category = Column(String(30))          # electricity, fuel, proxy, mineral
    value = Column(Float, nullable=False)  # 0.478 등
    unit = Column(String(30))              # tCO2eq/MWh 등
    region = Column(String(20), default="KR")
    source = Column(String(100))           # "IEA 2024"
    valid_from = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

# 11. 사업장 테이블 (Sites) - [P6]
class Site(Base):
    __tablename__ = "sites"
    
    site_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.company_id"))
    site_name = Column(String(100))   # "오창 1공장"
    is_active = Column(Boolean, default=True)
    note = Column(String(255), nullable=True)
    
    synthetic_bundle_id = Column(String(100), index=True, nullable=True)
    company = relationship("Company", back_populates="sites")

# 12. EPD 인증서 테이블 (Epd Certificates) - [P4]
class EpdCertificate(Base):
    __tablename__ = "epd_certificates"
    
    epd_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"), unique=True)
    file_path = Column(String(255))
    issuer = Column(String(100))
    valid_until = Column(DateTime)
    boundary = Column(String(50))
    epd_ef = Column(Float)
    
    submission = relationship("Submission", back_populates="epd_certificate")

# 13. 화학 조성 레시피 테이블 (Composition Recipes) - [P5]
class CompositionRecipe(Base):
    __tablename__ = "composition_recipes"
    
    recipe_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"))
    mineral = Column(String(20))   # "Ni", "Co", "Mn"
    ratio = Column(Float)          # 0.8, 0.1, 0.1
    mineral_ef = Column(Float)
    
    submission = relationship("Submission", back_populates="composition_recipes")

# 14. WORM 기반 감사 기록 (Audit Trail)
class AuditTrail(Base):
    __tablename__ = "audit_trail"
    
    audit_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"), unique=True)
    snapshot_json = Column(Text, nullable=False)
    applied_ef = Column(Text, nullable=False)
    payload_hash_sha256 = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    submission = relationship("Submission", back_populates="audit_trail")

# 15. AI 검증 및 Rule-DB 로그 (Validation Logs)
class ValidationLog(Base):
    __tablename__ = "validation_logs"
    
    log_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"))
    raw_input = Column(String(100))
    ai_suggestion = Column(String(100))
    rfi_template_draft = Column(Text)
    status = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    synthetic_bundle_id = Column(String(100), index=True, nullable=True)
    analysis_run_id = Column(String(32), index=True, nullable=True)
    queue_item_id = Column(String(32), index=True, nullable=True)
    submission = relationship("Submission", back_populates="validation_logs")

class SyntheticImportBatch(Base):
    __tablename__ = "synthetic_import_batches"

    bundle_id = Column(String(100), primary_key=True, index=True)
    manifest_hash = Column(String(64), nullable=False)
    import_policy = Column(String(50), nullable=False)
    import_status = Column(String(20), nullable=False)
    imported_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    row_counts = Column(JSON, nullable=False)
    error_summary = Column(Text, nullable=True)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    analysis_run_id = Column(String(32), primary_key=True, index=True)
    artifact_run_id = Column(String(100), nullable=False)
    profile_name = Column(String(100), nullable=False)
    input_source = Column(String(50), nullable=False)
    started_at = Column(String(32), nullable=False)
    finished_at = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False)


class InitialAnalysisResult(Base):
    __tablename__ = "initial_analysis_results"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    initial_result_id = Column(String(32), primary_key=True, index=True)
    analysis_run_id = Column(String(32), index=True, nullable=False)
    target_type = Column(String(50), nullable=False)
    target_id = Column(String(100), nullable=False)
    raw_value = Column(String(100), nullable=True)
    normalized_value = Column(String(100), nullable=True)
    metric = Column(String(100), nullable=False)
    auto_status = Column(String(32), nullable=False)
    score = Column(Float, nullable=True)
    severity = Column(String(32), nullable=False)
    reason_code = Column(String(100), nullable=False)
    proxy_used = Column(Boolean, default=False, nullable=False)
    proxy_value = Column(String(100), nullable=True)
    proxy_reason = Column(String(100), nullable=True)
    created_at = Column(String(32), nullable=False)


class AnalysisReviewQueueItem(Base):
    __tablename__ = "analysis_review_queue_items"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    queue_item_id = Column(String(32), primary_key=True, index=True)
    analysis_run_id = Column(String(32), index=True, nullable=False)
    initial_result_id = Column(String(32), index=True, nullable=False)
    target_type = Column(String(50), nullable=False)
    target_id = Column(String(100), nullable=False)
    item_type = Column(String(50), nullable=False)
    auto_status = Column(String(32), nullable=False)
    review_status = Column(String(32), nullable=False)
    resolution_status = Column(String(32), nullable=False)
    assigned_to = Column(String(100), nullable=True)
    created_at = Column(String(32), nullable=False)


class SubmissionAnalysisQueueLink(Base):
    __tablename__ = "submission_analysis_queue_links"
    __table_args__ = (
        UniqueConstraint(
            "sub_id",
            "synthetic_bundle_id",
            "analysis_run_id",
            "queue_item_id",
            name="uq_submission_analysis_queue_links_queue_item",
        ),
    )

    link_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"), index=True, nullable=False)
    act_id = Column(Integer, ForeignKey("activity_data.act_id"), index=True, nullable=True)
    synthetic_bundle_id = Column(String(100), index=True, nullable=False)
    analysis_run_id = Column(String(32), index=True, nullable=False)
    initial_result_id = Column(String(32), index=True, nullable=False)
    queue_item_id = Column(String(32), index=True, nullable=False)
    field_path = Column(String(100), nullable=False)
    source = Column(String(50), nullable=False)
    created_at = Column(String(32), nullable=False)


class AnalysisReviewEvent(Base):
    __tablename__ = "analysis_review_events"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    review_event_id = Column(String(32), primary_key=True, index=True)
    analysis_run_id = Column(String(32), index=True, nullable=False)
    queue_item_id = Column(String(32), index=True, nullable=False)
    reviewer_id = Column(String(100), nullable=False)
    action = Column(String(60), nullable=False)
    review_status = Column(String(40), nullable=False)
    resolution_status = Column(String(40), nullable=False)
    review_reason = Column(String(120), nullable=True)
    comment = Column(Text, nullable=True)
    created_at = Column(String(32), nullable=False)


class AnalysisAppliedResult(Base):
    __tablename__ = "analysis_applied_results"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    applied_id = Column(String(32), primary_key=True, index=True)
    review_event_id = Column(String(32), index=True, nullable=True)
    analysis_run_id = Column(String(32), index=True, nullable=False)
    queue_item_id = Column(String(32), index=True, nullable=False)
    initial_result_id = Column(String(32), index=True, nullable=False)
    applied_value = Column(String(100), nullable=True)
    applied_unit = Column(String(40), nullable=True)
    applied_policy = Column(String(80), nullable=False)
    applied_by = Column(String(100), nullable=False)
    applied_at = Column(String(32), nullable=False)


class AcceptedEmission(Base):
    __tablename__ = "accepted_emissions"

    accepted_emission_id = Column(String(32), primary_key=True, index=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"), index=True, nullable=False)
    product_id = Column(Integer, ForeignKey("products.product_id"), index=True, nullable=True)
    company_id = Column(Integer, ForeignKey("companies.company_id"), index=True, nullable=True)
    reporting_month = Column(String(7), index=True, nullable=False)
    value_tco2eq = Column(Float, nullable=False)
    value_source = Column(String(80), nullable=False)
    source_authority = Column(String(120), nullable=False)
    accepted_by = Column(String(100), nullable=False)
    accepted_at = Column(String(32), nullable=False)
    acceptance_basis = Column(JSON, nullable=False)
    lifecycle_status = Column(String(40), default="CREATED", nullable=False)
    version = Column(Integer, default=1, nullable=False)


class RollupSnapshot(Base):
    __tablename__ = "rollup_snapshots"

    snapshot_id = Column(String(32), primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.product_id"), index=True, nullable=False)
    owner_org_id = Column(Integer, ForeignKey("companies.company_id"), index=True, nullable=True)
    reporting_period = Column(String(7), index=True, nullable=False)
    total_tco2eq = Column(Float, nullable=False)
    direct_combustion_tco2eq = Column(Float, default=0.0, nullable=False)
    purchased_energy_tco2eq = Column(Float, default=0.0, nullable=False)
    upstream_embodied_tco2eq = Column(Float, default=0.0, nullable=False)
    proxy_estimated_tco2eq = Column(Float, default=0.0, nullable=False)
    status = Column(String(40), default="DRAFT", nullable=False)
    created_by = Column(String(100), nullable=False)
    created_at = Column(String(32), nullable=False)
    status_changed_by = Column(String(100), nullable=True)
    status_changed_at = Column(String(32), nullable=True)


class RollupSnapshotItem(Base):
    __tablename__ = "rollup_snapshot_items"

    snapshot_item_id = Column(String(32), primary_key=True, index=True)
    snapshot_id = Column(String(32), ForeignKey("rollup_snapshots.snapshot_id"), index=True, nullable=False)
    accepted_emission_id = Column(String(32), ForeignKey("accepted_emissions.accepted_emission_id"), index=True, nullable=False)
    product_id = Column(Integer, ForeignKey("products.product_id"), index=True, nullable=False)
    source_org_id = Column(Integer, ForeignKey("companies.company_id"), index=True, nullable=True)
    bom_edge_id = Column(String(32), nullable=True)
    bom_quantity = Column(Float, nullable=False)
    bom_unit = Column(String(40), nullable=False)
    scaled_value_tco2eq = Column(Float, nullable=False)
    bucket = Column(String(80), nullable=False)
    included_by = Column(String(100), nullable=False)
    included_at = Column(String(32), nullable=False)


class RollupSnapshotStatusEvent(Base):
    __tablename__ = "rollup_snapshot_status_events"

    event_id = Column(String(32), primary_key=True, index=True)
    snapshot_id = Column(String(32), ForeignKey("rollup_snapshots.snapshot_id"), index=True, nullable=False)
    from_status = Column(String(40), nullable=False)
    to_status = Column(String(40), nullable=False)
    actor = Column(String(100), nullable=False)
    reason = Column(Text, nullable=True)
    replacement_snapshot_id = Column(String(32), ForeignKey("rollup_snapshots.snapshot_id"), index=True, nullable=True)
    created_at = Column(String(32), nullable=False)


class DecisionReceipt(Base):
    __tablename__ = "decision_receipts"

    decision_receipt_id = Column(String(32), primary_key=True, index=True)
    status_event_id = Column(
        String(32),
        ForeignKey("rollup_snapshot_status_events.event_id"),
        unique=True,
        index=True,
        nullable=False,
    )
    action = Column(String(80), nullable=False)
    subject_type = Column(String(80), nullable=False)
    subject_id = Column(String(64), index=True, nullable=False)
    actor_user_id = Column(String(100), nullable=False)
    actor_company_id = Column(Integer, ForeignKey("companies.company_id"), index=True, nullable=True)
    outcome = Column(String(40), nullable=False)
    input_payload_schema_version = Column(String(80), nullable=False)
    input_payload_hash = Column(String(64), nullable=False)
    result_payload_schema_version = Column(String(80), nullable=False)
    result_payload_hash = Column(String(64), nullable=False)
    policy_bundle_hash = Column(String(64), nullable=True)
    action_gate_hash = Column(String(64), nullable=True)
    reproducibility_level = Column(String(80), nullable=False)
    created_at = Column(String(32), nullable=False)


class DecisionAttempt(Base):
    __tablename__ = "decision_attempts"

    decision_attempt_id = Column(String(32), primary_key=True, index=True)
    action = Column(String(80), nullable=False)
    subject_type = Column(String(80), nullable=False)
    subject_id = Column(String(64), index=True, nullable=False)
    actor_user_id = Column(String(100), nullable=False)
    actor_company_id = Column(Integer, ForeignKey("companies.company_id"), index=True, nullable=True)
    outcome = Column(String(40), nullable=False)
    deny_stage = Column(String(40), nullable=False)
    deny_reason = Column(String(80), nullable=False)
    request_path = Column(String(255), nullable=False)
    request_method = Column(String(12), nullable=False)
    created_at = Column(String(32), nullable=False)


class XResolutionTask(Base):
    __tablename__ = "x_resolution_tasks"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    task_id = Column(String(32), primary_key=True, index=True)
    x_type = Column(String(50), nullable=False)
    raw_value = Column(String(100), nullable=True)
    target_governance_id_type = Column(String(50), nullable=False)
    program_status = Column(String(32), nullable=False)
    failure_reason = Column(String(80), nullable=False)
    candidate_count = Column(Integer, default=0, nullable=False)
    ai_recommendation = Column(String(40), nullable=False)
    ai_request_status = Column(String(40), nullable=False)
    review_status = Column(String(40), nullable=False)
    apply_status = Column(String(40), nullable=False)
    impact_level = Column(String(20), nullable=False)
    analysis_run_id = Column(String(32), index=True, nullable=False)
    queue_item_id = Column(String(32), index=True, nullable=False)
    validation_log_id = Column(Integer, ForeignKey("validation_logs.log_id"), index=True, nullable=True)
    input_snapshot_schema_version = Column(String(80), nullable=True)
    input_snapshot_json = Column(Text, nullable=True)
    input_snapshot_hash_sha256 = Column(String(64), nullable=True)
    created_at = Column(String(32), nullable=False)


class AiAssistRequest(Base):
    __tablename__ = "ai_assist_requests"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    request_id = Column(String(32), primary_key=True, index=True)
    task_id = Column(String(32), index=True, nullable=False)
    target_type = Column(String(50), nullable=False)
    purpose = Column(String(80), nullable=False)
    requested_by = Column(String(100), nullable=False)
    requested_at = Column(String(32), nullable=False)
    input_snapshot_id = Column(String(64), nullable=False)
    status = Column(String(40), nullable=False)
    model_version = Column(String(80), nullable=False)
    prompt_version = Column(String(80), nullable=False)
    stale_reason = Column(String(120), nullable=True)


class AiAssistResult(Base):
    __tablename__ = "ai_assist_results"

    synthetic_bundle_id = Column(String(100), primary_key=True, index=True)
    result_id = Column(String(32), primary_key=True, index=True)
    request_id = Column(String(32), index=True, nullable=False)
    task_id = Column(String(32), index=True, nullable=False)
    completed_at = Column(String(32), nullable=False)
    recommended_action = Column(String(80), nullable=False)
    candidate_ranking = Column(JSON, nullable=False)
    evidence_backed_findings = Column(JSON, nullable=False)
    inferences = Column(JSON, nullable=False)
    missing_information = Column(JSON, nullable=False)
    rfi_draft = Column(Text, nullable=True)
    warnings = Column(JSON, nullable=False)
