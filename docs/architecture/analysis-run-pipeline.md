# Analysis Run Pipeline

## 목적

이 문서는 더미데이터 또는 제출 데이터를 시스템이 분석하고, 관리자 검토를 거쳐 최종 반영 결과와 비교하기 위한 실행 파이프라인을 정의한다.

기존 문서의 역할은 유지한다.

- `synthetic-db-seed-contract.md`: 앱 DB에 주입할 입력 seed 계약
- `anomaly-dataset-contract.md`: baseline, observed series, expected anomaly 같은 synthetic 평가 기준 계약
- `injection-batch-pipeline.md`: 반복 데이터 주입, batch별 randomness, 최초 산출과 반영값 비교 계약
- `field-review-architecture.md`: 필드 단위 검토와 governance ID 확정 원칙
- `anomaly-review-workbench.md`: 이상치 후보를 관리자가 검토하는 화면과 상태 원칙

이 문서는 그 위에 다음 흐름을 고정한다.

```text
더미데이터 주입 또는 분석 시작
-> 자동 분석 실행
-> 최초 분석 결과 스냅샷 생성
-> proxy 예외 처리 기록
-> 검토 큐 적재
-> 관리자 검토 event append
-> 반영 결과 생성
-> 최초 분석 결과와 최종 반영 결과 비교
```

핵심 원칙은 다음과 같다.

- 최초 자동 분석 결과는 스냅샷이며 덮어쓰지 않는다.
- proxy는 최종 승인값이 아니라 최초 분석 단계의 예외 처리 결과다.
- review queue item은 자동 후보 자체가 아니라 사람이 처리해야 하는 작업 단위다.
- 인간 검토는 append-only event로 남긴다.
- applied result는 review 이후 실제 반영된 결과이며 initial result를 수정하지 않는다.
- comparison view는 raw input, initial analysis, review decision, applied result를 나란히 보여준다.

## Injection Batch Link

분석 실행의 입력은 고정 seed만이 아니다. 반복 주입 흐름에서는 `injection_batch`가 신규 제출 입력이 되고, `analysis_run`은 해당 batch를 읽어 최초 자동 분석 스냅샷을 만든다.

이 연결 계약은 `docs/architecture/injection-batch-pipeline.md`에서 다룬다. 여기서 중요한 점은 다음과 같다.

- `injection_batch`는 입력 변화의 단위다.
- `analysis_run`은 그 입력을 분석한 실행 단위다.
- `initial_analysis_result`는 최초 자동 산출값이다.
- `review_event`와 `applied_result`는 최초 산출값을 덮어쓰지 않고 별도로 쌓인다.
- 공급망 탄소 배출 그래프의 자동 산출값과 검토 후 반영값 비교는 `comparison snapshot` 또는 API projection에서 만든다.

후속 구현에서 `analysis_runs.csv`는 `input_source=injection_batch`를 허용해야 한다. 기존 CSV header를 바로 확장하지 않는 경우 `analysis_run_metadata.json`에 `batch_id`, `detector_version`, `proxy_policy_version`을 남긴다.

## Entity Boundary

### `analysis_run`

하나의 자동 분석 실행 단위다.

같은 synthetic run 또는 같은 제출 데이터로도 detector 버전, 설정, proxy 정책을 바꿔 여러 번 분석할 수 있으므로 `artifact_run_id`와 별도의 `analysis_run_id`가 필요하다.

```csv
analysis_run_id,artifact_run_id,profile_name,input_source,started_at,finished_at,status
AR-0001,anomaly_mvp_v1_seed_1,anomaly_mvp_v1,db_seed,2026-05-29T10:00:00,2026-05-29T10:00:03,COMPLETED
```

권장 status:

| 값 | 의미 |
|---|---|
| `PENDING` | 분석 실행 대기 |
| `RUNNING` | 분석 실행 중 |
| `COMPLETED` | 최초 분석 결과와 큐 적재 완료 |
| `FAILED` | 분석 실패 |

### `initial_analysis_result`

자동 분석기가 만든 최초 결과다. 이 결과는 감사와 비교 기준이므로 수정하지 않는다.

```csv
initial_result_id,analysis_run_id,target_type,target_id,raw_value,normalized_value,metric,auto_status,score,severity,reason_code,proxy_used,proxy_value,proxy_reason,created_at
IAR-0001,AR-0001,monthly_observation,OBS-202605-9102-ELECTRICITY,185000,185000,electricity_intensity,AUTO_SUSPECTED,0.91,HIGH,intensity_spike,false,,,2026-05-29T10:00:03
IAR-0002,AR-0001,field_value,ACT-9202.total_lng,999999,999999,natural_gas_intensity,AUTO_BLOCKED,0.91,HIGH,unit_error,false,,,2026-05-29T10:00:03
IAR-0003,AR-0001,field_value,ACT-9203.total_power,,12400,electricity_amount,AUTO_WATCH,0.62,MEDIUM,missing_amount,true,12400,company_baseline_proxy,2026-05-29T10:00:03
```

`reason_code`와 `proxy_reason`은 분리한다.

- `reason_code`: 왜 검토 후보가 되었는지
- `proxy_reason`: proxy 값을 어떤 정책으로 만들었는지

예를 들어 원본 전력량이 비어 있어 proxy를 만들었다면 `reason_code=missing_amount`, `proxy_reason=company_baseline_proxy`가 된다.

### `review_queue_item`

관리자가 처리해야 하는 작업 단위다. `anomaly_candidate`나 `initial_analysis_result`와 같은 것이 아니다.

```csv
queue_item_id,analysis_run_id,initial_result_id,target_type,target_id,item_type,auto_status,review_status,resolution_status,assigned_to,created_at
RQ-0001,AR-0001,IAR-0001,monthly_observation,OBS-202605-9102-ELECTRICITY,ANOMALY_REVIEW,AUTO_SUSPECTED,UNREVIEWED,OPEN,,2026-05-29T10:00:04
RQ-0002,AR-0001,IAR-0002,field_value,ACT-9202.total_lng,FIELD_REVIEW,AUTO_BLOCKED,UNREVIEWED,OPEN,,2026-05-29T10:00:04
RQ-0003,AR-0001,IAR-0003,field_value,ACT-9203.total_power,PROXY_REVIEW,AUTO_WATCH,UNREVIEWED,OPEN,,2026-05-29T10:00:04
```

초기 item type:

| 값 | 의미 |
|---|---|
| `FIELD_REVIEW` | 필드 값, catalog 후보, 단위, 데이터 품질 검토 |
| `ANOMALY_REVIEW` | baseline 또는 peer 기준 이상 후보 검토 |
| `PROXY_REVIEW` | proxy 값 사용 여부 검토 |

하나의 `initial_analysis_result`에서 여러 queue item이 생길 수 있다. 예를 들어 값이 누락되어 proxy를 만들었고 동시에 proxy 값이 baseline 대비 튄다면 `PROXY_REVIEW`와 `ANOMALY_REVIEW`가 분리될 수 있다.

### `review_event`

사람의 판정 기록이다. 삭제하거나 수정하지 않는다.

```csv
review_event_id,queue_item_id,reviewer_id,action,review_status,resolution_status,review_reason,comment,created_at
REV-0001,RQ-0001,admin@local,CONFIRM,HUMAN_CONFIRMED,OPEN,unexplained_intensity_spike,생산량 변화로 설명되지 않음,2026-05-29T10:15:00
REV-0002,RQ-0003,admin@local,ACCEPT_PROXY,ACCEPTED_EXCEPTION,RESOLVED,proxy_reasonable,baseline 기반 proxy 인정,2026-05-29T10:17:00
```

현재 `review_status`와 `resolution_status`는 최신 review event에서 계산한다. event가 없으면 기본값은 `UNREVIEWED`와 `OPEN`이다.

### `applied_result`

실제 반영 결과다. initial result를 수정하지 않고 별도 결과로 남긴다.

```csv
applied_id,analysis_run_id,queue_item_id,initial_result_id,applied_value,applied_unit,applied_policy,applied_by,applied_at
APP-0001,AR-0001,RQ-0003,IAR-0003,12400,kWh,ACCEPT_PROXY,admin@local,2026-05-29T10:18:00
APP-0002,AR-0001,RQ-0001,IAR-0001,185000,kWh,CONFIRMED_ANOMALY_NO_VALUE_CHANGE,admin@local,2026-05-29T10:19:00
```

권장 `applied_policy`:

| 값 | 의미 |
|---|---|
| `ACCEPT_PROXY` | 자동 분석 proxy 값을 반영 |
| `REJECT_PROXY` | proxy 값을 반영하지 않음 |
| `APPLY_CORRECTED_VALUE` | 관리자가 보정한 값을 반영 |
| `CONFIRMED_ANOMALY_NO_VALUE_CHANGE` | 이상을 확인했지만 값은 유지 |
| `DISMISSED_NO_CHANGE` | 오탐 또는 정상 사유 확인, 값은 유지 |
| `REQUEST_EVIDENCE_NO_APPLY` | 증빙 요청, 반영 없음 |
| `ACCEPT_EXCEPTION` | 예외 인정 후 반영 |

### `analysis_comparison`

최초 분석과 최종 반영 결과를 비교하기 위한 view 또는 export다. MVP에서는 CSV로 생성하면 프론트 검증이 쉽고, 운영 단계에서는 API에서 계산해도 된다.

```csv
queue_item_id,raw_value,initial_value,initial_policy,final_value,applied_policy,review_status,resolution_status,difference_type,difference_summary
RQ-0003,,12400,PROXY_USED,12400,ACCEPT_PROXY,ACCEPTED_EXCEPTION,RESOLVED,NO_VALUE_CHANGE,human accepted proxy
RQ-0002,999999,,AUTO_BLOCKED,,REQUEST_EVIDENCE_NO_APPLY,NEEDS_EVIDENCE,RFI_PENDING,UNRESOLVED,unit error blocked and not applied
```

권장 `difference_type`:

| 값 | 의미 |
|---|---|
| `NO_VALUE_CHANGE` | 최초 분석값과 최종 반영값이 같음 |
| `CORRECTED_VALUE` | 관리자가 값을 수정해 반영 |
| `NOT_APPLIED` | 검토 후 반영하지 않음 |
| `UNRESOLVED` | 증빙 또는 후속 조치 대기 |
| `POLICY_ONLY_CHANGE` | 값은 같지만 정책 또는 상태가 바뀜 |

## Artifact Layout

`analysis/`는 `evaluation/`과 분리한다.

```text
out/synthetic_runs/<run_id>/
  manifest.json
  generation_report.json
  db_seed/
    companies.csv
    sites.csv
    products.csv
    submissions.csv
    activity_data.csv
    validation_logs.csv
  source_trace/
    source_to_seed_map.csv
  evaluation/
    company_profiles.csv
    monthly_baseline.csv
    monthly_observed.csv
    anomaly_events.csv
    anomaly_candidates.csv
    baseline_confidence.csv
    review_seed_cases.csv
    source_to_observation_map.csv
  analysis/
    analysis_runs.csv
    initial_analysis_results.csv
    review_queue_items.csv
    review_events.csv
    applied_results.csv
    analysis_comparison.csv
```

의미 차이는 다음과 같다.

| 디렉터리 | 책임 |
|---|---|
| `db_seed/` | 앱 DB에 주입할 입력 데이터 |
| `source_trace/` | seed row 출처 추적 |
| `evaluation/` | synthetic baseline, expected anomaly, 평가 기준 |
| `analysis/` | 시스템이 실제로 분석 실행해서 만든 결과 |

초기 구현에서는 `analysis_runs.csv`, `initial_analysis_results.csv`, `review_queue_items.csv`부터 생성한다. `review_events.csv`, `applied_results.csv`, `analysis_comparison.csv`는 빈 파일로 시작하거나 후속 PR에서 append 경로와 함께 추가한다.

## Proxy Policy

proxy는 자동 분석 단계의 예외 처리다. 최종 승인값이 아니다.

```text
raw_value 없음
-> baseline, peer, company profile로 proxy 산정
-> initial_analysis_result.proxy_used = true
-> initial_analysis_result.proxy_value 기록
-> auto_status = AUTO_WATCH 또는 AUTO_BLOCKED
-> review_queue_item 생성
-> 관리자가 ACCEPT_PROXY, REJECT_PROXY, REQUEST_EVIDENCE 중 하나를 선택
-> applied_result 생성 또는 미생성
```

권장 판정:

| 상황 | auto_status | queue item |
|---|---|---|
| proxy confidence high | `AUTO_WATCH` | `PROXY_REVIEW` |
| proxy confidence low | `AUTO_BLOCKED` | `PROXY_REVIEW` |
| proxy 값 자체가 baseline 대비 이상 | `AUTO_SUSPECTED` | `ANOMALY_REVIEW`와 `PROXY_REVIEW` |

권장 proxy reason:

| 값 | 의미 |
|---|---|
| `company_baseline_proxy` | 해당 회사 과거 baseline 기반 |
| `peer_group_proxy` | 같은 업종, 규모, 활동유형 peer 기반 |
| `supplier_proxy` | 공급사 보고값 또는 대체 보고 기반 |
| `last_valid_observation_proxy` | 마지막 정상 관측값 기반 |
| `manual_proxy_seed` | synthetic 또는 수기 검증용 proxy |

## Backend API Direction

초기 anomaly API는 유지한다. 단, field review, anomaly review, proxy review를 같은 실행 단위로 묶으려면 상위 API는 `analysis-runs`가 맞다.

권장 API:

```text
GET /api/analysis-runs
GET /api/analysis-runs/{analysis_run_id}/initial-results
GET /api/analysis-runs/{analysis_run_id}/review-queue
GET /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}
GET /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/review-events
POST /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/review-events
POST /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/apply
GET /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/comparison
```

초기 구현은 artifact read/write service로 시작할 수 있다. DB 승격은 append 안전성, 동시성, 권한 모델이 필요해지는 시점에 결정한다.

## Frontend Direction

관리자 화면은 queue row를 클릭했을 때 다음을 나란히 보여야 한다.

```text
Raw input
Initial auto analysis result
Review decision
Final applied result
Difference
```

예시:

```text
Raw input
  null

Initial auto analysis
  proxy 12,400 kWh
  AUTO_WATCH
  reason: missing_amount
  proxy_reason: company_baseline_proxy

Review
  ACCEPTED_EXCEPTION
  comment: baseline 기반 proxy 인정

Applied
  12,400 kWh
  policy: ACCEPT_PROXY

Comparison
  no value change
  human accepted proxy
```

Plotly 또는 SVG evidence chart는 이 비교 구조 안에서 무엇을 설명하는지 명확해야 한다.

- raw observed trend
- initial analysis evidence
- proxy 산정 근거
- final applied result 이후 비교

차트 자체가 최종 판정을 만들지 않는다. 차트는 review queue item의 근거를 좁혀 보여주는 보조 surface다.

## Implementation Slices

권장 순서:

1. `analysis-run-pipeline.md`로 계약 고정
2. generator에 `analysis/analysis_runs.csv`, `analysis/initial_analysis_results.csv`, `analysis/review_queue_items.csv` 추가
3. proxy case를 initial analysis result에 포함
4. `analysis-runs` read API 추가
5. review event append API 추가
6. applied result와 comparison API 추가
7. frontend comparison panel 추가
8. detector threshold와 feedback export 추가

이 순서는 화면을 더 만들기 전에 권한 경계를 먼저 고정하기 위한 것이다.
