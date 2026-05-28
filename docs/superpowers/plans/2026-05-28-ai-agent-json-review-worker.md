# AI Agent JSON Review Worker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 제출자가 어떤 UI/파일/API 형태로 데이터를 넣든, 서버가 canonical JSON으로 저장하고 AI agent가 나중에 비동기로 검사 리포트를 붙이는 구조를 만든다.

**Architecture:** 제출 시점에는 원본 JSON과 결정적 정규화 결과를 저장하고 `ai_review_status = pending`으로 둔다. 별도 `agent` worker가 pending job을 가져와 소재/공정 후보, 이상 징후, 보완 질문을 담은 review report를 생성한다. AI는 원본 제출값을 수정하지 않고, 최종 승인/반려/보완 요청은 기존 governance 흐름이 담당한다.

**Tech Stack:** FastAPI, SQLAlchemy, MySQL, Python worker container, pytest, existing Docker Compose.

---

## 현재 판단

프론트 입력 항목 자체는 이 계획의 주 대상이 아니다. 프론트가 단일 소재칸이든, 다중 row UI든, CSV 업로드든, API payload든 상관없이 백엔드는 먼저 제출물을 canonical JSON envelope로 저장해야 한다. 그 뒤 AI agent는 저장된 JSON만 읽고 검사한다.

실시간 감지나 제출자용 "AI 검사" 버튼은 기본 흐름에서 제외한다. 검사는 비동기 worker가 처리한다. 수동 재검사 버튼이 필요하다면 운영자/개발자용 기능으로만 둔다.

## 책임 분리

### 프로그래밍으로 처리할 것

- 단위 변환: `kg -> ton`, `kWh -> MWh`, `% -> ratio`
- 숫자/날짜/필수값 검증
- 제출 잠금 상태: `SUBMITTED`, `ACCEPTED`
- 권한 체크
- 배출량 계산
- 스냅샷, 해시, WORM 감사 기록
- AI review job 상태 전이

### AI agent가 처리할 것

- 소재명/공정명 후보 추천
- 오타, 한영 혼용, 약어 해석
- 입력 row가 소재인지 공정인지 애매한 경우 표시
- 이상 징후 설명
- 보완 질문/RFI 초안 생성
- confidence 산정

### 사람 또는 governance가 결정할 것

- AI 후보 최종 채택
- 신규 소재 등록
- 증빙 충분성 판단
- 승인/반려/보완 요청
- 낮은 confidence 후보 반영 여부

## Canonical JSON Envelope 초안

```json
{
  "submission_id": 123,
  "source_type": "form",
  "reporting_month": "2024-05",
  "company_id": 6,
  "product_id": 1,
  "raw_payload": {
    "any_original_shape": true
  },
  "normalized_payload": {
    "items": [
      {
        "source_row": 1,
        "material_name": "Al ingot",
        "material_quantity": 1200,
        "material_unit": "kg",
        "process_name": "Cell assembly",
        "electricity_amount": 850,
        "electricity_unit": "kWh"
      }
    ]
  },
  "deterministic_warnings": [],
  "ai_review_status": "pending"
}
```

## AI Review Report 초안

```json
{
  "submission_id": 123,
  "review_status": "needs_review",
  "item_reviews": [
    {
      "source_row": 1,
      "material_candidates": [
        {
          "name": "Aluminum Ingot",
          "confidence": 0.91,
          "reason": "Al abbreviation and ingot material naming match"
        }
      ],
      "process_candidates": [
        {
          "name": "Cell Assembly",
          "confidence": 0.88,
          "reason": "Input resembles a manufacturing process"
        }
      ],
      "decision": "suggest_only"
    }
  ],
  "anomalies": [
    {
      "severity": "medium",
      "message": "전력 사용량은 있지만 생산량 기준이 명확하지 않습니다."
    }
  ],
  "rfi_questions": [
    "전력 사용량 850 kWh가 월간 값인지 해당 row의 공정 단위 값인지 확인해 주세요."
  ]
}
```

## File Structure

- Create: `backend/services/submission_normalizer.py`
  - 원본 payload를 canonical JSON으로 변환하고 단위/숫자/날짜를 결정적으로 정규화한다.
- Modify: `backend/database/models.py`
  - 제출 원본, 정규화 payload, AI review 상태, review report 저장 위치를 추가한다.
- Create: `backend/database/ai_review_models.py` 또는 기존 `models.py` 내부에 `AIReviewJob`, `AIReviewReport`
  - 구현 시점에 repo 스타일에 맞춰 하나를 선택한다. 현재는 모델이 한 파일에 모여 있으므로 `models.py` 확장이 더 작다.
- Modify: `backend/routes/pcf.py`
  - `/api/pcf/calculate`가 바로 AI를 부르지 않고 review pending 상태를 남기도록 한다.
- Create: `backend/routes/ai_review.py`
  - agent worker가 pending job을 가져가고 report를 저장하는 내부 API를 제공한다.
- Create: `agent/main.py`
  - polling loop 진입점. 현재 agent 컨테이너가 이 파일이 없어 죽고 있으므로 반드시 만든다.
- Create: `agent/review_worker.py`
  - backend 내부 API에서 job을 가져오고 review report를 다시 post한다.
- Create: `agent/review_engine.py`
  - AI/규칙 혼합 검사 로직. 처음에는 deterministic stub + material synonym candidate로 시작한다.
- Test: `backend/tests/test_submission_normalizer.py`
- Test: `backend/tests/test_ai_review_routes.py`
- Test: `agent/tests/test_review_engine.py`

---

### Task 1: Canonical Payload Contract 고정

**Files:**
- Create: `backend/services/submission_normalizer.py`
- Test: `backend/tests/test_submission_normalizer.py`

- [ ] **Step 1: Write the failing test**

```python
from services.submission_normalizer import normalize_submission_payload


def test_normalizes_single_form_payload_to_canonical_items():
    raw_payload = {
        "reporting_month": "2024-05",
        "rawInputMaterial": "Al ingot",
        "totalFactoryPower": 850,
        "targetLineOutput": 20,
        "totalFactoryOutput": 100,
        "lineRetentionTime": 8,
        "allocationMethod": "PHYSICAL",
    }

    result = normalize_submission_payload(raw_payload, source_type="form")

    assert result["source_type"] == "form"
    assert result["reporting_month"] == "2024-05"
    assert result["normalized_payload"]["items"][0]["material_name"] == "Al ingot"
    assert result["normalized_payload"]["items"][0]["electricity_amount"] == 850
    assert result["normalized_payload"]["items"][0]["electricity_unit"] == "MWh"
    assert result["deterministic_warnings"] == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_submission_normalizer.py`

Expected: FAIL because `services.submission_normalizer` does not exist.

- [ ] **Step 3: Implement minimal normalizer**

Create `backend/services/submission_normalizer.py`:

```python
from __future__ import annotations

from copy import deepcopy
from typing import Any


def normalize_submission_payload(raw_payload: dict[str, Any], source_type: str) -> dict[str, Any]:
    item = {
        "source_row": 1,
        "material_name": raw_payload.get("rawInputMaterial"),
        "material_quantity": raw_payload.get("materialQuantity"),
        "material_unit": raw_payload.get("materialUnit"),
        "process_name": raw_payload.get("processName"),
        "electricity_amount": raw_payload.get("totalFactoryPower"),
        "electricity_unit": raw_payload.get("electricityUnit", "MWh"),
    }
    return {
        "source_type": source_type,
        "reporting_month": raw_payload.get("reporting_month"),
        "raw_payload": deepcopy(raw_payload),
        "normalized_payload": {"items": [item]},
        "deterministic_warnings": [],
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_submission_normalizer.py`

Expected: PASS.

---

### Task 2: Unit Normalization은 AI 밖으로 분리

**Files:**
- Modify: `backend/services/submission_normalizer.py`
- Modify: `backend/tests/test_submission_normalizer.py`

- [ ] **Step 1: Write failing tests for deterministic unit conversion**

Append:

```python
def test_converts_kwh_to_mwh_without_ai():
    result = normalize_submission_payload(
        {
            "reporting_month": "2024-05",
            "rawInputMaterial": "Copper foil",
            "totalFactoryPower": 850,
            "electricityUnit": "kWh",
        },
        source_type="form",
    )

    item = result["normalized_payload"]["items"][0]
    assert item["electricity_amount"] == 0.85
    assert item["electricity_unit"] == "MWh"
    assert result["deterministic_warnings"] == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_submission_normalizer.py`

Expected: FAIL because kWh is not converted.

- [ ] **Step 3: Implement conversion table**

Update `backend/services/submission_normalizer.py`:

```python
POWER_UNIT_TO_MWH = {
    "mwh": 1.0,
    "kwh": 0.001,
}


def _normalize_power(amount: Any, unit: str | None) -> tuple[Any, str, list[str]]:
    warnings: list[str] = []
    if amount is None:
        return None, "MWh", warnings
    normalized_unit = (unit or "MWh").strip().lower()
    factor = POWER_UNIT_TO_MWH.get(normalized_unit)
    if factor is None:
        warnings.append(f"지원하지 않는 전력 단위입니다: {unit}")
        return amount, unit or "MWh", warnings
    return round(float(amount) * factor, 6), "MWh", warnings
```

Then call it inside `normalize_submission_payload`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_submission_normalizer.py`

Expected: PASS.

---

### Task 3: AI Review 저장 모델 추가

**Files:**
- Modify: `backend/database/models.py`
- Modify: `backend/services/seeder.py`
- Test: `backend/tests/test_ai_review_models.py`

- [ ] **Step 1: Write failing model test**

Create `backend/tests/test_ai_review_models.py`:

```python
from database.models import AIReviewReport


def test_ai_review_report_model_has_required_columns():
    columns = AIReviewReport.__table__.columns.keys()
    assert "submission_id" in columns
    assert "status" in columns
    assert "report_json" in columns
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_ai_review_models.py`

Expected: FAIL because `AIReviewReport` does not exist.

- [ ] **Step 3: Add model**

Add to `backend/database/models.py`:

```python
class AIReviewReport(Base):
    __tablename__ = "ai_review_reports"

    review_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    submission_id = Column(Integer, ForeignKey("submissions.sub_id"), unique=True, nullable=False)
    status = Column(String(30), default="pending")
    report_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    submission = relationship("Submission")
```

- [ ] **Step 4: Add schema sync**

Update `backend/services/seeder.py` so `Base.metadata.create_all(bind=engine)` creates the table during startup. If `sync_schema()` already calls `Base.metadata.create_all`, no extra migration code is needed for the first pass.

- [ ] **Step 5: Run test to verify it passes**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_ai_review_models.py`

Expected: PASS.

---

### Task 4: Submission 저장 시 AI Review Pending 남기기

**Files:**
- Modify: `backend/routes/pcf.py`
- Modify: `backend/database/models.py`
- Test: `backend/tests/test_pcf_ai_review_pending.py`

- [ ] **Step 1: Write failing test for pending report creation**

Create `backend/tests/test_pcf_ai_review_pending.py` with a service-level test that calls the route logic or a small helper after submission creation. The assertion is:

```python
assert report.status == "pending"
assert report.report_json is None
```

- [ ] **Step 2: Extract helper if route is hard to test**

Create a helper in `backend/services/ai_review_service.py`:

```python
from sqlalchemy.orm import Session

from database.models import AIReviewReport


class AIReviewService:
    @staticmethod
    def mark_pending(db: Session, submission_id: int) -> AIReviewReport:
        report = db.query(AIReviewReport).filter(
            AIReviewReport.submission_id == submission_id
        ).first()
        if report is None:
            report = AIReviewReport(submission_id=submission_id, status="pending")
            db.add(report)
        else:
            report.status = "pending"
            report.report_json = None
        return report
```

- [ ] **Step 3: Call helper from `calculate_pcf`**

After `db.flush()` and before `db.commit()`, call:

```python
AIReviewService.mark_pending(db, new_submission.sub_id)
```

- [ ] **Step 4: Run focused tests**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_pcf_ai_review_pending.py tests/test_ai_review_models.py`

Expected: PASS.

---

### Task 5: Internal AI Review API

**Files:**
- Create: `backend/routes/ai_review.py`
- Modify: `backend/routes/__init__.py`
- Modify: `backend/main.py`
- Test: `backend/tests/test_ai_review_routes.py`

- [ ] **Step 1: Write failing route test**

Test expectations:

```python
def test_next_job_returns_pending_submission(client):
    response = client.get("/api/ai-review/jobs/next")
    assert response.status_code == 200
    assert "submission_id" in response.json()
```

- [ ] **Step 2: Create route skeleton**

Create `backend/routes/ai_review.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import AIReviewReport, Submission

router = APIRouter(prefix="/api/ai-review", tags=["AI Review"])


@router.get("/jobs/next")
def get_next_ai_review_job(db: Session = Depends(get_db)):
    report = db.query(AIReviewReport).filter(AIReviewReport.status == "pending").first()
    if report is None:
        return {"status": "empty"}
    submission = db.query(Submission).filter(Submission.sub_id == report.submission_id).first()
    if submission is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    report.status = "running"
    db.commit()
    return {
        "status": "ok",
        "submission_id": submission.sub_id,
        "reporting_month": submission.reporting_month,
        "workflow_status": submission.workflow_status,
    }
```

- [ ] **Step 3: Add report submission endpoint**

Add:

```python
@router.post("/jobs/{submission_id}/report")
def submit_ai_review_report(submission_id: int, report_body: dict, db: Session = Depends(get_db)):
    report = db.query(AIReviewReport).filter(AIReviewReport.submission_id == submission_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="AI review job not found")
    report.status = report_body.get("review_status", "completed")
    report.report_json = report_body
    db.commit()
    return {"status": "success", "submission_id": submission_id}
```

- [ ] **Step 4: Include router**

Modify `backend/main.py`:

```python
from routes import auth, pcf, governance, ai_review

app.include_router(ai_review.router)
```

- [ ] **Step 5: Run route tests**

Run: `cd C:\My_Study\esg_project\backend; python -m pytest -q tests/test_ai_review_routes.py`

Expected: PASS.

---

### Task 6: Agent Worker Container 살리기

**Files:**
- Create: `agent/main.py`
- Create: `agent/review_worker.py`
- Create: `agent/review_engine.py`
- Create: `agent/requirements.txt`
- Modify: `docker-compose.yml`
- Test: `agent/tests/test_review_engine.py`

- [ ] **Step 1: Write review engine test**

Create `agent/tests/test_review_engine.py`:

```python
from review_engine import review_submission


def test_review_submission_returns_suggestion_report():
    job = {
        "submission_id": 123,
        "reporting_month": "2024-05",
        "normalized_payload": {
            "items": [
                {"source_row": 1, "material_name": "Al ingot", "electricity_amount": 0.85}
            ]
        },
    }

    report = review_submission(job)

    assert report["submission_id"] == 123
    assert report["review_status"] in {"completed", "needs_review"}
    assert report["item_reviews"][0]["source_row"] == 1
    assert report["item_reviews"][0]["material_candidates"][0]["name"] == "Aluminum Ingot"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd C:\My_Study\esg_project\agent; python -m pytest -q`

Expected: FAIL because `review_engine.py` does not exist.

- [ ] **Step 3: Implement stub review engine**

Create `agent/review_engine.py`:

```python
MATERIAL_CANDIDATES = {
    "al ingot": ("Aluminum Ingot", 0.91),
    "aluminum ingot": ("Aluminum Ingot", 0.98),
    "copper foil": ("Copper Foil", 0.98),
}


def review_submission(job: dict) -> dict:
    item_reviews = []
    for item in job.get("normalized_payload", {}).get("items", []):
        raw_name = (item.get("material_name") or "").strip().lower()
        candidate_name, confidence = MATERIAL_CANDIDATES.get(raw_name, (item.get("material_name"), 0.35))
        item_reviews.append(
            {
                "source_row": item.get("source_row"),
                "material_candidates": [
                    {
                        "name": candidate_name,
                        "confidence": confidence,
                        "reason": "초기 사전 기반 후보입니다.",
                    }
                ],
                "decision": "suggest_only" if confidence < 0.95 else "auto_suggest",
            }
        )
    return {
        "submission_id": job["submission_id"],
        "review_status": "needs_review",
        "item_reviews": item_reviews,
        "anomalies": [],
        "rfi_questions": [],
    }
```

- [ ] **Step 4: Create polling worker**

Create `agent/review_worker.py`:

```python
import time
import requests

from review_engine import review_submission


class ReviewWorker:
    def __init__(self, backend_url: str, interval_seconds: int = 10):
        self.backend_url = backend_url.rstrip("/")
        self.interval_seconds = interval_seconds

    def run_once(self) -> bool:
        response = requests.get(f"{self.backend_url}/api/ai-review/jobs/next", timeout=10)
        response.raise_for_status()
        job = response.json()
        if job.get("status") == "empty":
            return False
        report = review_submission(job)
        submit = requests.post(
            f"{self.backend_url}/api/ai-review/jobs/{job['submission_id']}/report",
            json=report,
            timeout=10,
        )
        submit.raise_for_status()
        return True

    def run_forever(self):
        while True:
            self.run_once()
            time.sleep(self.interval_seconds)
```

- [ ] **Step 5: Create `agent/main.py`**

```python
import os

from review_worker import ReviewWorker


if __name__ == "__main__":
    backend_url = os.getenv("BACKEND_URL", "http://backend:8000")
    interval_seconds = int(os.getenv("AI_REVIEW_INTERVAL_SECONDS", "10"))
    ReviewWorker(backend_url=backend_url, interval_seconds=interval_seconds).run_forever()
```

- [ ] **Step 6: Add dependencies**

Create `agent/requirements.txt`:

```text
requests==2.32.3
pytest==8.3.4
```

- [ ] **Step 7: Update compose environment**

Modify `docker-compose.yml` agent service:

```yaml
  agent:
    build: ./agent
    container_name: esg_agent
    restart: always
    environment:
      - BACKEND_URL=http://backend:8000
      - AI_REVIEW_INTERVAL_SECONDS=10
    depends_on:
      - backend
    networks:
      - esg_network
```

- [ ] **Step 8: Run tests and container**

Run:

```powershell
cd C:\My_Study\esg_project\agent
python -m pytest -q
cd C:\My_Study\esg_project
docker compose up -d --build agent
docker compose logs --tail=50 agent
```

Expected: agent container stays up and no longer reports `/app/main.py` missing.

---

### Task 7: Governance 화면/백엔드에서 AI Review Report 조회

**Files:**
- Modify: `backend/routes/ai_review.py`
- Modify: `frontend/src/components/dashboard/GovernanceDashboard.tsx`
- Test: `backend/tests/test_ai_review_routes.py`

- [ ] **Step 1: Add backend read endpoint**

Add:

```python
@router.get("/reports/{submission_id}")
def get_ai_review_report(submission_id: int, db: Session = Depends(get_db)):
    report = db.query(AIReviewReport).filter(AIReviewReport.submission_id == submission_id).first()
    if report is None:
        return {"status": "missing", "submission_id": submission_id}
    return {
        "status": report.status,
        "submission_id": submission_id,
        "report": report.report_json,
    }
```

- [ ] **Step 2: Expose report summary in frontend only after backend works**

Frontend should display only summary fields:

```tsx
AI 검사: pending / needs_review / completed
보완 질문 수: N
이상 징후 수: N
```

Do not let frontend mutate report contents.

- [ ] **Step 3: Run verification**

Run:

```powershell
cd C:\My_Study\esg_project\backend
python -m pytest -q tests/test_ai_review_routes.py
cd C:\My_Study\esg_project\frontend
npm run build
```

Expected: backend tests PASS and frontend build PASS.

---

## Verification Checklist

- [ ] 제출 API가 AI를 실시간 호출하지 않는다.
- [ ] 제출 원본 JSON이 보존된다.
- [ ] 단위/숫자/날짜 정규화는 AI 밖에서 결정적으로 처리된다.
- [ ] AI agent는 review report만 생성한다.
- [ ] AI report는 원본 제출값을 직접 수정하지 않는다.
- [ ] 사람이 승인/반려/보완 요청을 결정할 수 있다.
- [ ] `agent` 컨테이너가 `/app/main.py` 오류 없이 실행된다.
- [ ] 최소 테스트 명령:

```powershell
cd C:\My_Study\esg_project\backend
python -m pytest -q
cd C:\My_Study\esg_project\agent
python -m pytest -q
cd C:\My_Study\esg_project\frontend
npm run build
cd C:\My_Study\esg_project
docker compose up -d --build
docker compose ps
```

## 열어둘 논점

- AI review job을 agent가 DB에서 직접 가져갈지, backend 내부 API를 통해 가져갈지: 1차는 backend 내부 API가 낫다.
- LLM을 바로 붙일지, 사전 기반 stub으로 먼저 갈지: 1차는 stub으로 contract를 고정한 뒤 LLM 교체가 낫다.
- source_type별 adapter 범위: 1차는 기존 form payload, 2차는 CSV/Excel.
- review report를 governance 승인 조건에 넣을지: 1차는 표시만 하고 blocking 조건으로 쓰지 않는다.
