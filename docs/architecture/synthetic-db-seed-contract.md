# Synthetic DB Seed Contract

## Status

Legacy CSV helper scope (2026-06-04):

- `import_synthetic_artifact_bundle()` is the default backend import CLI path.
- manifest-declared `artifacts/db_seed/*.jsonl` rows are canonical for artifact-bundle import.
- `exports/db_seed/*.csv` is the generated compatibility path; `db_seed/*.csv` is historical fallback for `import_synthetic_seed_run()` direct-helper tests.
- Historical `db_seed/*.csv` fallback exists only for older bundles and direct-helper compatibility tests.
- The canonical generator handoff contract lives in `generator-artifact-contract.md`; this document preserves the legacy CSV seed shape for compatibility, fixture review, and explicit direct-helper coverage.

## 목적

이 문서는 synthetic data generator가 이 레포에 제공해야 하는 최소 인터페이스를 정의한다.

이번 방향은 `minntcho/temp`의 범용 `master/raw_sources/truth` 산출물을 그대로 유지하는 것이 아니라, 현재 레포의 DB 모델과 Review Queue 흐름을 검증하기 쉬운 `db_seed` 산출물로 재구성하는 것이다.

핵심 경계는 다음과 같다.

- generator는 파일을 만든다.
- generator는 DB에 직접 쓰지 않는다.
- generator는 정규화, scikit-learn 판정, AI 판정의 권한을 갖지 않는다.
- artifact-bundle importer는 manifest-declared `artifacts/db_seed/*.jsonl` rows를 DB 모델에 적재한다.
- direct CSV helper는 `exports/db_seed/*.csv`를 우선 읽고, older bundle compatibility를 위해 `db_seed/*.csv`로 fallback한다.
- Review Queue와 Transformation Dashboard의 `ValidationLog` JSON payload 의존은 legacy bridge/projection compatibility다.

## Output Layout

```text
out/synthetic_runs/<run_id>/
  manifest.json
  generation_report.json
  artifacts/
    db_seed/
      companies.jsonl
      sites.jsonl
      products.jsonl
      submissions.jsonl
      activity_data.jsonl
      validation_logs.jsonl
    source_trace/
      source_to_seed_map.jsonl
  exports/
    db_seed/
      companies.csv
      sites.csv
      products.csv
      submissions.csv
      activity_data.csv
      validation_logs.csv
    source_trace/
      source_to_seed_map.csv
```

`truth`라는 이름은 쓰지 않는다. 이 생성기는 운영 정답을 만드는 도구가 아니라, 검토 흐름에 들어갈 문제 입력과 기대 상태를 만드는 개발용 도구다.

이상치 탐지용 장기 baseline, observed series, anomaly candidate, review seed case는 `db_seed/`에 넣지 않는다. 해당 산출물은 `evaluation/` artifact로 분리하며, 계약은 `docs/architecture/anomaly-dataset-contract.md`에서 다룬다.

자동 분석기가 seed나 evaluation artifact를 읽고 만든 실행 결과는 `analysis/` artifact로 분리한다. `analysis/`의 `analysis_runs.csv`, `initial_analysis_results.csv`, `review_queue_items.csv`, `review_events.csv`, `applied_results.csv`, `analysis_comparison.csv` 계약은 `docs/architecture/analysis-run-pipeline.md`에서 다룬다.

## Injection Batch Link

`db_seed/`는 기준 seed를 앱 DB에 넣기 위한 입력 계약이다. 반복 주입으로 매번 다른 신규 제출 데이터를 만들고, 그 batch가 분석 실행과 검토 후 비교로 이어지는 흐름은 `docs/architecture/injection-batch-pipeline.md`에서 다룬다.

핵심 경계는 다음과 같다.

- `db_seed/`: 기준 세계와 smoke 입력
- `injections/`: 특정 시점에 추가로 들어온 신규 제출 batch
- `analysis/`: seed 또는 injection batch를 읽고 시스템이 만든 자동 분석 결과
- `comparisons/`: 최초 자동 산출값과 review/apply 이후 반영값의 비교 projection

즉 generator가 한 번 만든 seed는 baseline이고, "데이터 주입" 버튼이나 CLI가 만드는 변화는 별도 `injection_batch`로 남긴다. 기존 seed row를 덮어써서 변화를 표현하지 않는다.

## DB Seed Files

### `companies.csv`

`database.models.Company`에 대응한다.

```csv
company_id,company_name,tier_level
```

### `sites.csv`

`database.models.Site`에 대응한다.

```csv
site_id,company_id,site_name,is_active,note
```

### `products.csv`

`database.models.Product`에 대응한다.

```csv
product_id,product_name,company_id
```

### `submissions.csv`

`database.models.Submission`에 대응한다. importer는 비어 있는 nullable/date/json 필드를 DB 기본값 또는 `NULL`로 처리할 수 있다.

```csv
sub_id,company_id,product_id,site_id,workflow_status,dqr_level,dqr_reason,rfi_reason,submission_type,allocation_method,total_tco2eq,reporting_month,is_proxy
```

### `activity_data.csv`

`database.models.ActivityData`에 대응한다.

```csv
act_id,sub_id,raw_input,normalized_material,raw_input_data,total_power,total_lng,allocated_ratio
```

`normalized_material`은 의도적으로 비워둘 수 있다. 이 값은 generator가 확정하는 값이 아니라, 이후 review pipeline과 관리자 판단이 다루는 값이다.

### `validation_logs.csv`

`database.models.ValidationLog`에 대응한다.

```csv
log_id,sub_id,raw_input,ai_suggestion,rfi_template_draft,status
```

Compatibility note (2026-06-04):

- `validation_logs.csv` remains part of the generated seed bundle for legacy review queue projection and fallback compatibility.
- New synthetic review runtime links are emitted separately as `review_context/submission_analysis_queue_links.csv` and `artifacts/review_context/submission_analysis_queue_links.jsonl`.
- `ValidationLog.rfi_template_draft` should not be treated as review authority for new runtime paths. `SubmissionAnalysisQueueLink` is the primary synthetic input for link-only review runtime context once seed and analysis artifacts are imported.

`status`는 queue 상태이며 초기값은 `OPEN`이다. 실제 field-level decision은 `rfi_template_draft` JSON 안에 들어간다. 이 구조는 현재 `ReviewQueueService.legacy_flat_from_validation_log()`가 읽는 방식과 맞춘 것이다.

예시:

```json
{
  "field_path": "activity_data.raw_input",
  "field_label": "소재명",
  "raw_value": "铝板",
  "normalized_value": "铝板",
  "engine": "synthetic_import",
  "decision": "mapped_candidate",
  "candidate_json": [
    {
      "entity_type": "material",
      "entity_id": "MAT_ALUMINUM_SHEET",
      "canonical_name": "Aluminum Sheet",
      "matched_alias": "铝板",
      "language_code": "zh",
      "similarity_score": 1.0
    }
  ],
  "confidence": 1.0,
  "ai_status": "not_run",
  "admin_action": "match_existing_material",
  "status": "open"
}
```

## Source Trace

### `source_to_seed_map.csv`

`source_trace`는 importer와 평가 도구가 seed row의 출처를 추적하기 위한 개발용 파일이다.

```csv
run_id,scenario_key,source_type,source_ref,source_row_id,seed_table,seed_pk,field_path,expected_decision
```

`expected_decision`은 개발 평가 기준이다. 운영에서 자동 확정 권한을 갖지 않는다.

## Bundled Smoke Scenarios

`tools/synthetic_data/profiles/review_smoke.json`은 최소 검토 큐를 만들기 위한 smoke profile이다.

포함 케이스:

- 중국어 소재 alias: `铝板` -> `mapped_candidate`
- 영국식 철자 변형: `Aluminium Sheet` -> `mapped_candidate`
- 미등록 소재: `高导热复合片` -> `evidence_required`
- 전력 사용량 이상치: `12000 kWh` -> `numeric_outlier`
- 단위 변환 확인: `13600 kWh` -> `13.6 MWh`
- 공장명 alias: `Gumi` -> `ambiguous_candidates`

`review_smoke`의 `numeric_outlier`는 화면과 API wiring을 확인하기 위한 단일 후보다. 회사별 이상치 탐지 품질을 평가하려면 `anomaly_mvp_v1`처럼 최소 24개월 baseline과 `evaluation/anomaly_candidates.csv`가 있는 profile을 사용한다.

## CLI

```powershell
python -m tools.synthetic_data generate `
  --profile tools/synthetic_data/profiles/review_smoke.json `
  --profile-name review_smoke `
  --out-dir out/synthetic_runs/review_smoke_seed_1 `
  --seed 1
```

또는 bundled profile 이름만 사용할 수 있다.

```powershell
python -m tools.synthetic_data generate `
  --profile-name review_smoke `
  --out-dir out/synthetic_runs/review_smoke_seed_1 `
  --seed 1
```

## 다음 단계

Current state: artifact-bundle import reads manifest JSONL artifacts. This CSV contract remains for the explicit legacy direct helper and compatibility fixtures.

권장 importer 정책:

- synthetic ID는 `9000` 이상만 사용한다.
- 기존 수동 seed와 충돌하지 않는다.
- 같은 synthetic ID가 다시 들어오면 upsert 또는 replace한다.
- `validation_logs.rfi_template_draft`는 JSON 문자열 그대로 보존한다.
- `source_trace`는 운영 테이블이 아니라 개발 평가용으로 유지한다.

## Importer

Current default backend CLI import goes through `backend/tools/import_synthetic_seed.py`, which calls `import_synthetic_artifact_bundle()` and imports manifest-declared JSONL seed artifacts. The older `import_synthetic_seed_run()` helper remains for direct CSV compatibility coverage; do not treat it as artifact-bundle source of truth.

`import_synthetic_seed_run()` reads generated CSV compatibility rows from `exports/db_seed/*.csv` first and falls back to historical `db_seed/*.csv` paths for older bundles. The artifact-bundle importer remains JSONL-first and manifest-declared.

New generated bundles place direct-helper CSV compatibility rows under `exports/db_seed/`; `source_trace` remains a development/evaluation artifact and is not written to the DB.

실행 예시:

```powershell
cd backend
python tools/import_synthetic_seed.py --run-dir ../out/synthetic_runs/review_smoke_seed_1
```

importer는 `company_id`, `site_id`, `product_id`, `sub_id`, `act_id`, `log_id`와 주요 FK가 `9000` 미만이면 실패한다. 이 안전장치는 synthetic seed가 기존 수동/운영 데이터를 덮어쓰지 않게 하기 위한 것이다.
