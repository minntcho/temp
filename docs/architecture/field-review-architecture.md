# Field Review Architecture

Status note (2026-06-04): This is historical field-review context. Current runtime review context prefers `SubmissionAnalysisQueueLink`, keeps `ValidationLog` only as a legacy bridge/fallback, and uses `review-queue-projection-contract.md` plus `validation-log-bridge-retirement.md` for the active retirement boundary.

## 목적

이 문서는 데이터 제출 이후 시스템이 입력값을 어떻게 검토 상태로 분류하고, 관리자가 어떤 기준으로 확정해야 하는지 정리한다.

핵심 원칙은 단순하다.

> 제출자는 데이터를 낸다. scikit-learn은 후보와 이상 상태를 만든다. AI agent는 애매한 부분을 설명하고 증빙을 요약한다. 최종 권한은 governance DB와 관리자에게 있다.

이 구조에서 scikit-learn 또는 AI agent는 원본 입력값을 직접 수정하지 않는다. 원본은 보존하고, 검토 결과를 별도 review item 또는 validation log로 남긴다.

## 현재 코드 기준

현재 백엔드에는 다음 기본 모델이 있다.

- `Submission`: 월별 제출 단위
- `ActivityData`: 활동 데이터, 소재 입력값, 전력량
- `ValidationLog`: AI 검증 및 Rule-DB 로그로 확장 가능한 위치
- `EmissionFactor`: 배출계수 마스터
- `Site`: 사업장 마스터

현재 제출 흐름은 `/api/pcf/calculate`에서 입력을 받고, `AIService.normalize_material()`가 소재명을 문자열로 바로 정규화한다. 앞으로는 이 즉시 정규화를 줄이고, 검토 결과를 관리자 작업 큐로 보내는 방향으로 바꾼다.

`Submission.rfi_reason`은 현재 라우트와 스키마에서 사용되지만 SQLAlchemy 모델에는 정식 컬럼으로 선언되어 있지 않다. 정식 컬럼 정리는 후속 DB 정리 작업으로 둔다.

## 전체 흐름

```mermaid
flowchart TD
    A["사용자 데이터 제출"] --> B["원본 payload 저장"]
    B --> C["코드 검증 및 단위 정규화"]
    C --> D["Governance DB scope 제한"]
    D --> E["scikit-learn review pipeline"]
    E --> F{"검토 결과"}
    F -->|강한 후보| G["mapped_candidate"]
    F -->|복수 후보| H["ambiguous_candidates"]
    F -->|수치 이상| I["numeric_outlier"]
    F -->|후보 없음 + 증빙 있음| J["new_catalog_candidate"]
    F -->|후보 없음 + 증빙 없음| K["evidence_required"]
    H --> L["AI agent 설명/RFI 초안"]
    I --> L
    J --> L
    K --> L
    G --> M["관리자 작업 큐"]
    L --> M
    M --> N["관리자 승인/반려/등록/증빙 요청"]
    N --> O["Governance ID 확정"]
    O --> P["변환 대시보드"]
```

사용자는 이 내부 과정을 알 필요가 없다. 사용자 인터페이스는 `입력 -> 제출`로 끝난다. 검토 pipeline은 제출 이후 서버 내부에서 실행되고, 결과는 관리자 화면에 작업 큐 형태로 나타난다.

제출 이후 실행 단위, 최초 자동 분석 스냅샷, proxy 예외 처리, review event, applied result, comparison view는 `docs/architecture/analysis-run-pipeline.md`의 계약을 따른다. 이 문서는 필드별 판단 기준과 권한 경계를 설명하고, 실행 artifact 구조는 Analysis Run Pipeline 문서가 책임진다.

## 권한 경계

### Governance DB

권위 있는 기준이다.

- `MaterialCatalog`: 등록된 소재
- `MaterialAlias`: 소재의 다국어 명칭, 오타, 약어, 공급사 표현
- `Site`: 등록된 사업장
- 후속 후보: `FacilityCatalog`, `FacilityAlias`, `EnergyCatalog`

소재, 공장, 시설, 에너지 종류의 최종 정답은 일반 언어 지식이 아니라 governance DB 안의 ID다.

### scikit-learn

정답 생성기가 아니라 후보 검색 및 이상치 탐지 레이어다.

역할:

- 이름 계열 필드의 catalog 후보 검색
- alias, 오타, 약어, 다국어 표현 매칭
- 수치 계열 필드의 이상치 탐지
- 후보 점수, margin, review status 생성

제한:

- catalog 밖의 값을 정답으로 만들 수 없다.
- 다른 회사의 site/facility 후보를 보여주면 안 된다.
- 승인, 반려, 신규 등록을 확정하지 않는다.

### AI agent

해석과 설명 보조 레이어다.

역할:

- scikit-learn 결과가 애매한 이유 설명
- 증빙 파일에서 소재명, 성분, 공급사, 규격, 단위 추출
- 신규 소재 후보 패킷 생성
- 관리자 또는 제출자에게 물어볼 RFI 초안 작성

제한:

- 원본 제출값을 덮어쓰지 않는다.
- 신규 소재를 자동 등록하지 않는다.
- governance ID를 최종 확정하지 않는다.

### 관리자

최종 귀속 주체다.

관리자의 산출물은 번역문이나 설명문이 아니라 governance ID 결정이다.

- 기존 ID에 매칭
- alias 등록
- 신규 catalog 후보 승인
- 증빙 요청
- 반려

## Field Review Router

제출 payload의 각 필드는 동일한 interface로 검토한다.

```json
{
  "sub_id": 123,
  "act_id": 456,
  "field_path": "activity_data.raw_input",
  "raw_value": "铝板",
  "normalized_value": "铝板",
  "engine": "sklearn",
  "decision": "mapped_candidate",
  "candidate_json": [
    {
      "entity_type": "material",
      "entity_id": 12,
      "canonical_name": "Aluminum Sheet",
      "matched_alias": "铝板",
      "language_code": "zh",
      "similarity_score": 1.0,
      "exact_match": true
    }
  ],
  "confidence": 1.0,
  "rfi_template_draft": null,
  "status": "open"
}
```

초기 구현은 기존 `ValidationLog`를 확장해서 이 형태를 담는 것이 가장 작다. 별도 `ReviewItem` 테이블은 검토 항목이 많아지고 관리 화면이 커질 때 분리한다.

Analysis Run Pipeline이 도입되면 field review 결과는 `initial_analysis_result`로 스냅샷을 남기고, 사람이 처리해야 하는 항목만 `review_queue_item`으로 투영한다. 즉 field review 결과와 review queue item은 같은 것이 아니다.

## 관리자 Review Queue

관리자 화면의 1차 형태는 엑셀 같은 표 기반 작업 큐다. 각 행은 제출 전체가 아니라 검토가 필요한 필드 또는 검토 항목을 나타낸다.

이 문서의 Review Queue는 필드 단위 검토를 다룬다. 장기 시계열 baseline, 이상 후보, Plotly evidence panel, 인간 review event를 포함하는 이상치 검토 흐름은 `docs/architecture/anomaly-review-workbench.md`에서 별도 축으로 다룬다.

proxy 값이 필요한 필드 검토는 자동 분석 단계에서 `proxy_used=true`로 기록하고, 별도 `PROXY_REVIEW` queue item으로 올린다. proxy 값은 관리자 승인 전까지 최종 반영값이 아니다.

예시:

| 제출ID | 회사 | 월 | 필드 | 원본값 | SL 상태 | 후보 | 점수 | AI 상태 | 관리자 액션 |
|---|---|---|---|---|---|---|---:|---|---|
| `123` | Alpha Metal | 2026-05 | 소재명 | `铝板` | `mapped_candidate` | `MAT_ALUMINUM_SHEET` | 1.00 | `not_run` | 매칭 승인 |
| `123` | Alpha Metal | 2026-05 | 전력량 | `12000 kWh` | `numeric_outlier` | 최근 평균 대비 4.2배 | 0.87 | `not_run` | 확인 필요 |
| `124` | C-Pack | 2026-05 | 소재명 | `高导热复合片` | `evidence_required` | 없음 | 0.12 | `not_run` | 증빙 요청 |

이 화면의 목적은 자동 수정을 수행하는 것이 아니다. 관리자가 어떤 항목을 직접 볼지, 어떤 항목에 AI 설명을 붙일지, 어떤 항목을 바로 승인/반려/RFI 처리할지 선택하게 하는 것이다.

## 관리자용 AI Agent 버튼

AI 실행 버튼은 제출자 화면에 두지 않는다. Review Queue 안에서 관리자 보조 도구로만 제공한다.

권장 버튼 이름:

- `AI 검토 초안 생성`
- `AI 설명 생성`
- `증빙 요약 요청`
- `RFI 초안 생성`

버튼을 누르면 선택한 review item에 대해서만 AI agent가 실행된다.

```text
선택한 review item
-> raw value, SL 후보, 증빙 파일, 과거 이력 전달
-> AI agent report 생성
-> ValidationLog 또는 AgentReviewResult에 저장
```

AI agent 버튼은 데이터 적용 버튼이 아니다. AI report는 관리자에게 보여줄 초안이며, 최종 반영은 별도의 관리자 액션으로만 일어난다.

예시 결과:

```json
{
  "review_item_id": 987,
  "raw_value": "铝板",
  "sl_candidate": "MAT_ALUMINUM_SHEET",
  "ai_explanation": "중국어 '铝板'은 알루미늄 판재 의미이며 등록 alias 후보와 일치합니다.",
  "suggested_action": "match_existing_material",
  "target_material_id": "MAT_ALUMINUM_SHEET",
  "status": "draft"
}
```

관리자는 이 초안을 보고 다음 중 하나를 선택한다.

- AI 제안을 채택하고 기존 ID에 매칭
- 다른 후보를 선택
- alias만 등록
- 신규 소재 후보로 전환
- 증빙 요청
- 반려

## 필드별 라우팅

| 필드 | 1차 처리 | scikit-learn 역할 | AI agent 역할 | 최종 권한 |
|---|---|---|---|---|
| 보고월 | 코드 검증 | 없음 | 없음 | 시스템 |
| 회사/제품 ID | 코드 및 권한 검증 | 없음 | 없음 | 시스템 |
| 공장명 | scope 제한 | `Site` 후보 검색 | 애매한 경우 설명 | 관리자 |
| 시설명/라인명 | scope 제한 | `Facility` 후보 검색 | 애매한 경우 설명 | 관리자 |
| 에너지 종류 | catalog 검증 | 후보 검색 | 낮음 | 관리자 또는 시스템 |
| 사용량 | 단위 정규화 | 이상치 탐지 | 이상 사유/RFI | 관리자 |
| 생산량 | 단위 정규화 | 이상치 탐지 | 이상 사유/RFI | 관리자 |
| 체류시간 | 코드 검증 | 이상치 탐지 | 이상 사유/RFI | 관리자 |
| 할당 방식 | Rule DB | 없음 | 없음 | 시스템 정책 |
| 소재명 | scope 제한 | 소재 후보 검색 | 후보 설명/증빙 요약 | 관리자 |
| 증빙 파일 | 저장 | 없음 | 내용 추출/요약 | 관리자 |
| 비고/자유 서술 | 저장 | 낮음 | 의미 요약/RFI | 관리자 |

## scikit-learn의 두 역할

### Candidate Resolver

이름 계열 필드를 governance DB의 후보 ID로 좁힌다.

대상:

- 소재명
- 공장명
- 시설명
- 라인명
- 에너지 종류

권장 초기 방식:

- `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5))`
- cosine similarity
- top-k 후보
- exact match 여부 별도 기록
- 동일 점수 후보가 여러 개면 ambiguous 처리

### Anomaly Detector

수치 계열 필드가 정상 범위에서 벗어났는지 판단한다.

초기 `ReviewQueueService`의 numeric outlier는 mock threshold에 가까운 단일 후보 생성이다. 실제 이상치 탐지는 회사별 baseline, production intensity, peer comparison, baseline confidence가 있어야 하므로 `docs/architecture/anomaly-dataset-contract.md`의 `evaluation/` 산출물을 기준으로 확장한다.

대상:

- 전력 사용량
- LNG 사용량
- 생산량
- 체류시간
- 할당률
- 배출량 intensity

권장 초기 방식:

- 회사별 과거값 대비 z-score 또는 robust z-score
- 같은 소재/제품/시설 그룹 대비 percentile
- 충분한 데이터가 쌓이면 `IsolationForest` 또는 `LocalOutlierFactor`

초기에는 모델 학습보다 규칙형 통계 기준으로 시작해도 된다. 중요한 것은 수치 이상 상태가 관리자 작업 큐에 남는 것이다.

## 다국어 alias 처리

scikit-learn은 번역기가 아니라 다국어 alias 검색기다.

예시:

```text
MAT_ALUMINUM_SHEET
- 알루미늄 판재
- Aluminum Sheet
- aluminium sheet
- 铝板
- لوح ألمنيوم
```

`MaterialAlias`에는 다음 정보가 필요하다.

- `material_id`
- `alias_text`
- `normalized_text`
- `language_code`: `ko`, `en`, `zh`, `ar`
- `script`: `hangul`, `latin`, `han`, `arabic`
- `alias_type`: `official`, `supplier_term`, `typo`, `abbreviation`, `translated`
- `is_active`

외국어 입력이 언어적으로 맞아도, 그것만으로 승인할 수 없다. 최종적으로 기존 `material_id`에 붙거나, 증빙을 거쳐 신규 `material_id`가 만들어져야 한다.

## Review Decision

검토 상태는 다음 값을 기본으로 둔다.

| decision | 의미 |
|---|---|
| `valid_by_rule` | 코드/Rule DB만으로 유효 |
| `mapped_candidate` | 후보 하나가 강하게 매칭됨 |
| `ambiguous_candidates` | 후보가 여러 개라 관리자 선택 필요 |
| `numeric_outlier` | 수치가 과거/동종 그룹 대비 이상 |
| `inconsistent_combination` | 소재, 단위, 수량, 공정 조합이 이상 |
| `new_catalog_candidate` | catalog에는 없지만 증빙이 있어 신규 등록 검토 가능 |
| `evidence_required` | 후보도 증빙도 부족 |
| `agent_review_required` | AI agent 설명 또는 증빙 요약 필요 |
| `governance_approved` | 관리자가 확정 |
| `governance_rejected` | 관리자가 반려 |

## 관리자 액션

관리자 화면은 review item 단위로 다음 액션을 제공한다.

- 기존 governance ID에 매칭
- 다른 후보 선택
- alias 등록
- 신규 catalog 후보로 전환
- 증빙 요청
- 반려
- 수치 이상 승인
- 제출 전체 승인

중국어 소재 입력 예시:

```text
입력값: 铝板
SL 후보: MAT_ALUMINUM_SHEET, score 1.0
상태: mapped_candidate
관리자 액션: MAT_ALUMINUM_SHEET로 매칭 승인, alias 등록
```

후보가 없고 증빙이 있는 경우:

```text
입력값: 高导热复合片
SL 후보: 없음
증빙: spec_sheet.pdf, msds.pdf
상태: new_catalog_candidate
관리자 액션: 증빙 검토 후 신규 MaterialCatalog 등록
```

후보가 없고 증빙도 없는 경우:

```text
입력값: 高导热复合片
SL 후보: 없음
증빙: 없음
상태: evidence_required
관리자 액션: MSDS 또는 사양서 요청
```

## 변환 대시보드

Review Queue가 "해야 할 일"을 보여주는 화면이라면, 변환 대시보드는 "무엇이 어떻게 바뀌었는지"를 보여주는 감사 화면이다.

표시 항목:

- 원본값
- 코드 정규화 결과
- scikit-learn 후보와 점수
- AI agent report
- 관리자 최종 결정
- 최종 governance ID
- 결정자와 결정 시각

예시:

| 원본값 | 코드 정규화 | SL 후보 | AI 설명 | 최종 확정값 | 결정 |
|---|---|---|---|---|---|
| `铝板` | `铝板` | `MAT_ALUMINUM_SHEET` | 중국어 alias 일치 | `MAT_ALUMINUM_SHEET` | 승인 |
| `12000 kWh` | `12 MWh` | 평균 대비 4.2배 | 사용량 급증 가능성 설명 | `12 MWh` | 관리자 승인 |
| `高导热复合片` | `高导热复合片` | 없음 | 증빙 필요 | 없음 | RFI 요청 |

이 화면은 원본과 변환 결과를 동시에 보여줘야 한다. 변환된 값만 보여주면 나중에 왜 그렇게 결정됐는지 추적할 수 없다.

## 저장 원칙

- 원본 입력값은 `ActivityData.raw_input` 또는 raw payload에 보존한다.
- 자동 정규화 문자열은 표시용으로만 사용한다.
- 최종 권위 값은 governance ID다.
- scikit-learn 점수는 확률이 아니라 유사도/이상치 점수다.
- exact match가 있어도 후보가 여러 개면 ambiguous다.
- AI agent 출력은 설명/제안이지 승인 기록이 아니다.
- Review Queue는 관리자 작업 화면이고, Transformation Dashboard는 감사/추적 화면이다.
- AI agent 버튼을 눌러도 원본 또는 최종값은 직접 바뀌지 않는다.

## 1차 구현 범위 제안

처음부터 모든 필드를 처리하지 않는다. 다음 순서가 작고 검증하기 쉽다.

1. `MaterialCatalog`, `MaterialAlias` 논리 스키마 정의
2. 기존 `ValidationLog`를 field review queue로 확장
3. `rawInputMaterial` 하나에 대해 candidate resolver 추가
4. numeric field 중 `totalFactoryPower` 하나에 대해 이상치 status 추가
5. 관리자 Review Queue에 review status와 후보 표시
6. Review Queue 행 단위로 AI agent 초안 생성 버튼 추가
7. 변환 대시보드에서 raw, SL 결과, AI report, 관리자 결정을 나란히 표시
8. AI agent는 mock 또는 stub으로 RFI 초안만 생성

이 범위까지 만들면 architecture가 실제 화면과 DB에 걸리기 시작한다. 그 다음 공장명, 시설명, 다국어 alias, 증빙 파일로 확장한다.

## 열어둘 결정

- `ValidationLog`를 계속 확장할지, 별도 `FieldReviewItem` 테이블로 분리할지
- `MaterialCatalog`를 `Product`와 분리할지, 초기에는 `Product` 일부를 재사용할지
- 공장/시설을 `Site` 하나로 유지할지, `Facility`를 분리할지
- scikit-learn pipeline을 backend process 안에서 실행할지, agent service로 분리할지
- 수치 이상치 모델을 규칙형 통계로 시작할지, 바로 `IsolationForest`를 붙일지
- AI agent 결과를 `ValidationLog` JSON에 같이 저장할지, 별도 `AgentReviewResult` 논리 스키마로 분리할지
