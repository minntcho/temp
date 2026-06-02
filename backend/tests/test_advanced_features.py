import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from database.connection import Base
from database.models import AcceptedEmission, Product, ProductStructure, Submission, ActivityData, Company
from services.rollup_service import RollupService
from services.proxy_service import ProxyService
from database.schemas import SubmissionResponse
from datetime import datetime, timedelta

# 테스트용 DB 세션 설정 (In-memory SQLite 권장)
@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)

def test_rollup_logic(db_session: Session):
    """1. 계층형 롤업 엔진 테스트"""
    # 데이터 세팅: 상위 제품(A) -> 하위 부품(B, C)
    prod_a = Product(product_name="Battery Pack")
    prod_b = Product(product_name="Cell")
    prod_c = Product(product_name="Case")
    db_session.add_all([prod_a, prod_b, prod_c])
    db_session.flush()

    # BOM 구조: Pack(A) = 10 * Cell(B) + 1 * Case(C)
    struct1 = ProductStructure(parent_product_id=prod_a.product_id, child_product_id=prod_b.product_id, quantity=10)
    struct2 = ProductStructure(parent_product_id=prod_a.product_id, child_product_id=prod_c.product_id, quantity=1)
    db_session.add_all([struct1, struct2])

    # 탄소 배출량 세팅
    sub_a = Submission(product_id=prod_a.product_id, reporting_month="2026-06", total_tco2eq=5.0, workflow_status="ACCEPTED")
    sub_b = Submission(product_id=prod_b.product_id, reporting_month="2026-06", total_tco2eq=2.0, workflow_status="ACCEPTED")
    sub_c = Submission(product_id=prod_c.product_id, reporting_month="2026-06", total_tco2eq=1.0, workflow_status="ACCEPTED")
    db_session.add_all([sub_a, sub_b, sub_c])
    db_session.flush()
    db_session.add_all(
        [
            make_accepted_emission("AE-1001", sub_a),
            make_accepted_emission("AE-1002", sub_b),
            make_accepted_emission("AE-1003", sub_c),
        ]
    )
    db_session.commit()

    # Roll-up 계산: 5.0 (A자체) + (2.0 * 10) + (1.0 * 1) = 26.0
    result = RollupService.calculate_rollup(db_session, prod_a.product_id)
    assert result == 26.0


def make_accepted_emission(accepted_emission_id: str, submission: Submission) -> AcceptedEmission:
    return AcceptedEmission(
        accepted_emission_id=accepted_emission_id,
        sub_id=submission.sub_id,
        product_id=submission.product_id,
        company_id=submission.company_id,
        reporting_month=submission.reporting_month,
        value_tco2eq=submission.total_tco2eq,
        value_source="test_reviewed_value",
        source_authority="AnalysisReviewEvent+AnalysisAppliedResult",
        accepted_by="buyer-admin@local",
        accepted_at=f"{submission.reporting_month}-01T10:00:00",
        acceptance_basis={"test": True},
        lifecycle_status="CREATED",
        version=1,
    )

def test_proxy_allocation(db_session: Session):
    """2. Proxy 자동 할당 테스트"""
    # 마감 기한이 지난 미제출 건 생성
    past_date = datetime.utcnow() - timedelta(days=1)
    prod = Product(product_name="Anode")
    db_session.add(prod)
    db_session.flush()
    
    sub = Submission(product_id=prod.product_id, reporting_month="2026-06", workflow_status="DRAFT", deadline=past_date)
    db_session.add(sub)
    db_session.commit()

    # 스케줄러 실행
    ProxyService.run_proxy_allocation(db_session)
    
    # 결과 확인
    db_session.refresh(sub)
    assert sub.workflow_status == "ACCEPTED"
    assert sub.is_proxy is True
    assert sub.total_tco2eq == 1.5000

def test_edc_masking_schema():
    """3. EDC 데이터 마스킹(EDC) 스키마 테스트"""
    # 가상 데이터 생성
    class MockActivity:
        act_id = 1
        raw_input = "Aluminum"
        normalized_material = "Aluminum Sheet"
        raw_input_data = 500.5
        total_power = 1200.0

    class MockSubmission:
        sub_id = 101
        reporting_month = "2026-06"
        workflow_status = "ACCEPTED"
        dqr_level = "High"
        total_tco2eq = 45.5
        is_proxy = False
        activities = [MockActivity()]

    # Case 1: 원청사(Tier 0) 조회 시 마스킹 발생 확인
    masked_res = SubmissionResponse.from_orm_with_masking(MockSubmission(), tier_level=0)
    assert masked_res.activities[0].raw_input_data == 0.0
    assert masked_res.activities[0].total_power == 0.0

    # Case 2: 협력사(Tier 1) 조회 시 원본 데이터 유지 확인
    original_res = SubmissionResponse.from_orm_with_masking(MockSubmission(), tier_level=1)
    assert original_res.activities[0].raw_input_data == 500.5
    assert original_res.activities[0].total_power == 1200.0
