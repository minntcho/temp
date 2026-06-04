# Injection Batch Pipeline

## 목적

이 문서는 synthetic 데이터가 한 번 seed 되고 끝나는 구조가 아니라, 운영 변화처럼 계속 추가 주입되고 그 결과가 자동 분석, 검토 큐, 반영 결과 비교까지 이어지는 흐름을 정의한다.

핵심 결론은 혼합형이다.

```text
baseline seed
-> variable injection batch
-> analysis run
-> review queue
-> review event
-> applied result
-> comparison snapshot
```

`baseline seed`는 회사, 사업장, 제품, 장기 baseline, governance-like 기준을 고정한다. `injection batch`는 그 세계 위에 매번 다른 신규 제출 데이터를 추가한다. 즉 주입은 매번 달라질 수 있지만, 그 달라짐은 `batch_id`, `scenario_id`, `random_seed`, `scenario_version`으로 재현 가능해야 한다.

## 왜 seed만으로는 부족한가

고정 seed만 있으면 화면, importer, API wiring은 검증할 수 있다. 하지만 사용자가 검토 후 반영했을 때 그래프가 어떻게 달라지는지, 다음 달 제출이 들어왔을 때 큐가 어떻게 새로 생기는지, proxy가 누적 비교에 어떤 영향을 주는지는 보기 어렵다.

반대로 완전 random만 쓰면 매번 결과가 바뀌어서 검증과 디버깅이 어려워진다. 그래서 기본 구조는 다음처럼 나눈다.

| 계층 | 역할 | 변경성 |
|---|---|---|
| `baseline_seed` | 회사별 정상 이력, master-like 구조, baseline confidence | 낮음 |
| `injection_scenario` | 어떤 종류의 변화가 들어올지 정의 | 중간 |
| `injection_batch` | 특정 시점에 실제로 주입된 rows | 높음 |
| `analysis_run` | batch를 읽고 자동 분석한 결과 | batch마다 생성 |
| `review/apply` | 사람이 판정하고 반영한 결과 | append-only |

## Randomness Policy

주입은 계속 달라질 수 있어야 하지만, 저장된 batch는 반드시 재현 가능해야 한다.

권장 모드:

| mode | 사용처 | 동작 |
|---|---|---|
| `deterministic_demo` | 화면 시연, 회귀 테스트 | 고정 seed와 고정 scenario로 같은 결과 생성 |
| `seeded_random` | 개발 중 다양한 케이스 확인 | 사용자가 지정한 `random_seed`로 다른 결과 생성 |
| `live_random` | 데모에서 매번 변화 확인 | seed를 자동 생성하고 manifest에 저장 |

규칙:

- `random_seed`가 입력되면 같은 `baseline_seed_id`, `scenario_id`, `scenario_version`, `period` 조합에서 같은 batch가 나와야 한다.
- `random_seed`가 없으면 생성기가 seed를 만들고 `injection_batch.json`에 저장한다.
- UI가 "새 데이터 주입"을 누를 때마다 `batch_id`는 새로 생성한다.
- 이미 생성된 batch의 row는 수정하지 않는다. 새 변화는 새 batch로 추가한다.
- 분석 결과와 비교 결과는 `batch_id`와 `analysis_run_id`를 통해 추적한다.

## Entity Boundary

### `baseline_seed`

기준 세계를 만든다. 현재 `db_seed/`, `source_trace/`, `evaluation/` 계약의 상위 실행 단위로 보면 된다.

예:

```json
{
  "baseline_seed_id": "BS-20260529-0001",
  "artifact_run_id": "anomaly_mvp_v1_seed_1",
  "profile_name": "anomaly_mvp_v1",
  "seed": 1,
  "baseline_start": "2024-01",
  "baseline_end": "2026-04",
  "current_period": "2026-05"
}
```

### `injection_scenario`

주입이 어떤 변화를 만들지 정의한다. 이 값은 generator profile 안에 포함하거나 별도 scenario JSON으로 뺄 수 있다.

예:

```json
{
  "scenario_id": "SCN-usage-spike-and-proxy",
  "scenario_version": "1",
  "period": "2026-06",
  "mode": "seeded_random",
  "effects": [
    "normal_monthly_submission",
    "missing_amount_proxy",
    "electricity_intensity_spike",
    "unit_error_blocked"
  ]
}
```

### `injection_batch`

실제 주입 단위다. 사용자가 "데이터 주입"을 한 번 누르면 하나의 batch가 생긴다.

```csv
batch_id,baseline_seed_id,scenario_id,scenario_version,period,mode,random_seed,row_count,created_at,status
IB-202606-0001,BS-20260529-0001,SCN-usage-spike-and-proxy,1,2026-06,seeded_random,42,128,2026-05-29T12:00:00,CREATED
```

batch는 입력 데이터 자체를 보존한다. 분석 결과나 인간 판정은 batch row를 수정하지 않고 별도 artifact로 쌓는다.

### `submitted_activity_row`

batch가 만든 실제 제출 row다. DB seed의 `submissions.csv`, `activity_data.csv`, `validation_logs.csv`에 투영되거나, 후속 구현에서는 batch 전용 `submitted_rows.csv`로 먼저 떨어질 수 있다.

```csv
batch_id,source_row_id,company_id,site_id,product_id,period,material_name,total_power,total_lng,unit_hint,source_type
IB-202606-0001,SRC-000001,C-101,SITE-101,PRD-101,2026-06,Aluminum Sheet,185000,,kWh,synthetic_manual_upload
```

When a submitted activity row is projected into `validation_logs.csv`, that projection is legacy bridge/display compatibility. Direct runtime associations should be represented through `review_context` link artifacts once the related analysis rows exist.

### `expected_effect`

synthetic 검증용 기대 효과다. 운영 정답이 아니라, demo와 테스트가 "이번 주입으로 무엇을 보여줘야 하는가"를 알기 위한 기준이다.

```csv
batch_id,target_id,effect_type,expected_auto_status,expected_queue_item_type,expected_delta_direction,note
IB-202606-0001,SRC-000001,intensity_spike,AUTO_SUSPECTED,ANOMALY_REVIEW,up,electricity intensity should exceed baseline
IB-202606-0001,SRC-000002,missing_amount_proxy,AUTO_WATCH,PROXY_REVIEW,none,proxy should be created from company baseline
```

## Artifact Layout

권장 layout:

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

  injections/
    IB-202606-0001/
      injection_batch.json
      submitted_rows.csv
      expected_effects.csv
      source_trace.csv

  analysis/
    analysis_runs.csv
    initial_analysis_results.csv
    review_queue_items.csv
    review_events.csv
    applied_results.csv
    analysis_comparison.csv

  review_context/
    submission_analysis_queue_links.csv

  comparisons/
    emission_series_initial.csv
    emission_series_applied.csv
    emission_delta_reasons.csv
```

`injections/`는 입력 변화의 보관소다. `analysis/`는 시스템이 분석한 결과다. `comparisons/`는 화면에서 공급망 탄소 배출 현황의 최초 산출값과 검토 후 반영값을 나란히 보여주기 위한 projection이다.

`review_context/` is the runtime association projection for submitted rows and analysis queue items. It replaces `validation_logs.csv` for link-only runtime context, while `validation_logs.csv` remains a legacy bridge/display fixture during transition.

## Execution Flow

```mermaid
flowchart TD
  A["Generate baseline seed"] --> B["Create injection batch"]
  B --> C["Project batch rows to db_seed or submitted_rows"]
  C --> D["Run automatic analysis"]
  D --> E["Write initial_analysis_results"]
  E --> F["Project review_queue_items"]
  F --> G["Admin review_events append"]
  G --> H["Create applied_results"]
  H --> I["Build comparison snapshots"]
  I --> J["Dashboard shows initial vs applied graph"]
```

중요한 경계:

- `injection_batch`는 입력이다.
- `analysis_run`은 자동 분석 실행이다.
- `initial_analysis_result`는 최초 자동 산출 스냅샷이다.
- `review_event`는 사람의 판단 기록이다.
- `applied_result`는 최종 반영 결과다.
- `comparison snapshot`은 최초 산출과 최종 반영을 비교하기 위한 read model이다.

## Analysis Run Linkage

`analysis_runs.csv`에는 batch 입력을 추적할 수 있는 필드가 필요하다. 현재 계약은 다음과 같다.

```csv
analysis_run_id,artifact_run_id,profile_name,input_source,started_at,finished_at,status
```

후속 구현에서 `input_source`는 다음 값을 허용한다.

| input_source | 의미 |
|---|---|
| `db_seed` | 현재 DB seed 전체를 대상으로 분석 |
| `evaluation` | synthetic evaluation artifact를 대상으로 분석 |
| `injection_batch` | 특정 injection batch를 대상으로 분석 |

`input_source=injection_batch`일 때는 `analysis_run_metadata.json` 또는 확장 컬럼에서 `batch_id`를 보존한다. CSV 확장 시 권장 필드는 다음과 같다.

```csv
analysis_run_id,artifact_run_id,batch_id,profile_name,input_source,detector_version,proxy_policy_version,started_at,finished_at,status
```

초기 구현에서는 기존 header를 깨지 않고 `analysis_run_metadata.json`을 추가하는 편이 안전하다.

## Emission Comparison

사용자가 보고 싶은 "공급망 탄소 배출 현황" 비교는 다음 두 series를 나란히 보여주는 것이다.

```text
initial emission series
  자동 분석 직후의 산출값

applied emission series
  review/apply 이후 반영값
```

예상 projection:

```csv
period,scope_or_group,initial_tco2eq,applied_tco2eq,delta_tco2eq,delta_pct,reason_summary
2026-06,supply_chain,8120.5,7890.2,-230.3,-2.84,accepted proxy and corrected one unit error
```

이 projection은 원본 row를 고치는 것이 아니라 `initial_analysis_results`, `review_events`, `applied_results`를 읽어서 만든다. 그래서 사용자는 다음을 동시에 볼 수 있다.

- 자동 산출 그래프
- 검토 후 갱신 그래프
- 어떤 queue item 때문에 차이가 생겼는지
- 값 변경인지 정책 변경인지

## MVP Slices

### PR A: 문서 계약 고정

목표:

- `injection-batch-pipeline.md`를 추가한다.
- `synthetic-db-seed-contract.md`에서 seed와 injection batch의 차이를 연결한다.
- `analysis-run-pipeline.md`에서 `input_source=injection_batch` 방향을 연결한다.

검증:

```powershell
git diff --check
```

### PR B: batch artifact 생성

목표:

- CLI에 `inject` subcommand를 추가한다.
- `injections/<batch_id>/injection_batch.json`, `submitted_rows.csv`, `expected_effects.csv`를 생성한다.
- `random_seed`가 없으면 생성 후 저장한다.
- 같은 seed와 scenario로 같은 batch가 생성되는 테스트를 추가한다.

예상 명령:

```powershell
python -m tools.synthetic_data inject `
  --run-dir out/synthetic_runs/anomaly_mvp_v1_seed_1 `
  --scenario tools/synthetic_data/profiles/injections/monthly_variation.json `
  --period 2026-06 `
  --seed 42
```

### PR C: analysis run이 batch를 읽도록 확장

Current generator output note: injection analysis appends CSV renderers under `exports/analysis/...` and keeps `analysis_run_metadata.json` under `analysis/`.

목표:

- analysis artifact에 `input_source=injection_batch` 실행을 추가한다.
- proxy, field review, anomaly review가 같은 batch에서 생성될 수 있게 한다.
- `analysis_run_metadata.json`으로 `batch_id`, `detector_version`, `proxy_policy_version`을 보존한다.

검증:

- batch row가 `initial_analysis_results.csv`로 투영된다.
- 사람이 볼 항목만 `review_queue_items.csv`로 투영된다.
- proxy는 `initial_analysis_result.proxy_used=true`에 남고, `applied_results.csv`에는 review/apply 전까지 생기지 않는다.

구현 명령:

```powershell
python -m tools.synthetic_data analyze-injection `
  --run-dir out/synthetic_runs/anomaly_mvp_v1_seed_1 `
  --batch-id IB-202606-0042
```

이 명령은 기존 `exports/analysis/analysis_runs.csv`, `exports/analysis/initial_analysis_results.csv`, `exports/analysis/review_queue_items.csv`에 새 `analysis_run_id`를 append한다. `analysis/analysis_run_metadata.json`에는 `batch_id`, `detector_version`, `proxy_policy_version`, `scenario_id`, `random_seed`를 보존한다.

### PR D: dashboard 주입/비교 surface

목표:

- dashboard에서 seed run과 injection batch를 선택할 수 있게 한다.
- "데이터 주입"은 새 batch를 만들고 분석 실행을 트리거한다.
- 공급망 탄소 배출 그래프는 `initial`과 `applied`를 비교 표시한다.
- queue item을 처리하면 comparison projection이 갱신된다.

검증:

- `http://localhost:3001/dashboard`에서 batch 생성 전후 row count가 달라진다.
- review/apply 후 그래프의 `applied` series가 `initial`과 다르게 표시된다.
- queue item detail에서 raw, initial, review, applied, difference가 한 화면에서 이어진다.

## Non-Goals

- 첫 구현에서 production DB ingestion 시스템을 완성하지 않는다.
- random generator가 운영 권한을 가진다고 보지 않는다.
- `expected_effects.csv`를 운영 정답으로 사용하지 않는다.
- 완전한 ML detector를 먼저 붙이지 않는다.
- chart가 review status를 결정하지 않는다. chart는 근거 surface다.

## Open Decisions

1. `analysis_runs.csv` header를 바로 확장할지, `analysis_run_metadata.json`으로 batch linkage를 둘지 결정해야 한다. MVP는 기존 CSV 호환을 위해 metadata 파일이 안전하다.
2. injection batch를 DB에 바로 import할지, 먼저 artifact로 보고 importer가 별도로 읽을지 결정해야 한다. MVP는 artifact-first가 안전하다.
3. `comparisons/` projection을 CSV로 저장할지, API에서 계산할지 결정해야 한다. UI 검증을 빠르게 하려면 CSV 저장이 유리하다.
