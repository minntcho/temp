# Multi-Tier Workflow Architecture

## 목적

이 문서는 현재 PCF 계산 중심 구조를 multi-tier 공급망 데이터를 수집하고, 정규화하고, 검토하고, accepted emission으로 승격한 뒤, 재현 가능한 rollup snapshot으로 고정하는 workflow architecture로 재정의한다.

핵심 전환은 다음과 같다.

```text
이전 중심:
calculate_pcf

새 중심:
DataRequest
-> SubmissionPackage
-> AnalysisRun
-> NormalizationResult / QualitySignal / XResolutionTask
-> IssueThread
-> ReviewDecision
-> AcceptedEmission
-> RollupSnapshotItem
-> RollupSnapshot
```

이 시스템은 즉시 PCF 값을 계산해 반환하는 계산기가 아니다. 여러 tier에서 제출된 데이터를 governance workflow를 통해 신뢰 가능한 rollup input으로 승격하고, 그 입력 집합을 특정 정책과 버전에서 고정하는 workflow engine이다.

## 기존 문서와의 관계

이 문서는 다음 문서들의 상위 spine 역할을 한다.

- [analysis-run-pipeline.md](analysis-run-pipeline.md): 자동 분석 실행, review queue, applied result, comparison의 실행 단위
- [field-review-architecture.md](field-review-architecture.md): 필드 단위 검토와 governance ID 확정 원칙
- [anomaly-review-workbench.md](anomaly-review-workbench.md): 이상치 후보와 evidence 기반 검토 화면
- [injection-batch-pipeline.md](injection-batch-pipeline.md): 반복 데이터 주입과 분석 결과 비교
- [synthetic-db-seed-contract.md](synthetic-db-seed-contract.md): seed/import 데이터 계약

이 문서는 위 문서들을 대체하지 않는다. 대신 각 문서가 다루는 요소를 multi-tier 공급망 workflow 안에 배치한다.

## 핵심 원칙

### 화면은 코어로 통합한다

Tier별로 별도 앱이나 메뉴를 만들지 않는다. 같은 core navigation을 사용하되, data scope, action scope, state transition guard에 따라 데이터 범위와 버튼을 다르게 보여준다.

```text
나쁜 방향:
Tier 2 앱
Tier 1 앱
Tier 0 앱
Admin 앱

좋은 방향:
공통 core navigation
+ data scope 제한
+ action scope 해금
+ state transition guard 적용
```

### Rollup은 Submission을 직접 믿지 않는다

`SubmissionPackage`는 제출된 주장이다. 아직 raw, draft, 수정 중, 검토 중, 보완 요청 중일 수 있다.

따라서 rollup은 submission이나 calculation result를 직접 합산하지 않는다.

```text
나쁜 구조:
RollupService -> Submission.total_tco2eq 직접 합산

좋은 구조:
RollupService -> AcceptedEmission만 후보로 사용
RollupSnapshotItem -> 특정 snapshot에 실제 포함된 accepted emission 고정
```

### QualitySignal은 판정이 아니다

품질 신호는 이상 징후, 누락, 단위 문제, 급증/급감 같은 관찰이다. 이것만으로 제출을 반려하거나 accepted 처리하지 않는다.

```text
QualitySignal = observation
IssueThread = communication/work queue projection
ReviewDecision = human or policy decision
```

### IssueThread는 source of truth가 아니라 projection이다

Tier 2에게는 여러 문제가 모두 "보완 요청"으로 보일 수 있다. 하지만 내부 원인은 분리되어야 한다.

```text
IssueThread.source_type:
  quality_signal
  x_resolution_task
  evidence_request
  data_request
  policy_exception
```

즉 `IssueThread`는 사람에게 보이는 업무/커뮤니케이션 표면이고, 원인 모델은 `QualitySignal`, `XResolutionTask`, `EvidenceRequest`, `PolicyException` 같은 별도 객체가 갖는다.

### GovernanceEvent는 마지막 단계가 아니라 모든 전이마다 발생한다

원장은 workflow 끝에 한 번 쓰는 결과물이 아니다. 중요한 상태 전이와 판단마다 append-only event로 남는다.

```text
DATA_REQUEST_CREATED
SUBMISSION_CREATED
NORMALIZATION_COMPLETED
QUALITY_SIGNAL_RAISED
X_RESOLUTION_REQUESTED
ISSUE_OPENED
REVIEW_DECISION_CREATED
ACCEPTED_EMISSION_CREATED
ROLLUP_SNAPSHOT_CREATED
ROLLUP_SNAPSHOT_PUBLISHED
```

## 역할 모델

### Tier 2 Supplier

Tier 2는 데이터 제출자이자 보완 응답자다.

할 수 있는 일:

- 자기 조직 데이터 제출
- 제출 수정
- 증빙 업로드
- 품질 신호 확인
- 보완 요청에 답변
- 자기 제출이 어떤 요청과 제품에 연결되는지 확인

할 수 없는 일:

- 자기 제출을 accepted 처리
- 타 공급사 데이터 조회
- governance ID 최종 확정
- rollup snapshot 생성 또는 공표
- registry/policy 변경

### Tier 1 Customer / Intermediate Supplier

Tier 1은 하위 공급사 요청자, 검토자, 자기 제품 rollup 관리자다.

할 수 있는 일:

- 직접 관계 공급사에게 데이터 요청
- 공급사 제출 검토
- 보완 요청 발행
- accept/reject/request correction
- 자기 제품의 accepted emission 기반 rollup 확인

할 수 없는 일:

- 프로그램 전체 공표 snapshot 확정
- 직접 관계 밖 데이터 조회
- global policy override

### Tier 0 / OEM

Tier 0는 최종 rollup 관리자와 snapshot 공표자다.

할 수 있는 일:

- 프로그램/제품군 전체 rollup 검토
- 고위험 이슈 escalation
- snapshot 승인 및 공표
- 공표 가능 여부 판단

할 수 없는 일:

- registry/policy를 임의 변경
- 감사 사유 없는 override

### LCA / System Admin

Admin은 기준정보, 정책, 원장, override 관리자다.

할 수 있는 일:

- unit registry 관리
- emission factor registry 관리
- material alias 관리
- allocation rule 관리
- quality threshold 관리
- override
- audit export

제약:

- override에는 reason과 evidence가 필요하다.
- policy 변경은 versioned registry와 governance event를 남겨야 한다.

## Core Navigation

메뉴는 역할별로 분기하지 않고 공통 core navigation으로 둔다.

```text
1. 데이터
2. 월별 추이 / 품질 신호
3. 정규화 / 변환 결과
4. 이슈 / 보완
5. 롤업 / 스냅샷
6. 이력 / 원장
7. 기준정보 / 정책
```

### 데이터

제출, 수정, 증빙, 제출 상태 확인의 중심 화면이다.

```text
Tier 2:
  내 데이터 제출
  내 제출 수정
  증빙 업로드
  제출 상태 확인

Tier 1:
  하위 공급사 데이터 요청
  수신 제출 확인
  자기 데이터 제출

Tier 0:
  제품군/프로그램 제출 현황 확인

Admin:
  전체 데이터 구조 및 필수 필드 관리
```

### 월별 추이 / 품질 신호

기존 "이상치 검토"를 모든 역할이 이해할 수 있는 코어 화면으로 바꾼다.

```text
Tier 2:
  내 월별 전력/LNG/생산량 추이
  전월 대비 변화율
  생산량 대비 에너지 원단위
  단위 급변
  누락값
  제출 전 경고

Tier 1:
  공급사별 품질 신호
  보완 요청 후보
  직접 공급망 품질 비교

Tier 0:
  프로그램 전체 품질 리스크
  고위험 공급사/부품 식별

Admin:
  quality rule/threshold 관리
```

Tier 2는 신호를 볼 수 있고, 설명하거나 수정할 수 있다. 하지만 판정하거나 rollup 반영 여부를 결정하지 않는다.

### 정규화 / 변환 결과

Raw 입력이 canonical quantity, resolved entity, factor, classification으로 어떻게 바뀌었는지 보여준다.

```text
Tier 2:
  내 raw 입력이 어떻게 변환됐는지 확인
  단위 변환 확인
  자재명 정규화 확인
  변환 실패 항목 수정

Tier 1:
  공급사 제출의 변환 결과 검토
  실패/저신뢰 항목을 보완 요청으로 전환

Tier 0:
  전체 정규화 성공률/실패율 확인
  정책 버전 영향 확인

Admin:
  unit registry
  material alias
  emission factor
  allocation rule 관리
```

### 이슈 / 보완

기존 "검토 큐"를 코어화한 화면이다.

```text
Tier 2에게는:
  보완 요청함

Tier 1/0에게는:
  검토 큐

Admin에게는:
  감사/통제 항목
```

같은 `IssueThread` projection을 역할별 이름과 액션으로 다르게 보여준다.

### 롤업 / 스냅샷

이 시스템의 최종 목적물이다.

```text
Tier 2:
  내 제출의 accepted 여부
  내 제출이 어떤 요청/제품에 연결됐는지
  자기 제출 기준 PCF 요약

Tier 1:
  내 제품의 하위 공급사 rollup
  accepted emission 기반 제품 PCF
  미해결 이슈가 rollup에 미치는 영향

Tier 0:
  최종 제품/제품군 rollup
  bucket breakdown
  공표 가능 여부
  snapshot 생성/공표

Admin:
  snapshot 감사
  version별 재현성 확인
```

### 이력 / 원장

원장은 core로 두되 data scope로 제한한다.

```text
Tier 2:
  내 제출 이력
  내 수정 이력
  내 보완 응답 이력
  내 증빙 변경 이력

Tier 1:
  직접 공급사와의 요청/검토 이력
  자기 제품 rollup 이력

Tier 0:
  프로그램 주요 결정 이력
  최종 snapshot 이력

Admin:
  전체 governance ledger
  override 이력
  정책 변경 이력
  감사 export
```

### 기준정보 / 정책

읽기는 넓게, 관리는 좁게 둔다.

```text
Tier 2:
  적용 단위 기준 보기
  배출계수 버전 보기
  허용 allocation 방식 보기
  제출 요구사항 보기

Tier 1:
  고객 요구사항 보기
  일부 요청 template 관리

Tier 0:
  프로그램 기준 보기/승인

Admin:
  unit registry 관리
  emission factor 관리
  material alias 관리
  allocation rule 관리
  quality threshold 관리
```

## Permission Model

권한은 메뉴 단위가 아니라 세 축으로 판단한다.

```text
Authorization = Data Scope + Action Scope + State Transition Guard
```

### Data Scope

```text
OWN_ORG
  자기 조직 데이터만

DIRECT_RELATION
  직접 거래 관계의 공급사/고객 데이터까지

PROGRAM_SCOPE
  특정 제품군/프로그램 전체

GLOBAL
  전체 시스템
```

### Action Scope

```text
VIEW
SUBMIT
REVISE
UPLOAD_EVIDENCE
RESPOND_TO_ISSUE

REQUEST_DATA
REQUEST_CORRECTION
REVIEW
ACCEPT
REJECT

ROLLUP
PUBLISH_SNAPSHOT
ESCALATE

OVERRIDE
MANAGE_POLICY
AUDIT_EXPORT
```

### State Transition Guard

Action 권한이 있어도 모든 상태에서 실행할 수는 없다. entity가 어떤 상태이고, 어떤 guard condition을 만족하는지까지 검사해야 한다.

예시:

```text
Tier 2 can submit only if:
  data_scope includes submission.submitted_by_org_id
  submission.status in DRAFT or REVISED
  required fields are present

Tier 1 can accept only if:
  submission belongs to direct supplier relationship
  submission.status == PENDING_REVIEW
  no blocking issue remains
  required evidence exists
  normalized quantities are resolved

Tier 0 can publish snapshot only if:
  snapshot.status == APPROVED
  unresolved critical issues == 0
  rollup snapshot items are frozen
  factor/rule versions are pinned

Admin can override only if:
  actor has OVERRIDE
  reason is present
  evidence or policy reference is present
  GovernanceEvent is written
```

역할별 기본 mapping:

| Role | Data Scope | Main Actions |
| --- | --- | --- |
| Tier 2 | `OWN_ORG` | `VIEW`, `SUBMIT`, `REVISE`, `UPLOAD_EVIDENCE`, `RESPOND_TO_ISSUE` |
| Tier 1 | `DIRECT_RELATION` | `VIEW`, `REQUEST_DATA`, `REQUEST_CORRECTION`, `REVIEW`, `ACCEPT`, `REJECT`, `ROLLUP` |
| Tier 0 | `PROGRAM_SCOPE` | `VIEW`, `REVIEW`, `ACCEPT`, `REJECT`, `ROLLUP`, `PUBLISH_SNAPSHOT`, `ESCALATE` |
| Admin | `GLOBAL` | `VIEW`, `OVERRIDE`, `MANAGE_POLICY`, `AUDIT_EXPORT` |

## Core Workflow Spine

상위 spine은 다음과 같다.

```text
DataRequest
-> SubmissionPackage
-> AnalysisRun
    -> NormalizationResult
        -> NormalizedQuantity
        -> XResolutionTask / ResolvedReference
        -> FactorResolution
        -> ClassificationResult
    -> QualitySignal
    -> CalculationResult
-> IssueThread
-> ReviewDecision
-> AcceptedEmission
-> RollupSnapshotItem
-> RollupSnapshot
```

`GovernanceEvent`는 위 spine의 마지막 단계가 아니라, 각 중요한 전이마다 append-only로 발생한다.

## Authority Boundaries

### DataRequest

Tier 간에 무엇을 요청했는지를 나타낸다.

```text
request_id
requester_org_id
supplier_org_id
product_id
component_product_id
reporting_period
required_fields
status
due_date
```

상태:

```text
REQUESTED
IN_PROGRESS
SUBMITTED
NEEDS_CORRECTION
ACCEPTED
REJECTED
CLOSED
```

`DataRequest`가 없으면 Tier 1이 Tier 2에게 무엇을 요구했는지, 어떤 제출이 어떤 요청에 대한 답인지가 사라진다.

### SubmissionPackage

제출된 주장이다. 아직 trusted value가 아니다.

```text
submission_id
request_id
submitted_by_org_id
reporting_period
submission_type
workflow_status
submitted_at
```

`submission_type`:

```text
ACTIVITY
PROXY
EPD
COMPOSITION
MANUAL_OVERRIDE
```

상태:

```text
DRAFT
SUBMITTED
AUTO_CHECKED
PENDING_REVIEW
NEEDS_CORRECTION
REVISED
ACCEPTED
REJECTED
SUPERSEDED
```

### AnalysisRun

시스템이 submission을 읽고 자동 분석을 수행한 실행 단위다.

```text
analysis_run_id
submission_id
input_snapshot_id
normalizer_version
quality_rule_version
factor_rule_version
started_at
finished_at
status
```

`AnalysisRun`은 raw submission을 수정하지 않는다. 자동 관찰 결과를 별도 artifact로 남긴다.

### NormalizationResult

정규화는 단위 변환만이 아니다. Raw 입력을 canonical quantity와 governance graph에 붙이는 과정이다.

구성:

```text
Quantity normalization
  RawQuantity -> NormalizedQuantity

Entity resolution
  RawEntityReference -> XResolutionTask -> ResolvedReference

Policy resolution
  activity/factor/allocation/bucket selection
```

### RawQuantity / NormalizedQuantity

수량과 단위 정규화의 source와 result다.

```text
RawQuantity
  raw_quantity_id
  submission_id
  field_name
  raw_value
  raw_unit
  raw_text
  source_file_id

NormalizedQuantity
  normalized_id
  raw_quantity_id
  canonical_value
  canonical_unit
  dimension
  status
  issue_code
  confidence
  normalizer_version
```

상태:

```text
AUTO_APPLIED
NEEDS_REVIEW
AUTO_REJECTED
OVERRIDDEN
```

예:

```text
0.5 MWh -> 500 kWh
```

### RawEntityReference / XResolutionTask / ResolvedReference

소재, supplier, site, product, activity type, factor 같은 governance id 귀속 문제를 다룬다.

```text
RawEntityReference
  reference_id
  submission_id
  x_type
  raw_value
  source_field
  source_context

XResolutionTask
  task_id
  reference_id
  x_type
  target_governance_id_type
  program_status
  failure_reason
  ai_recommendation
  ai_request_status
  review_status

ResolvedReference
  reference_id
  governance_id
  resolved_by
  resolved_at
  resolution_basis
```

원칙:

```text
Programmatic resolver는 후보와 실패 이유를 만든다.
AI는 사람이 요청한 경우 packet 안에서 보조 설명을 만든다.
최종 governance id 결정은 human governance decision이다.
```

### FactorResolution

배출계수 선택은 단순 lookup이 아니라 policy resolution이다.

```text
factor_resolution_id
submission_id
activity_type_id
region
period
factor_id
factor_version
selection_policy
status
```

상태:

```text
AUTO_SELECTED
NEEDS_REVIEW
POLICY_BLOCKED
OVERRIDDEN
```

### ClassificationResult

계산 결과가 어떤 bucket에 들어가는지 분류한다.

```text
classification_id
submission_id
activity_type_id
bucket
scope_mapping
policy_version
confidence
status
```

초기 bucket:

```text
DIRECT_COMBUSTION
PURCHASED_ENERGY
UPSTREAM_EMBODIED
PROXY_ESTIMATED
```

Scope 1/2/3 표시는 나중에 별도 mapping으로 처리한다.

### QualitySignal

신호이며 판정이 아니다.

```text
signal_id
submission_id
field_name
signal_type
severity
message
metric_value
baseline_value
status
```

대표 signal type:

```text
MONTHLY_DROP
MONTHLY_SPIKE
UNIT_CHANGED
MISSING_VALUE
DIMENSION_MISMATCH
OUTLIER_HIGH
OUTLIER_LOW
PROXY_RATIO_HIGH
FACTOR_VERSION_MISMATCH
```

상태:

```text
OPEN
EXPLAINED
LINKED_TO_ISSUE
DISMISSED_BY_REVIEW
RESOLVED
```

### CalculationResult

계산 결과는 자동 산출물이다. 이 자체가 rollup input은 아니다.

```text
calc_id
submission_id
analysis_run_id
calculation_version
total_tco2eq
bucket
factor_version
allocation_method
status
```

상태:

```text
CALCULATED
BLOCKED
NEEDS_REVIEW
SUPERSEDED
```

`CalculationResult`가 accepted 되려면 review 또는 auto-acceptable policy를 통과해야 한다.

### IssueThread

업무/커뮤니케이션 projection이다.

```text
issue_id
source_type
source_id
submission_id
raised_by_org_id
assigned_to_org_id
issue_type
display_category
status
severity
```

`source_type`:

```text
quality_signal
x_resolution_task
evidence_request
data_request
policy_exception
```

상태:

```text
OPEN
SUPPLIER_RESPONDED
CORRECTION_SUBMITTED
UNDER_REVIEW
NEEDS_MORE_INFO
RESOLVED
REJECTED
```

Tier별 display:

```text
Tier 2:
  보완 요청

Tier 1:
  검토 큐

Tier 0:
  고위험 검토

Admin:
  이슈 감사
```

### ReviewDecision

사람 또는 정책이 내린 판정이다.

```text
decision_id
issue_id
submission_id
decided_by_user_id
decision
reason
decided_at
```

결정:

```text
ACCEPT
REJECT
REQUEST_CORRECTION
OVERRIDE
EXCLUDE_FROM_ROLLUP
```

`ReviewDecision`은 `QualitySignal`과 다르다. Signal은 관찰이고 decision은 권한 있는 판단이다.

### AcceptedEmission

Rollup 후보 자격을 얻은 배출량이다.

```text
accepted_id
submission_id
product_id
org_id
reporting_period
value_tco2eq
bucket
accepted_by_user_id
accepted_at
acceptance_basis
version
```

생성 조건:

```text
필수 정규화 완료
계산 가능
blocking issue 없음
필수 증빙 있음
review decision = ACCEPT 또는 auto-acceptable policy 충족
```

`AcceptedEmission`은 "롤업에 들어갈 수 있는 후보"이지, 모든 snapshot에 자동 포함된다는 뜻은 아니다.

### RollupSnapshotItem

특정 snapshot에 실제 포함된 accepted emission line item이다. `RollupInput`은 개념명이고, 초기 구현 모델명은 `RollupSnapshotItem`이 더 명확하다.

```text
snapshot_item_id
snapshot_id
accepted_emission_id
product_id
source_org_id
bom_edge_id
bom_quantity
bom_unit
scaled_value_tco2eq
bucket
included_by
included_at
```

이 객체가 있어야 snapshot 재현성이 생긴다.

```text
이 snapshot은 어떤 accepted emission들을 어떤 BOM quantity로 반영했는가?
```

### RollupSnapshot

특정 시점, 특정 product/program, 특정 policy version에서 고정된 rollup 결과다.

```text
snapshot_id
product_id
owner_org_id
reporting_period
total_tco2eq
direct_combustion_tco2eq
purchased_energy_tco2eq
upstream_embodied_tco2eq
proxy_estimated_tco2eq
status
created_by
created_at
```

상태:

```text
DRAFT
BLOCKED
READY_FOR_REVIEW
APPROVED
PUBLISHED
SUPERSEDED
```

초기에는 `PublishedSnapshot`을 별도 엔티티로 만들지 않고 `RollupSnapshot.status = PUBLISHED`로 시작한다. 외부 제출 패키지, 서명, 기관 제출번호, 파일 export 이력이 붙으면 별도 `PublishedSnapshot` 엔티티로 승격한다.

### GovernanceEvent

모든 중요한 상태 전이, 판단, 반영을 기록하는 append-only ledger다.

```text
event_id
actor_user_id
actor_org_id
entity_type
entity_id
event_type
before_value
after_value
reason
created_at
```

대표 event type:

```text
DATA_REQUEST_CREATED
DATA_REQUEST_STATUS_CHANGED
SUBMISSION_CREATED
SUBMISSION_REVISED
NORMALIZATION_COMPLETED
QUALITY_SIGNAL_RAISED
X_RESOLUTION_TASK_CREATED
AI_ASSIST_REQUESTED
ISSUE_OPENED
SUPPLIER_RESPONDED
REVIEW_DECISION_CREATED
ACCEPTED_EMISSION_CREATED
ROLLUP_SNAPSHOT_ITEM_INCLUDED
ROLLUP_SNAPSHOT_CREATED
ROLLUP_SNAPSHOT_PUBLISHED
POLICY_CHANGED
OVERRIDE_APPLIED
```

## 주요 워크플로우

### 기본 공급사 제출

```text
Tier 1 creates DataRequest
  -> Tier 2 receives request
  -> Tier 2 creates SubmissionPackage
  -> System creates AnalysisRun
  -> System creates NormalizationResult
  -> System creates QualitySignal if needed
  -> System creates IssueThread if blocking or clarification is needed
  -> Tier 1 reviews
  -> ReviewDecision
  -> AcceptedEmission if accepted
  -> RollupSnapshotItem if included in snapshot
```

### Tier 2 제출 전 자기 점검

```text
Tier 2 enters draft data
  -> System shows monthly trend
  -> System shows quality signals
  -> Tier 2 revises value/unit/evidence
  -> Tier 2 submits
```

여기서는 아직 검토가 아니다.

```text
Tier 2 = 자기 점검
Tier 1 = 검토/판정
```

### 단위 정규화

```text
RawQuantity
  -> UnitRegistry lookup
  -> parse/convert
  -> dimension check
  -> NormalizedQuantity
```

결과:

```text
AUTO_APPLIED
  안전한 변환

NEEDS_REVIEW
  애매한 단위 또는 field dimension mismatch 가능성

AUTO_REJECTED
  변환 불가 또는 차원 불일치
```

`NEEDS_REVIEW`와 `AUTO_REJECTED`는 `QualitySignal` 또는 `IssueThread`로 이어진다.

### X Resolution

```text
RawEntityReference
  -> Programmatic Resolver
  -> ResolvedReference if authoritative
  or
  -> XResolutionTask
  -> XResolutionPacket
  -> optional user-requested AI Assist
  -> Human Governance Decision
  -> ResolvedReference
```

AI는 자동 처리 단계가 아니다. 사람이 명시적으로 요청하는 비동기 assist event다.

원칙:

```text
AI 권장됨 != AI 요청됨
AI 요청됨 != AI 사용됨
AI 사용됨 != 최종 결정됨
```

### 품질 신호와 이슈 연결

```text
NormalizedQuantity / CalculationResult
  -> historical baseline comparison
  -> QualitySignal
  -> Tier 2 sees warning
  -> Tier 2 explains or revises
  -> Tier 1 sees unresolved signal during review
  -> IssueThread if action is required
```

신호와 이슈와 판정을 분리한다.

```text
QualitySignal = 이상 징후
IssueThread = 보완/검토 작업
ReviewDecision = 판정
```

### 보완 요청

```text
Tier 1 opens IssueThread
  -> Tier 2 receives correction request
  -> Tier 2 uploads evidence or revised submission
  -> System reruns normalization/checks
  -> Tier 1 reviews again
  -> accept or reject
```

### AcceptedEmission 생성

```text
SubmissionPackage
+ NormalizationResult
+ CalculationResult
+ QualitySignal status
+ Evidence
+ ReviewDecision
  -> EmissionAcceptanceService
  -> AcceptedEmission
```

`AcceptedEmission` 생성은 명시적인 권위 전이다.

```text
submitted value
-> calculated value
-> reviewed/accepted emission
```

### Rollup Snapshot 생성

```text
Product
  -> BOM traversal
  -> read latest eligible AcceptedEmission
  -> create RollupSnapshotItem for each included line
  -> sum by bucket
  -> create RollupSnapshot draft
```

검사 조건:

```text
미해결 critical issue가 있는가?
필수 supplier accepted emission이 없는가?
proxy 비율이 너무 높은가?
factor version이 섞였는가?
rule/factor versions are pinned?
snapshot 생성 기준을 만족하는가?
```

결과:

```text
조건 미충족:
  RollupSnapshot.status = BLOCKED

조건 충족:
  RollupSnapshot.status = READY_FOR_REVIEW

승인:
  RollupSnapshot.status = APPROVED

공표:
  RollupSnapshot.status = PUBLISHED
```

## State Machines

### DataRequest

```text
REQUESTED
-> IN_PROGRESS
-> SUBMITTED
-> ACCEPTED
-> CLOSED
```

보완 요청 경로:

```text
SUBMITTED
-> NEEDS_CORRECTION
-> IN_PROGRESS
-> SUBMITTED
```

### SubmissionPackage

```text
DRAFT
-> SUBMITTED
-> AUTO_CHECKED
-> PENDING_REVIEW
-> ACCEPTED
-> SUPERSEDED
```

보완 경로:

```text
AUTO_CHECKED
-> NEEDS_CORRECTION
-> REVISED
-> AUTO_CHECKED
```

반려 경로:

```text
PENDING_REVIEW
-> REJECTED
```

### IssueThread

```text
OPEN
-> SUPPLIER_RESPONDED
-> UNDER_REVIEW
-> RESOLVED
```

추가 보완 경로:

```text
UNDER_REVIEW
-> NEEDS_MORE_INFO
-> SUPPLIER_RESPONDED
```

### XResolutionTask

```text
PENDING
-> PROGRAM_RESOLVED
-> REVIEW_NOT_REQUIRED
```

검토 경로:

```text
PENDING
-> NEEDS_REVIEW
-> AI_ASSIST_REQUESTED
-> AI_ASSIST_COMPLETED
-> DECIDED
```

stale 경로:

```text
AI_ASSIST_REQUESTED
-> AI_ASSIST_COMPLETED_STALE
-> NEEDS_REVIEW
```

### AcceptedEmission

```text
CREATED
-> ELIGIBLE_FOR_ROLLUP
-> INCLUDED_IN_SNAPSHOT
```

버전 교체 경로:

```text
CREATED
-> SUPERSEDED
```

### RollupSnapshot

```text
DRAFT
-> BLOCKED
```

또는:

```text
DRAFT
-> READY_FOR_REVIEW
-> APPROVED
-> PUBLISHED
-> SUPERSEDED
```

## Service Boundaries

처음부터 서비스를 너무 잘게 쪼개지 않는다. 초기 구현은 네 개의 큰 bounded context로 시작하고, 복잡해지는 축만 나중에 분리한다.

```text
submission_workflow_service
  DataRequest
  SubmissionPackage
  IssueThread
  supplier response

analysis_service
  AnalysisRun
  NormalizationResult
  QualitySignal
  CalculationResult
  XResolutionTask

governance_service
  ReviewDecision
  AcceptedEmission
  GovernanceEvent

rollup_service
  RollupSnapshotItem
  RollupSnapshot
```

나중에 분리할 수 있는 하위 서비스:

```text
unit_normalization_service
material_resolution_service
factor_resolution_service
quality_signal_service
ledger_service
policy_registry_service
authorization_service
```

## API Direction

`/api/pcf/calculate`는 외부 중심 API가 아니라 내부 도메인 기능이 된다.

외부 API는 workflow resource 중심으로 재편한다.

```text
/api/orgs
/api/products
/api/bom

/api/data-requests
POST   /api/data-requests
GET    /api/data-requests
PATCH  /api/data-requests/{id}/status

/api/submissions
POST   /api/submissions
GET    /api/submissions
GET    /api/submissions/{id}
POST   /api/submissions/{id}/revise
POST   /api/submissions/{id}/evidence

/api/submissions/{id}/analysis-runs
POST   /api/submissions/{id}/analysis-runs
GET    /api/submissions/{id}/analysis-runs

/api/submissions/{id}/quality-signals
GET    /api/submissions/{id}/quality-signals

/api/x-resolution-tasks
GET    /api/x-resolution-tasks
POST   /api/x-resolution-tasks/{id}/ai-assist-requests
POST   /api/x-resolution-tasks/{id}/decisions

/api/issues
GET
POST   /api/issues
POST   /api/issues/{id}/respond
POST   /api/issues/{id}/request-correction
POST   /api/issues/{id}/resolve

/api/reviews
POST   /api/reviews/{submission_id}/accept
POST   /api/reviews/{submission_id}/reject
POST   /api/reviews/{submission_id}/request-correction

/api/accepted-emissions
GET

/api/rollups/{product_id}
GET

/api/rollup-snapshots
POST
GET
POST   /api/rollup-snapshots/{id}/publish

/api/ledger
GET

/api/registries/units
/api/registries/factors
/api/registries/material-aliases
/api/registries/rules
```

## Frontend Direction

프론트도 역할별 앱을 만들지 않는다.

```text
pages/
  data/
  trends/
  normalization/
  issues/
  rollups/
  ledger/
  registry/
```

각 페이지는 다음 hooks 또는 equivalent boundary를 사용한다.

```text
useCurrentUser()
usePermissions()
useDataScope()
useAllowedTransitions(entity)
```

예를 들어 `issues` 페이지:

```text
Tier 2:
  title = 보완 요청
  actions = 답변, 수정 제출, 증빙 첨부

Tier 1:
  title = 검토 큐
  actions = 수용, 반려, 보완 요청

Tier 0:
  title = 고위험 검토
  actions = 최종 반영, 제외, escalation

Admin:
  title = 이슈 감사
  actions = override, export
```

같은 page, 다른 data scope, 다른 action, 다른 allowed transition이다.

## Generator / Scenario Connection

Synthetic generator는 단순 row generator가 아니라 workflow scenario generator가 되어야 한다.

생성해야 하는 기대값:

```text
raw data
truth canonical values
expected normalization results
expected quality signals
expected X resolution tasks
expected issue workflow
expected review decisions
expected accepted emissions
expected rollup snapshot
```

대표 scenario:

```text
Scenario A:
  정상 Tier 2 제출
  -> 자동 정규화
  -> accept
  -> rollup

Scenario B:
  단위 오류 제출
  -> quality signal
  -> 보완 요청
  -> 수정 제출
  -> accept

Scenario C:
  월별 추이 급변
  -> 공급사 설명
  -> Tier 1 승인
  -> rollup

Scenario D:
  증빙 부족
  -> 보완 요청
  -> 미응답
  -> snapshot blocked

Scenario E:
  proxy 사용
  -> accepted
  -> proxy 비율 warning
  -> Tier 0 검토
```

## Implementation Phases

### Phase 1 - Workflow Identity Seed

목표:

```text
누가 어떤 제품에 대해 어떤 기간의 데이터를 제출했는지 알 수 있게 만든다.
```

범위:

```text
Organization
OrganizationRelationship
Product
SubmissionPackage에 org_id/product_id/reporting_period 추가
GovernanceEvent 최소 모델
```

### Phase 2 - Analysis Result Separation

목표:

```text
제출값과 자동 분석 결과를 분리한다.
```

범위:

```text
AnalysisRun
RawQuantity
NormalizedQuantity
QualitySignal
CalculationResult
```

### Phase 3 - X Resolution and Issue Projection

목표:

```text
raw entity reference를 governance id로 귀속시키고, 필요한 작업을 IssueThread로 투영한다.
```

범위:

```text
RawEntityReference
XResolutionTask
ResolvedReference
IssueThread.source_type/source_id
```

### Phase 4 - Review Decision and AcceptedEmission

목표:

```text
rollup에 들어갈 자격을 명확히 만든다.
```

범위:

```text
ReviewDecision
AcceptedEmission
AcceptedEmission 생성 guard
```

### Phase 5 - RollupSnapshotItem and RollupSnapshot

목표:

```text
어떤 accepted emission set이 어떤 snapshot 결과를 만들었는지 재현 가능하게 만든다.
```

범위:

```text
RollupSnapshotItem
RollupSnapshot
bucket별 합산
blocked/ready/approved/published 상태
```

### Phase 6 - Policy Registry

목표:

```text
정규화와 검토 기준을 코드 밖의 versioned registry로 승격한다.
```

범위:

```text
UnitRegistry
EmissionFactorRegistry
MaterialAliasRegistry
AllocationRuleRegistry
QualityThresholdRegistry
```

## Open Decisions

1. `AcceptedEmission` 생성 조건 중 auto-acceptable policy를 어디까지 허용할지 결정해야 한다.
2. `RollupSnapshotItem`을 처음부터 DB table로 둘지, 초기에는 snapshot JSON line item으로 둘지 결정해야 한다.
3. `XResolutionTask`와 `IssueThread`를 같은 PR에서 도입할지, task 먼저 만들고 projection을 뒤에 붙일지 결정해야 한다.
4. `GovernanceEvent.before_value/after_value`를 JSON snapshot으로 저장할지, typed event payload로 분리할지 결정해야 한다.
5. `QualitySignal`이 자동으로 `IssueThread`를 만들 조건과, Tier 2에게 warning만 보여줄 조건을 나눠야 한다.
6. `PublishedSnapshot`을 별도 엔티티로 승격하는 기준을 정해야 한다.

## 한 문장 원칙

```text
이 시스템은 PCF를 즉시 계산하는 계산기가 아니라, multi-tier 제출 데이터를 정규화/검토/수용해서 AcceptedEmission으로 승격시키고, 그 accepted emission set을 재현 가능한 RollupSnapshot으로 고정하는 governance workflow engine이다.
```
