# X Resolution Architecture

## 목적

이 문서는 자동 처리에서 해결되지 못한 raw 도메인 항목을 내부 governance id에 맞추거나, 맞출 수 없다는 결론을 감사 가능하게 남기는 공통 절차를 정의한다.

여기서 `X`는 아직 정규화되지 않은 도메인 항목이다.

```text
material
supplier
site
product
process
activity_type
emission_factor
unit
country_or_region
equipment
waste_type
transport_mode
```

공통 목표는 하나다.

```text
raw 표현을 내부 governance id에 연결한다.
```

예를 들면 다음과 같다.

```text
raw: 高导热复合片
target: material_id

raw: 오창 2공장
target: site_id

raw: ABC Chem Co.
target: supplier_id

raw: electricity use
target: activity_type_id
```

이 문서는 [field-review-architecture.md](field-review-architecture.md)가 설명하는 필드 단위 검토를 더 일반화한다. Field review가 특정 필드의 검토 흐름을 설명한다면, X Resolution은 어떤 도메인 항목이든 governance id로 귀속시키는 공통 판단 절차를 설명한다.

## 핵심 원칙

### 중심 객체는 AI가 아니라 X Resolution Task다

이 구조의 중심은 AI가 아니라 `X Resolution Task`다.

```text
X Resolution Task
  -> X Resolution Packet
  -> optional AI Assist Request
  -> Human Governance Decision
  -> Applied Resolution
  -> Audit Comparison
```

AI는 task에 붙는 선택적 보조 이벤트다. AI가 raw 값을 자유롭게 판단하거나 최종 id를 확정하지 않는다.

### AI 입력은 raw row가 아니라 packet이다

AI에게 raw row만 넘기지 않는다. AI가 보는 입력은 시스템이 만든 `X Resolution Packet`이어야 한다.

```text
AI input = raw value + resolver result + candidates + evidence + history + policy + allowed actions
```

즉 AI의 판단 근거는 인터넷, 모델 기억, 일반 상식이 아니라 시스템이 제공한 판단 패킷이다. 일반 언어 지식은 설명과 해석을 도울 수 있지만, governance authority가 될 수 없다.

### AI 사용은 명시적 사용자 요청 이벤트다

AI는 자동으로 실행되지 않는다. 검토자가 검토 화면에서 명시적으로 요청해야 한다.

```text
AI 권장됨 != AI 요청됨
AI 요청됨 != AI 사용됨
AI 사용됨 != 최종 반영됨
```

AI를 쓴 기록뿐 아니라, AI를 쓰지 않은 결정도 필요하면 기록한다. 특히 시스템이 `recommended` 또는 `required_by_policy`로 표시한 항목에서 AI 없이 진행했다면 skip reason이 감사 기록에 남아야 한다.

### 최종 권한은 Human Governance Decision에 있다

AI는 governance id를 추천할 수 있지만 확정하지 않는다.

```text
AI recommendation = assist artifact
Human governance decision = authority
Applied resolution = final projection
```

AI 제안을 채택하는 UI가 있더라도 그것은 decision form prefill이어야 한다. 최종 반영은 사람이 확정한 decision을 통해서만 일어난다.

## 전체 흐름

```text
Raw input
  ↓
Programmatic Resolver
  ↓
Automatically resolved
  or
X Resolution Task created
  ↓
X Resolution Packet built
  ↓
Reviewer chooses whether to request AI assist
  ↓
AI Assist Request / Result
  ↓
Human Governance Decision
  ↓
Applied Resolution
  ↓
Audit Comparison
```

자동 resolver가 권위 있게 해결할 수 있는 항목은 X Resolution Task까지 올라오지 않는다. X Resolution은 자동 처리에서 충분한 권위를 만들지 못한 항목을 위한 절차다.

## Programmatic Resolver

Programmatic Resolver는 AI보다 먼저 실행된다.

역할:

- normalization
- exact match
- approved alias match
- fuzzy candidate retrieval
- scope check
- candidate scoring
- failure reason 생성
- AI recommendation 판단

자동 resolver가 실패하거나 보류하는 대표 이유는 다음과 같다.

| failure_reason | 의미 |
| --- | --- |
| `no_candidate` | 후보가 없음 |
| `ambiguous_candidates` | 후보가 여러 개임 |
| `low_confidence` | 후보는 있지만 신뢰도가 낮음 |
| `scope_mismatch` | 후보는 있으나 supplier, site, company scope가 맞지 않음 |
| `evidence_required` | 증빙 없이는 확정할 수 없음 |
| `new_governance_candidate` | 기존 id가 아니라 신규 등록 가능성이 있음 |
| `policy_review_required` | 영향도 또는 위험도 때문에 정책상 검토가 필요함 |
| `conflicting_evidence` | raw, 증빙, 기존 alias가 서로 충돌함 |

이 실패 이유는 AI와 사람 모두에게 전달되어야 한다. 왜 호출되었는지를 모르는 AI assist는 올바른 보조 판단을 하기 어렵다.

## X Resolution Task

`x_resolution_task`는 사람이 처리해야 하는 업무 단위다.

권장 필드:

```text
task_id
x_type
raw_value
target_governance_id_type
program_status
failure_reason
candidate_count
ai_recommendation
ai_request_status
review_status
apply_status
impact_level
created_at
```

권장 status:

```text
program_status
  pending
  resolved
  proxy_assigned
  ambiguous
  failed

ai_recommendation
  not_needed
  recommended
  required_by_policy

ai_request_status
  not_requested
  queued
  running
  succeeded
  failed
  timeout
  stale
  skipped_with_reason

review_status
  pending
  in_review
  decided

apply_status
  not_applied
  provisional_applied
  applied
```

현재 구현에서는 `ValidationLog`와 `ReviewQueueService`가 초기 review task 역할을 일부 수행한다. 후속 구현에서는 기존 구조를 바로 버리기보다, `ValidationLog` 기반 projection으로 시작할지 별도 `x_resolution_task` 테이블로 분리할지 결정해야 한다.

## X Resolution Candidate

후보는 Programmatic Resolver가 생성한다.

권장 필드:

```text
task_id
governance_id
candidate_name
match_type
program_score
scope_status
reason
```

AI는 후보 목록 밖의 governance id를 최종 선택하면 안 된다. 후보가 없지만 새 id가 필요해 보이면 `recommend_new_governance_candidate`를 제안할 수 있을 뿐이다.

## X Resolution Packet

Packet은 사람과 AI가 함께 보는 판단 자료다. AI 전용 prompt payload가 아니라 감사 가능한 decision support artifact다.

구성:

```text
1. task metadata
2. raw input
3. programmatic resolver result
4. governance catalog candidates
5. source/context
6. evidence bundle
7. historical decisions
8. policy constraints
9. allowed actions
10. required output schema
```

예시:

```json
{
  "task": {
    "task_id": "XRT-000123",
    "x_type": "material",
    "target_governance_id_type": "material_id",
    "failure_reason": "ambiguous_candidates",
    "requested_purpose": "candidate_explanation",
    "input_snapshot_id": "SNAP-7781"
  },
  "raw_input": {
    "raw_value": "高导热复合片",
    "source_column": "material_description",
    "source_system": "supplier_upload",
    "source_row_id": "SUP-2026-000391",
    "language_hint": "zh-CN"
  },
  "context": {
    "supplier_id": "SUP-00192",
    "site_id": "SITE-004",
    "product_family": "battery_module",
    "quantity": 1200,
    "unit": "m2",
    "period": "2026-04",
    "impact_level": "high"
  },
  "program_resolver": {
    "normalized_value": "high thermal conductivity composite sheet",
    "status": "ambiguous_candidates",
    "notes": [
      "No exact approved alias found",
      "Two catalog candidates are semantically close",
      "Supplier-specific alias not registered"
    ]
  },
  "candidates": [
    {
      "governance_id": "MAT_THERMAL_PAD",
      "name": "Thermal Interface Pad",
      "status": "active",
      "known_aliases": ["thermal pad", "TIM pad"],
      "scope": ["battery_module"],
      "program_score": 0.72,
      "program_reason": "thermal + sheet-like form"
    },
    {
      "governance_id": "MAT_GRAPHITE_SHEET",
      "name": "Graphite Thermal Sheet",
      "status": "active",
      "known_aliases": ["graphite sheet", "thermal graphite sheet"],
      "scope": ["battery_module"],
      "program_score": 0.68,
      "program_reason": "thermal conductivity sheet"
    }
  ],
  "evidence": [
    {
      "evidence_id": "DOC-991",
      "type": "supplier_spec",
      "snippet": "Thermal conductive composite sheet, filler: alumina, thickness 0.5mm",
      "source_ref": "supplier_spec_2026_04.pdf"
    }
  ],
  "historical_decisions": [
    {
      "raw_value": "thermal composite sheet",
      "supplier_id": "SUP-00192",
      "decision": "request_evidence",
      "reason": "Composition not confirmed"
    }
  ],
  "allowed_actions": [
    "recommend_existing_governance_id",
    "recommend_register_alias",
    "recommend_new_governance_candidate",
    "recommend_request_evidence",
    "recommend_reject"
  ]
}
```

## 판단 근거 우선순위

AI와 사람 모두 같은 우선순위를 따라야 한다.

### 1. 내부 governance catalog

가장 높은 권위는 내부 catalog다.

```text
material_id
supplier_id
site_id
activity_type_id
emission_factor_id
```

AI는 catalog에 없는 id를 만들어내면 안 된다.

### 2. 승인된 alias와 기존 mapping

이미 사람이 승인한 alias는 강한 근거다.

```text
铝板 -> MAT_ALUMINUM_SHEET
scope: supplier A
approved_by: admin
approved_at: 2026-04-12T09:30:00Z
```

승인된 alias가 있으면 Programmatic Resolver가 먼저 처리해야 한다.

### 3. 원본 row와 source context

Raw value는 주변 문맥과 함께 봐야 한다.

```text
source_column
source_file
source_system
supplier_id
site_id
product_id
period
quantity
unit
invoice line description
purchase category
```

예를 들어 `sheet`는 문맥에 따라 aluminum sheet, graphite sheet, separator sheet, thermal pad sheet가 될 수 있다.

### 4. 증빙 문서

특히 material resolution에서는 증빙이 중요하다.

```text
MSDS
TDS
spec sheet
invoice
purchase order
supplier declaration
email
inspection report
```

AI가 증빙에서 추출한 내용은 다음처럼 분리해야 한다.

```text
evidence_backed
  문서에 직접 있음

inferred
  문맥상 추정
```

### 5. 과거 governance decision

비슷한 케이스의 과거 결정은 좋은 근거다.

```text
same raw text
same supplier
same source system
same product family
similar normalized text
previously approved governance_id
previously rejected candidate
```

다만 폐기된 id, 오래된 catalog version, policy 변경은 주의해야 한다.

### 6. 일반 언어와 상식

AI가 잘하는 영역이지만 가장 낮은 권위다.

가능한 역할:

- 외국어 표현 해석
- 약어 해석
- 문장, 메일, 증빙에서 의미 추출
- 후보 간 차이 설명
- RFI 문장 작성

일반 언어 해석만으로 governance id를 확정하면 안 된다.

## AI Assist Request

AI assist는 X Resolution Task에 붙는 명시적 사용자 요청이다.

권장 필드:

```text
request_id
task_id
purpose
requested_by
requested_at
input_snapshot_id
packet_hash
status
model_version
prompt_version
```

대표 purpose:

```text
candidate_explanation
candidate_comparison
evidence_summary
rfi_draft
new_governance_candidate_packet
anomaly_explanation
```

AI 요청 버튼은 편의 기능이 아니라 감사 이벤트다.

```text
이 항목에 대해 AI 보조 판단을 요청한다.
요청과 결과 사용 여부를 감사 기록에 남긴다.
```

요청 시점에는 입력 snapshot과 packet hash가 고정되어야 한다. 결과가 돌아왔을 때 현재 task version과 맞지 않으면 `stale`로 처리하고 자동 반영하지 않는다.

## AI Assist Result

AI 출력은 governance id 확정이 아니라 recommendation이다.

권장 구조:

```json
{
  "recommended_action": "recommend_request_evidence",
  "candidate_ranking": [
    {
      "governance_id": "MAT_THERMAL_PAD",
      "fit": "possible",
      "reason": "증빙에 thermal conductive composite sheet와 alumina filler가 있으나 catalog 정의와 grade가 완전히 일치하는지 불확실함.",
      "evidence_ids": ["DOC-991"]
    },
    {
      "governance_id": "MAT_GRAPHITE_SHEET",
      "fit": "unlikely",
      "reason": "증빙상 alumina filler가 언급되어 graphite sheet와 직접 일치한다고 보기 어려움.",
      "evidence_ids": ["DOC-991"]
    }
  ],
  "evidence_backed_findings": [
    {
      "finding": "증빙에 thermal conductive composite sheet라는 표현이 있음",
      "evidence_id": "DOC-991"
    },
    {
      "finding": "증빙에 alumina filler가 언급됨",
      "evidence_id": "DOC-991"
    }
  ],
  "inferences": [
    "기존 graphite sheet보다는 세라믹 필러 기반 thermal interface material일 가능성이 있음"
  ],
  "missing_information": [
    "정확한 composition ratio",
    "supplier material code",
    "MSDS 또는 TDS"
  ],
  "rfi_draft": "해당 소재의 MSDS/TDS, 성분비, supplier material code, 적용 제품군을 제출해 주세요.",
  "warnings": [
    "제공된 정보만으로 기존 material_id 확정은 위험함"
  ]
}
```

AI 결과가 해야 하는 일:

- 후보 비교 설명
- 증빙 기반 사실 추출
- 추론 분리
- 누락 정보 정리
- RFI 초안 작성
- 신규 governance candidate packet 제안

AI 결과가 하면 안 되는 일:

- 내부 catalog 밖 id를 만들어 최종값으로 사용
- evidence 없이 성분이나 규격 단정
- 후보 목록 밖 id를 최종 선택
- final material_id, supplier_id, site_id 확정
- 이전 사람 결정이나 정책보다 높은 권위를 가짐
- stale snapshot 결과를 현재 결정으로 사용

## Human Governance Decision

사람의 결정이 최종 권위다.

권장 필드:

```text
decision_id
task_id
decision_type
selected_governance_id
alias_to_register
new_candidate_id
decided_by
decided_at
reason
ai_usage
used_ai_request_ids
```

대표 decision type:

```text
match_existing_governance_id
register_alias
create_new_governance_candidate
request_evidence
reject
keep_proxy
```

AI 사용 여부는 별도로 기록한다.

```text
ai_usage
  not_requested
  requested_not_used
  viewed_only
  adopted
  partially_adopted
  explicitly_rejected
  skipped_with_reason
```

AI 결과가 있었다는 사실과 사람이 그것을 최종 결정에 사용했다는 사실은 다르다.

```text
AI 제안 채택 = decision form prefill
최종 반영 = 관리자 확정
```

## Applied Resolution

Applied Resolution은 Human Governance Decision 이후 생성되는 최종 projection이다.

권장 필드:

```text
task_id
final_governance_id
proxy_id
finality
affected_row_count
applied_at
```

`finality` 예시:

```text
final
provisional_proxy
not_applied
evidence_pending
rejected
```

## X별 근거 차이

공통 구조는 같지만 X 타입별로 필요한 evidence field가 다르다.

### material

```text
raw material name
supplier
product family
quantity/unit
MSDS/TDS/spec
composition
grade
supplier material code
existing material catalog
approved aliases
```

### supplier

```text
raw supplier name
tax id/business number
address
country
existing supplier master
approved aliases
invoice/PO evidence
```

### site

```text
raw site name
country/region
company/entity
address
production line
existing site master
site aliases
source system
```

### product

```text
raw product name/code
SKU
BOM context
product family
line
customer/project
product master candidates
```

### activity_type

```text
raw activity label
unit
source system
meter type
expense category
existing activity taxonomy
allowed scope category
```

### emission_factor

```text
activity_type
region
period
unit
factor source
valid_from/to
factor catalog
policy hierarchy
```

## UI 방향

### Review Queue

Review Queue는 사람이 처리해야 하는 X Resolution Task 목록이다.

Row 또는 detail panel은 다음을 보여준다.

```text
원본
목표 governance id type
자동 처리 결과
failure_reason
candidate list
AI recommendation
AI request status
AI result summary
관리자 decision actions
```

AI 영역 예시:

```text
AI 권장
  권장됨
  사유: 외국어 자유서술 + 후보 없음 + 증빙 첨부 + high impact
  [AI 검토 요청]

AI 요청
  요청자: min
  목적: new_governance_candidate_packet
  상태: 완료
  [AI 패킷 보기]
```

초기 제품에서는 별도 top-level 화면보다 Review Queue 필터가 더 적합하다.

```text
전체
material
numeric
AI 권장
AI 요청됨
AI 실패
AI 오래됨
증빙 요청
```

AI 요청 현황이 운영상 중요해지면 별도 화면으로 승격한다.

### Applied Comparison / Audit

Applied Comparison은 결정 이후 감사 화면이다.

표시 항목:

```text
raw input
program result
AI recommendation
AI request/result/usage
human decision
applied resolution
diff
```

이 화면은 검토할 후보 목록을 반복해서 보여주는 곳이 아니라, 결정 이후 어떤 근거와 행위가 최종 반영으로 이어졌는지 확인하는 곳이다.

## Material First Slice

첫 구현 대상은 `material`이 가장 적합하다.

이유:

- 소재명은 언어, alias, 증빙, 성분, 문맥이 중요하다.
- 현재 review queue의 `activity_data.raw_input`과 자연스럽게 연결된다.
- 기존 문서의 `MaterialCatalog`, `MaterialAlias` 방향과 맞는다.
- AI가 실제로 도울 수 있는 영역이 많다.

초기 material slice 목표:

```text
raw material name
-> programmatic candidate resolver
-> material X Resolution Task
-> optional AI Assist Request using X Resolution Packet
-> human decision
-> applied/audit projection
```

수치 이상치는 첫 X Resolution 대상이 아니다. 수치, 단위, proxy는 대부분 programmatic analysis와 policy review로 먼저 다루고, AI는 설명이나 RFI 초안 보조에 머문다.

## 기존 문서와의 관계

### field-review-architecture

[field-review-architecture.md](field-review-architecture.md)는 `activity_data.raw_input`, `total_power` 같은 필드 단위 검토를 설명한다. X Resolution은 그중 governance id 귀속이 필요한 항목을 일반화한다.

### analysis-run-pipeline

[analysis-run-pipeline.md](analysis-run-pipeline.md)는 initial result와 review queue item이 생성되는 실행 흐름을 설명한다. X Resolution Task는 그 review queue item 중 도메인 항목 귀속이 필요한 업무의 명확한 모델이다.

### anomaly-review-workbench

[anomaly-review-workbench.md](anomaly-review-workbench.md)는 수치 후보, evidence, human review status를 다룬다. Anomaly가 항상 X Resolution은 아니지만, anomaly 원인이 `activity_type`, `unit`, `site`, `factor` 매칭 실패라면 해당 X Resolution Task로 연결할 수 있다.

### injection-batch-pipeline

[injection-batch-pipeline.md](injection-batch-pipeline.md)는 X Resolution Task를 생성하는 synthetic input으로 확장할 수 있다. 예를 들어 material no-candidate, supplier ambiguity, site scope mismatch를 batch effect로 만들 수 있다.

## Non-Goals

- AI가 governance id를 자동 확정하지 않는다.
- AI가 내부 catalog 밖 id를 만들어 최종값으로 쓰지 않는다.
- 모든 row를 AI로 검토하지 않는다.
- 모든 domain entity를 한 번에 구현하지 않는다.
- 첫 구현에서 완전한 material master를 만들지 않는다.
- 수치 이상치 detector를 X Resolution으로 흡수 통합하지 않는다.

## Open Decisions

1. `x_resolution_task`를 바로 DB 테이블로 만들지, 초기에는 `ValidationLog` JSON을 adapter로 사용할지 결정해야 한다.
2. `X Resolution Packet`을 저장 artifact로 남길지, 요청 시점에 재구성하고 hash만 남길지 결정해야 한다.
3. Material catalog와 alias를 기존 `Product`/`ActivityData` 주변에 임시로 둘지, 별도 catalog 테이블로 분리할지 결정해야 한다.
4. AI assist result를 X Resolution Task에 직접 붙일지, 범용 `ai_assist_request` / `ai_assist_result`로 둘지 결정해야 한다.
5. `required_by_policy` 항목에서 AI 없이 확정하는 것을 허용하되 skip reason을 필수로 할지, 확정 자체를 막을지 결정해야 한다.
6. Applied Comparison에서 unresolved 또는 provisional proxy를 어떻게 시각화할지 결정해야 한다.

## 한 문장 원칙

```text
X Resolution은 자동 처리에서 끝나지 않은 도메인 항목을 내부 governance id로 귀속시키는 감사 가능한 절차이고, AI는 시스템이 만든 X Resolution Packet 안에서만 판단을 보조하는 사용자 요청 이벤트다.
```
