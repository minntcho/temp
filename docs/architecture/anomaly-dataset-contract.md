# Anomaly Dataset Contract

## 목적

이 문서는 이상치 탐지용 synthetic dataset이 어떤 파일과 의미를 가져야 하는지 정의한다.

기존 `Synthetic DB Seed Contract`는 앱 DB와 Review Queue smoke를 검증하기 위한 `db_seed` 계약이다. 이 문서는 그 위에 얹히는 분석/평가용 계약이다. 핵심 차이는 다음과 같다.

- `db_seed/`는 현재 앱 DB에 import된다.
- `evaluation/`은 이상치 탐지기와 review workbench를 검증하기 위한 artifact다.
- `evaluation/`은 운영 정답이 아니라 synthetic 평가 기준이다.
- generator는 이상치 후보와 기대 review case를 만들 수 있지만, 운영 데이터의 최종 status를 확정하지 않는다.

`truth/`라는 디렉터리명은 사용하지 않는다. 생성기가 운영상 진실을 만든다는 오해를 피하기 위해 테스트 기준 산출물은 `evaluation/` 아래에 둔다.

자동 분석 실행 결과는 `evaluation/`에 넣지 않는다. 시스템이 실제 분석을 수행해서 만든 `analysis_run`, `initial_analysis_result`, `review_queue_item`, `applied_result`, `comparison` 계약은 `docs/architecture/analysis-run-pipeline.md`에서 다룬다.

## Dataset Profiles

### `review_smoke`

현재 구현된 최소 프로필이다.

- 목적: CSV 생성, DB import, Review Queue 화면 확인
- 기간: 단일 reporting month
- 중심 산출물: `db_seed/`, `source_trace/`
- 이상치 품질 평가는 하지 않는다.

### `anomaly_mvp_v1`

회사별 baseline 기반 이상치 탐지 MVP를 위한 프로필이다.

- 목적: 회사별 정상 이력, 이상 후보, evidence panel, human review loop 검증
- baseline 기간: `2024-01`부터 `2026-04`까지
- current submission 기간: `2026-05`
- 회사 수: 16개
  - tier0 buyer 1개
  - large supplier 3개
  - mid supplier 4개
  - small supplier 8개
- 중심 산출물: `evaluation/`
- `db_seed/`는 current month의 대표 review rows만 담는다.

### `anomaly_benchmark_v1`

탐지 알고리즘 비교와 threshold 튜닝을 위한 큰 프로필이다.

- 목적: detector 성능 비교, false positive/false negative 분석
- baseline 기간: 36개월 이상
- 회사 수: 50개 이상
- 중심 산출물: `evaluation/`
- 앱 화면 검증보다 batch evaluation을 우선한다.

## Output Layout

`anomaly_mvp_v1`은 기존 산출물에 `evaluation/`을 추가한다.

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
```

`analysis/` 디렉터리는 이 문서의 책임 밖이다. `evaluation/anomaly_candidates.csv`는 detector 후보이며, 사람이 처리해야 하는 `review_queue_items.csv`와 동일하지 않다.

`db_seed/validation_logs.csv` in this layout is a legacy bridge/projection fixture. New synthetic anomaly bundles prove direct runtime review associations through `review_context/submission_analysis_queue_links.csv` and `artifacts/review_context/submission_analysis_queue_links.jsonl` when analysis artifacts are present.

## Core Grain

기본 관측 단위는 월별 활동 관측값이다.

```text
monthly_activity_observation
= 한 회사의 한 사업장/라인/미터/제품/활동유형이 특정 월에 기록한 사용량
```

최소 key:

```text
company_id
site_id
activity_type
period
```

확장 key:

```text
company_id
site_id
line_id
meter_id
product_id
activity_type
period
```

`line_id`와 `meter_id`는 초기 DB 모델에 직접 대응되지 않아도 `evaluation/`에는 포함한다. detector와 evidence panel은 이 grain이 있어야 line-level drift, meter calibration issue, peer comparison을 설명할 수 있다.

## Files

### `company_profiles.csv`

회사별 정상 패턴과 데이터 품질 성격을 정의한다.

```csv
company_id,company_name,tier,company_type,size_class,data_quality_level,region,production_volatility,seasonality_strength,reporting_delay_probability,missing_rate,unit_error_rate,site_alias_rate
C-101,Alpha Material,tier1,material_supplier,large,medium,KR,0.08,0.12,0.03,0.01,0.005,0.02
```

권장 값:

- `company_type`: `buyer`, `large_supplier`, `mid_supplier`, `small_supplier`, `material_supplier`, `logistics_supplier`, `office_only_supplier`
- `size_class`: `enterprise`, `large`, `mid`, `small`
- `data_quality_level`: `high`, `medium`, `low`

### `monthly_baseline.csv`

이상치가 없었을 때 기대되는 정상값이다.

```csv
period,company_id,site_id,line_id,meter_id,product_id,activity_type,baseline_amount,unit,baseline_production,baseline_intensity,baseline_co2e_kg
2026-01,C-101,SITE-001,LINE-001,MTR-001,PRD-001,electricity,120000,kWh,50000,2.4,55800
```

`baseline_intensity`는 `baseline_amount / baseline_production`이다. 생산량과 무관한 활동유형은 `baseline_production`을 비울 수 있지만, 그 경우 detector는 intensity가 아니라 절대 사용량이나 peer 기준을 사용해야 한다.

### `monthly_observed.csv`

baseline에 계절성, 노이즈, 데이터 품질 이슈, operational anomaly를 반영한 관측값이다.

```csv
observation_id,period,company_id,site_id,line_id,meter_id,product_id,activity_type,observed_amount,unit,production_volume,observed_intensity,observed_co2e_kg,is_anomaly,anomaly_event_id
OBS-202601-C101-S001-L001-M001-ELEC,2026-01,C-101,SITE-001,LINE-001,MTR-001,PRD-001,electricity,185000,kWh,49000,3.7755,86025,true,AE-0001
```

### `anomaly_events.csv`

event-level label이다. 이상치는 개별 row mutation이 아니라 기간과 원인을 가진 event로 주입한다.

```csv
anomaly_event_id,company_id,target_grain,target_id,activity_type,start_period,end_period,anomaly_type,severity,direction,root_cause
AE-0001,C-101,line,LINE-001,electricity,2026-01,2026-03,gradual_drift,high,up,meter_calibration_drift
```

권장 `anomaly_type`:

- `usage_spike`
- `usage_drop`
- `level_shift`
- `gradual_drift`
- `intensity_spike`
- `production_energy_decoupling`
- `seasonal_break`
- `missing`
- `duplicate`
- `unit_error`
- `period_error`
- `site_alias`

### `anomaly_candidates.csv`

자동 탐지기가 만든 review 대상 후보이다.

```csv
candidate_id,company_id,site_id,line_id,meter_id,product_id,activity_type,period_start,period_end,metric,auto_status,score,severity,reason_code,baseline_value,observed_value,delta_pct,baseline_window_start,baseline_window_end,created_at
AC-0001,C-101,SITE-003,LINE-011,MTR-044,PRD-012,electricity,2026-01,2026-01,energy_intensity,AUTO_SUSPECTED,0.91,HIGH,intensity_spike,2.4,3.9,62.5,2024-01,2025-12,2026-05-29T10:00:00
```

`auto_status`는 자동 탐지 결과이며 사람이 덮어쓰지 않는다.

허용 값:

- `AUTO_CLEAR`: 정상 범위
- `AUTO_WATCH`: 약한 이상 신호
- `AUTO_SUSPECTED`: 인간 검토가 필요한 명확한 후보
- `AUTO_BLOCKED`: 데이터 품질 또는 이력 부족으로 계산 불가

권장 `reason_code`:

- `missing_amount`
- `unit_error`
- `period_mismatch`
- `insufficient_history`
- `point_spike`
- `gradual_drift`
- `level_shift`
- `intensity_spike`
- `peer_outlier`
- `production_energy_decoupling`
- `seasonal_break`

### `baseline_confidence.csv`

회사 또는 grain별 baseline 신뢰도를 기록한다.

```csv
company_id,site_id,line_id,activity_type,period,baseline_rows,history_months,peer_rows,baseline_confidence
C-101,SITE-003,LINE-011,electricity,2026-01,2400,24,1800,high
C-201,SITE-019,LINE-044,natural_gas,2026-01,180,24,1200,low
```

신뢰도 값:

- `high`: 자체 이력이 충분하다.
- `medium`: 자체 이력과 peer baseline을 함께 사용한다.
- `low`: 자체 이력이 부족하므로 자동 status를 보수적으로 내려야 한다.

### `review_seed_cases.csv`

UI와 human review workflow를 검증하기 위한 기대 판정 케이스다.

```csv
candidate_id,expected_review_status,expected_resolution_status,visual_hint
AC-0001,HUMAN_CONFIRMED,OPEN,생산량은 감소했는데 전력 intensity가 3개월 연속 상승
AC-0002,HUMAN_DISMISSED,CLOSED,전년동월 seasonal peak와 유사해 정상 가능성이 높음
AC-0003,NEEDS_EVIDENCE,RFI_PENDING,raw source 간 값이 충돌해 증빙 확인 필요
```

이 파일은 운영 판정이 아니라 synthetic UI 평가 기준이다.

### `source_to_observation_map.csv`

관측값과 raw source의 연결을 보존한다.

```csv
run_id,observation_id,source_type,source_ref,source_row_id,period,company_id,field_path
anomaly_mvp_v1_seed_1,OBS-202601-C101-S001-L001-M001-ELEC,ems_meter_jsonl,meter_readings_2026_01.jsonl,EMS-202601-000044,2026-01,C-101,monthly_observed.observed_amount
```

## Generation Order

이상치용 synthetic data는 다음 순서로 만든다.

```text
company profile 생성
-> site/line/meter/product 구조 생성
-> 생산량 계획 및 월별 생산량 생성
-> company/activity intensity profile 적용
-> monthly_baseline 생성
-> anomaly event 주입
-> monthly_observed 생성
-> auto candidate 생성
-> review_seed_cases 생성
-> current month 대표 row를 db_seed에 투영
```

생산량과 에너지 사용량은 따로 랜덤 생성하지 않는다. 생산량을 먼저 만들고, activity별 intensity profile을 적용한 뒤 anomaly event를 반영한다.

## MVP Scale

`anomaly_mvp_v1` 권장 규모:

```yaml
period:
  baseline_start: "2024-01"
  baseline_end: "2026-04"
  current_month: "2026-05"

companies:
  tier0_buyers: 1
  tier1_large_suppliers: 3
  tier2_mid_suppliers: 4
  tier2_small_suppliers: 8

activity_types:
  - electricity
  - natural_gas
  - steam
  - diesel

anomaly_rates:
  data_quality_anomaly_rate: 0.03
  operational_anomaly_rate: 0.02
  severe_anomaly_rate: 0.005
```

대략적인 관측량은 회사 배분에 따라 달라지지만, MVP는 수만 row 수준까지 허용한다. 단위 테스트는 이보다 작은 fixture profile을 사용한다.

## Non-Goals

- 첫 단계에서 IsolationForest 같은 모델을 바로 붙이지 않는다.
- `evaluation/` artifact를 바로 운영 DB 테이블로 승격하지 않는다.
- 자동 후보가 인간 판정이나 resolution status를 직접 바꾸지 않는다.
- generator가 governance ID, 신규 소재 등록, 운영 승인 상태를 확정하지 않는다.
