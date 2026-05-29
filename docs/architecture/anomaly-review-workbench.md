# Anomaly Review Workbench

## 목적

이 문서는 이상치 탐지 결과를 관리자가 어떻게 검토하고 확정해야 하는지 정의한다.

이상치 탐지 시스템은 자동으로 결론을 내리는 시스템이 아니다. 자동 탐지기는 의심 지점을 좁히고, workbench는 사람이 근거를 보고 판정할 수 있게 만든다.

```text
자동 탐지기
-> 이상 후보 생성
-> auto_status, score, reason_code, evidence window 생성
-> Anomaly Review Queue 표시
-> Plotly evidence panel에서 근거 확인
-> 인간 review event append
-> resolution 상태 계산
```

이 workbench는 `docs/architecture/analysis-run-pipeline.md`의 실행 결과 위에서 동작한다. `anomaly_candidates.csv`는 자동 탐지기가 만든 후보이고, `review_queue_item`은 사람이 처리해야 하는 작업 단위다. 두 개념을 같은 테이블이나 같은 status로 합치지 않는다.

## Status Layers

자동 status와 인간 review status는 섞지 않는다.

### `auto_status`

자동 탐지기가 계산한 상태다. 사람이 덮어쓰지 않는다.

| 값 | 의미 |
|---|---|
| `AUTO_CLEAR` | 정상 범위 |
| `AUTO_WATCH` | 약한 이상 신호, 추적 필요 |
| `AUTO_SUSPECTED` | 인간 검토가 필요한 명확한 후보 |
| `AUTO_BLOCKED` | 데이터 품질 또는 이력 부족으로 계산 불가 |

### `review_status`

사람이 후보를 보고 내린 판정이다. 최신 review event에서 계산한다.

| 값 | 의미 |
|---|---|
| `UNREVIEWED` | 아직 사람이 보지 않음 |
| `IN_REVIEW` | 검토 중 |
| `HUMAN_CONFIRMED` | 이상치로 확인 |
| `HUMAN_DISMISSED` | 오탐 또는 정상 사유 확인 |
| `NEEDS_EVIDENCE` | 증빙 필요 |
| `ESCALATED` | 상위 검토 또는 거버넌스 조치 필요 |
| `ACCEPTED_EXCEPTION` | 이상해 보이나 사유가 있어 예외 인정 |

### `resolution_status`

업무 처리가 끝났는지 나타낸다.

| 값 | 의미 |
|---|---|
| `OPEN` | 조치가 남아 있음 |
| `RFI_PENDING` | 제출자 또는 공급사 증빙 대기 |
| `RESOLVED` | 필요한 조치가 완료됨 |
| `CLOSED` | 더 이상 작업하지 않음 |

예시:

```csv
candidate_id,auto_status,review_status,resolution_status
AC-0001,AUTO_SUSPECTED,UNREVIEWED,OPEN
AC-0002,AUTO_SUSPECTED,HUMAN_CONFIRMED,OPEN
AC-0003,AUTO_SUSPECTED,HUMAN_DISMISSED,CLOSED
AC-0004,AUTO_BLOCKED,NEEDS_EVIDENCE,RFI_PENDING
```

자동 탐지기가 `AUTO_SUSPECTED`라고 했는데 사람이 공장 증설 사유를 확인했다면 `auto_status`는 보존하고 `review_status=HUMAN_DISMISSED` 또는 `ACCEPTED_EXCEPTION`을 추가한다.

운영 실행 파이프라인에서는 `auto_status`가 `initial_analysis_result`와 `review_queue_item`에 투영되고, `review_status`와 `resolution_status`는 최신 `review_event`에서 계산한다. 최초 분석 결과를 인간 검토 결과로 덮어쓰지 않는다.

## Review Events

인간 판정은 append-only event로 남긴다.

```csv
review_event_id,candidate_id,reviewer_id,review_status,resolution_status,review_reason,comment,created_at
REV-0001,AC-0001,user-001,HUMAN_CONFIRMED,OPEN,unexplained_intensity_spike,생산량 감소에도 전력 사용량 증가. 증빙 요청 필요.,2026-05-29T10:15:00
REV-0002,AC-0002,user-001,HUMAN_DISMISSED,CLOSED,known_shutdown_recovery,전월 shutdown 이후 재가동으로 정상.,2026-05-29T10:20:00
```

규칙:

- review event는 삭제하거나 수정하지 않는다.
- 현재 `review_status`는 최신 event에서 계산한다.
- 자동 후보의 `auto_status`, `score`, `reason_code`는 review event가 바꾸지 않는다.
- 모델 개선에는 자동 후보와 인간 review event를 같이 사용한다.

## Review Queue

첫 화면은 차트가 아니라 후보 큐다.

```text
Anomaly Review Queue
```

기본 columns:

```text
candidate_id
company
site
line
meter
activity_type
period_start
period_end
metric
auto_status
score
severity
reason_code
review_status
resolution_status
```

운영자가 큐에서 할 수 있어야 하는 일:

- `AUTO_SUSPECTED`와 `AUTO_BLOCKED`를 우선 확인
- score와 severity로 정렬
- reason_code로 필터
- 후보 row 클릭 후 evidence panel 확인
- `confirm`, `dismiss`, `needs evidence`, `escalate`, `accept exception` 중 하나로 event 추가

## Plotly Evidence Panel

후보 row를 클릭하면 evidence panel을 연다. Plotly chart는 후보를 설명하기 위한 도구이며, 큐를 대체하지 않는다.

### 1. Observed vs Baseline

월별 관측값과 기준선을 함께 보여준다.

- x축: `period`
- y축: amount 또는 co2e
- line 1: `observed_amount`
- line 2: `baseline_amount`
- band: 정상 예상 범위
- marker: candidate 기간

판단 질문:

- 한 달만 튄 값인가?
- 3개월 이상 이어지는 drift인가?
- 계절성 범위 안인가?
- baseline window 자체가 충분한가?

### 2. Intensity Trend

생산량 대비 intensity를 보여준다.

- `energy_intensity = energy_amount / production_volume`
- `emission_intensity = co2e / production_volume`

절대 사용량 증가가 생산량 증가로 설명되는지 확인한다.

### 3. Peer Comparison

같은 site, 같은 회사, 같은 company type peer와 비교한다.

권장 표현:

- target line marker
- same site peer line band
- same company peer site band
- same company type peer percentile band

### 4. Raw Source Evidence

차트의 점이 어떤 raw source에서 왔는지 보여준다.

예시:

- EMS meter reading
- MES production row
- ERP energy row
- supplier report
- manual upload
- field note

## Plotly Interaction Contract

Plotly point에는 `customdata`를 넣는다.

```ts
customdata: [
  {
    candidate_id: 'AC-0001',
    observation_id: 'OBS-202605-SITE003-LINE011-ELEC',
    company_id: 'C-101',
    site_id: 'SITE-003',
    line_id: 'LINE-011',
    meter_id: 'MTR-00044',
    period: '2026-05',
    anomaly_event_id: 'AE-0007',
  },
]
```

상호작용:

```text
plotly_click
-> candidate_id 추출
-> /api/anomalies/candidates/{candidate_id} 호출
-> evidence panel 갱신

plotly_selected
-> 선택된 observation_id 목록 추출
-> drift 구간 또는 다월 후보 evidence panel 갱신
```

단일 point review와 기간 선택 review를 모두 지원할 수 있게 candidate id와 observation id를 함께 유지한다.

## Candidate Explanation

상세 패널은 자동 탐지기가 왜 후보로 올렸는지 텍스트로도 보여줘야 한다.

예시:

```text
Candidate AC-0001

자동 판정:
  AUTO_SUSPECTED / score 0.91

이유:
  2026-05 전력 intensity가 최근 24개월 baseline 대비 +62.5%
  같은 site 내 peer line median 대비 +48.1%
  생산량은 전월 대비 -4.2%인데 전력 사용량은 +55.0%
  계절성 예상 범위 상단을 초과

필요 확인:
  meter calibration 이슈 여부
  해당 월 설비 변경 여부
  생산량 집계 누락 여부
  수기 보정 또는 재제출 여부
```

AI agent가 붙는 경우에도 이 설명은 최종 판정이 아니다. AI는 explanation과 RFI 초안을 만들고, 인간 review event가 최종 업무 판단을 남긴다.

## API Shape

초기 API는 artifact read 방식으로 시작한다.

```text
GET /api/anomalies/candidates
GET /api/anomalies/candidates/{candidate_id}
GET /api/anomalies/candidates/{candidate_id}/evidence
POST /api/anomalies/candidates/{candidate_id}/review-events
GET /api/anomalies/candidates/{candidate_id}/review-events
```

초기 단계에서 `AnomalyCandidate`와 `AnomalyReviewEvent`를 바로 운영 DB 테이블로 만들지 않는다. `evaluation/` artifact로 workbench UX와 status contract를 검증한 뒤 DB 승격 여부를 결정한다.

field review와 proxy review까지 같은 실행 단위로 묶는 단계에서는 상위 API를 `analysis-runs`로 확장한다. 권장 shape는 `docs/architecture/analysis-run-pipeline.md`의 Backend API Direction을 따른다.

## Dashboard Placement

기존 dashboard에서 broad emissions chart는 참고 지표로 아래에 둔다. 이상치 검토의 첫 화면은 업무 큐다.

권장 탭:

```text
거버넌스 원장
검토 큐
이상치 검토
변환 대시보드
데이터 제출
```

`이상치 검토` 탭의 기본 구성:

```text
상단: status summary
왼쪽 또는 상단: anomaly candidate queue
가운데: Plotly evidence charts
오른쪽: explanation + review actions + event history
```

## Non-Goals

- 자동 탐지 결과가 인간 review status를 직접 확정하지 않는다.
- 인간 review event가 자동 탐지 결과를 덮어쓰지 않는다.
- 첫 단계에서 ML 모델 정확도를 최적화하지 않는다.
- 첫 단계에서 raw source 파일 전체 viewer를 만들지 않는다.
- chart만 있는 리포트를 review dashboard로 간주하지 않는다.
