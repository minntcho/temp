export interface ReviewCandidate {
  entity_type?: string;
  entity_id?: string;
  canonical_name?: string;
  matched_alias?: string;
  language_code?: string;
  exact_match?: boolean;
  similarity_score?: number;
  message?: string;
  metric?: string;
  observed?: number;
  baseline?: number;
  normalized?: number;
}

export interface LegacyReviewQueueItem {
  review_item_id?: number;
  source_queue_item_id?: string;
  source_analysis_run_id?: string;
  source_batch_id?: string;
  source_item_type?: string;
  synthetic_bundle_id?: string;
  analysis_run_id?: string;
  queue_item_id?: string;
  sub_id?: number;
  field_path: string;
  field_label?: string;
  raw_value: string | number;
  normalized_value?: string | number;
  engine: string;
  decision: string;
  candidate_json: ReviewCandidate[];
  confidence?: number;
  ai_status?: string;
  admin_action?: string;
  queue_status?: string;
  bridge_status?: string;
  bridge_status_source?: string;
  review_status?: string;
  resolution_status?: string;
  runtime_status_source?: string;
  rfi_template_draft?: string | null;
  created_at?: string | null;
}

export interface ReviewQueueRuntimeRef {
  synthetic_bundle_id?: string;
  analysis_run_id?: string;
  queue_item_id?: string;
  initial_result_id?: string;
}

export interface ReviewQueueViewStatus {
  review_status?: string;
  resolution_status?: string;
}

export interface ReviewQueueViewActions {
  can_open_comparison?: boolean;
  comparison_url?: string;
  comparison_disabled_reason?: string;
  can_request_evidence?: boolean;
  can_apply_result?: boolean;
}

export interface ReviewQueueViewItem {
  item_key: string;
  sub_id?: number;
  field_path: string;
  field_label?: string;
  raw_value: string | number;
  normalized_value?: string | number;
  engine: string;
  decision: string;
  candidate_json: ReviewCandidate[];
  confidence?: number;
  ai_status?: string;
  admin_action?: string;
  status: ReviewQueueViewStatus;
  runtime_ref: ReviewQueueRuntimeRef;
  rfi_template_draft?: string | null;
  created_at?: string | null;
  source_queue_item_id?: string;
  source_analysis_run_id?: string;
  source_batch_id?: string;
  source_item_type?: string;
  actions?: ReviewQueueViewActions;
  compat?: {
    legacy_review_item_id?: number;
  };
}

export interface ReviewQueueReadViewTarget {
  sub_id?: number;
  activity_id?: number;
  field_path?: string;
  field_label?: string;
}

export interface ReviewQueueReadViewObservation {
  field_path?: string;
  field_label?: string;
  raw_value: string | number;
  normalized_value?: string | number;
  engine?: string;
  decision: string;
  candidate_json?: ReviewCandidate[];
  confidence?: number;
  ai_status?: string;
}

export interface ReviewQueueReadViewItem {
  id: string;
  runtime_ref: ReviewQueueRuntimeRef;
  target: ReviewQueueReadViewTarget;
  observation: ReviewQueueReadViewObservation;
  status?: ReviewQueueViewStatus & {
    source?: string;
  };
  actions?: ReviewQueueViewActions;
}

export interface ReviewQueueReadViewResponse {
  items: ReviewQueueReadViewItem[];
  meta?: {
    schema_version?: string;
    endpoint_lifecycle?: string;
    canonical_target?: string;
  };
}

export interface XResolutionTask {
  synthetic_bundle_id: string;
  task_id: string;
  x_type: string;
  raw_value: string;
  target_governance_id_type: string;
  program_status: string;
  failure_reason: string;
  candidate_count: number;
  ai_recommendation: string;
  ai_request_status: string;
  review_status: string;
  apply_status: string;
  impact_level: string;
  analysis_run_id: string;
  queue_item_id: string;
  validation_log_id?: number | null;
  created_at: string;
}

export interface AiAssistRequest {
  synthetic_bundle_id?: string;
  request_id: string;
  task_id: string;
  target_type?: string;
  purpose: string;
  requested_by: string;
  requested_at?: string;
  input_snapshot_id?: string;
  status: string;
  model_version?: string;
  prompt_version?: string;
  stale_reason?: string | null;
}

export interface AiAssistResult {
  synthetic_bundle_id?: string;
  result_id: string;
  request_id: string;
  task_id: string;
  completed_at?: string;
  recommended_action: string;
  candidate_ranking: Array<Record<string, unknown>>;
  evidence_backed_findings: Array<Record<string, unknown>>;
  inferences: string[];
  missing_information: string[];
  rfi_draft?: string | null;
  warnings: string[];
}

export interface XResolutionPacket {
  packet_hash?: string;
  task?: XResolutionTask;
  ai_assist_requests: AiAssistRequest[];
  ai_assist_results: AiAssistResult[];
}

export interface XResolutionTaskResolution {
  items: XResolutionTask[];
  source: 'api' | 'demo' | 'empty';
}

export interface AiAssistReviewState {
  statusLabel: string;
  tone: 'slate' | 'indigo' | 'emerald' | 'amber' | 'red';
  requestLabel: string;
  result?: AiAssistResult;
}

export interface AgentDraft {
  item_key: string;
  review_item_id?: number;
  raw_value: string | number;
  suggested_action: string;
  explanation: string;
  rfi_question?: string;
  target_entity_id?: string;
  status: 'draft';
  source: 'mock_agent';
  created_at: string;
}

export interface TransformationRow {
  item_key: string;
  submission_label: string;
  field_label: string;
  raw_value: string;
  normalized_value: string;
  sl_decision: string;
  sl_summary: string;
  confidence_label: string;
  ai_summary: string;
  final_value: string;
  decision_label: 'AI draft' | 'Waiting';
  admin_action: string;
}

export interface AnalysisComparison {
  queue_item_id: string;
  analysis_run_id: string;
  initial_result_id: string;
  target_type: string;
  target_id: string;
  item_type: string;
  raw_value: string;
  initial_value: string;
  initial_policy: string;
  final_value: string;
  applied_policy: string;
  review_status: string;
  resolution_status: string;
  difference_type: string;
  difference_summary: string;
}

export interface AnalysisComparisonRow extends AnalysisComparison {
  target_label: string;
  review_label: string;
  difference_label: string;
  final_value_label: string;
}

export interface ReviewQueueResolution {
  items: ReviewQueueViewItem[];
  source: 'api' | 'demo' | 'empty';
}

export interface AnalysisComparisonResolution {
  items: AnalysisComparison[];
  source: 'api' | 'demo' | 'empty';
}

export interface ReviewQueueSummary {
  totalOpen: number;
  mappedCandidates: number;
  ambiguousCandidates: number;
  evidenceRequired: number;
  numericOutliers: number;
  aiDrafted: number;
  aiPending: number;
}

export const DEMO_REVIEW_ITEMS: LegacyReviewQueueItem[] = [
  {
    review_item_id: 90001,
    sub_id: 123,
    field_path: 'activity_data.raw_input',
    field_label: '소재명',
    raw_value: '铝板',
    normalized_value: '铝板',
    engine: 'sklearn',
    decision: 'mapped_candidate',
    candidate_json: [
      {
        entity_type: 'material',
        entity_id: 'MAT_ALUMINUM_SHEET',
        canonical_name: 'Aluminum Sheet',
        matched_alias: '铝板',
        language_code: 'zh',
        exact_match: true,
        similarity_score: 1,
      },
    ],
    confidence: 1,
    ai_status: 'not_run',
    admin_action: 'match_existing_material',
    queue_status: 'OPEN',
  },
  {
    review_item_id: 90002,
    sub_id: 123,
    field_path: 'activity_data.total_power',
    field_label: '전력 사용량',
    raw_value: '12000 kWh',
    normalized_value: '12 MWh',
    engine: 'sklearn',
    decision: 'numeric_outlier',
    candidate_json: [
      {
        metric: 'total_power',
        message: 'mock baseline 대비 전력 사용량이 높습니다.',
        observed: 12000,
        baseline: 10000,
      },
    ],
    confidence: 0.87,
    ai_status: 'not_run',
    admin_action: 'review_numeric_outlier',
    queue_status: 'OPEN',
  },
  {
    review_item_id: 90003,
    synthetic_bundle_id: 'pcf_runtime',
    analysis_run_id: 'AR-DEMO-0001',
    queue_item_id: 'RQ-DEMO-0003',
    sub_id: 124,
    field_path: 'activity_data.raw_input',
    field_label: '소재명',
    raw_value: '高导热复合片',
    normalized_value: '高导热复合片',
    engine: 'sklearn',
    decision: 'evidence_required',
    candidate_json: [],
    confidence: 0.12,
    ai_status: 'not_run',
    admin_action: 'request_evidence',
    queue_status: 'OPEN',
    rfi_template_draft: 'MSDS 또는 사양서를 증빙 파일로 첨부해 주세요.',
  },
];

export const DEMO_X_RESOLUTION_TASKS: XResolutionTask[] = [
  {
    synthetic_bundle_id: 'pcf_runtime',
    task_id: 'XRT-DEMO-0001',
    x_type: 'material',
    raw_value: '高导热复合片',
    target_governance_id_type: 'material_id',
    program_status: 'failed',
    failure_reason: 'new_governance_candidate',
    candidate_count: 0,
    ai_recommendation: 'recommended',
    ai_request_status: 'succeeded',
    review_status: 'pending',
    apply_status: 'not_applied',
    impact_level: 'medium',
    analysis_run_id: 'AR-DEMO-0001',
    queue_item_id: 'RQ-DEMO-0003',
    validation_log_id: 90003,
    created_at: '2026-06-01T10:00:00',
  },
];

export const DEMO_X_RESOLUTION_PACKETS_BY_TASK_ID: Record<string, XResolutionPacket> = {
  'XRT-DEMO-0001': {
    packet_hash: 'demo-packet',
    task: DEMO_X_RESOLUTION_TASKS[0],
    ai_assist_requests: [
      {
        synthetic_bundle_id: 'pcf_runtime',
        request_id: 'AIR-DEMO-0001',
        task_id: 'XRT-DEMO-0001',
        target_type: 'x_resolution_task',
        purpose: 'new_governance_candidate_packet',
        requested_by: 'inspection@local',
        requested_at: '2026-06-01T10:02:00',
        input_snapshot_id: 'demo-packet',
        status: 'succeeded',
        model_version: 'inspection-demo',
        prompt_version: 'x_resolution_packet:v1',
        stale_reason: null,
      },
    ],
    ai_assist_results: [
      {
        synthetic_bundle_id: 'pcf_runtime',
        result_id: 'AIRR-DEMO-0001',
        request_id: 'AIR-DEMO-0001',
        task_id: 'XRT-DEMO-0001',
        completed_at: '2026-06-01T10:04:00',
        recommended_action: 'recommend_request_evidence',
        candidate_ranking: [],
        evidence_backed_findings: [
          {
            finding: 'Supplier evidence describes a thermal conductive composite sheet.',
            evidence_id: 'DOC-DEMO-001',
          },
          {
            finding: 'The supplied description does not confirm the exact material composition.',
            evidence_id: 'DOC-DEMO-001',
          },
        ],
        inferences: [
          'This may need a new material governance candidate rather than an automatic existing material match.',
        ],
        missing_information: ['MSDS', 'Supplier material code'],
        rfi_draft: 'Please provide the MSDS, TDS, composition ratio, and supplier material code.',
        warnings: ['AI output is advisory and does not finalize the material_id.'],
      },
    ],
  },
};

export const DEMO_ANALYSIS_COMPARISONS: AnalysisComparison[] = [
  {
    queue_item_id: 'RQ-0004',
    analysis_run_id: 'AR-0001',
    initial_result_id: 'IAR-0004',
    target_type: 'field_value',
    target_id: 'ACT-9203.total_power',
    item_type: 'PROXY_REVIEW',
    raw_value: '',
    initial_value: '12400',
    initial_policy: 'PROXY_USED',
    final_value: '12400',
    applied_policy: 'ACCEPT_PROXY',
    review_status: 'ACCEPTED_EXCEPTION',
    resolution_status: 'RESOLVED',
    difference_type: 'NO_VALUE_CHANGE',
    difference_summary: 'human accepted proxy',
  },
  {
    queue_item_id: 'RQ-0003',
    analysis_run_id: 'AR-0001',
    initial_result_id: 'IAR-0003',
    target_type: 'monthly_observation',
    target_id: 'OBS-202605-9115-9115-LINE-9115-001-NATURAL_GAS',
    item_type: 'FIELD_REVIEW',
    raw_value: '486172.0',
    initial_value: '486172.0',
    initial_policy: 'AUTO_BLOCKED',
    final_value: '',
    applied_policy: '',
    review_status: 'NEEDS_EVIDENCE',
    resolution_status: 'RFI_PENDING',
    difference_type: 'UNRESOLVED',
    difference_summary: 'unit error blocked and not applied',
  },
  {
    queue_item_id: 'RQ-0001',
    analysis_run_id: 'AR-0001',
    initial_result_id: 'IAR-0001',
    target_type: 'monthly_observation',
    target_id: 'OBS-202605-9102-9102-LINE-9102-001-ELECTRICITY',
    item_type: 'ANOMALY_REVIEW',
    raw_value: '4.0625',
    initial_value: '4.0625',
    initial_policy: 'AUTO_SUSPECTED',
    final_value: '',
    applied_policy: '',
    review_status: 'UNREVIEWED',
    resolution_status: 'OPEN',
    difference_type: 'NOT_APPLIED',
    difference_summary: 'no applied result exists',
  },
];

export function resolveReviewQueueItems({
  apiItems,
  isError,
  showInspectionData,
}: {
  apiItems?: ReviewQueueViewItem[];
  isError: boolean;
  showInspectionData: boolean;
}): ReviewQueueResolution {
  if (apiItems && apiItems.length > 0) {
    return { items: apiItems, source: 'api' };
  }

  if (isError || showInspectionData) {
    return { items: DEMO_REVIEW_ITEMS.map(toLegacyReviewQueueViewItem), source: 'demo' };
  }

  return { items: [], source: 'empty' };
}

export function toLegacyReviewQueueViewItem(item: LegacyReviewQueueItem): ReviewQueueViewItem {
  const legacyId =
    item.review_item_id !== undefined && item.review_item_id !== null
      ? Number(item.review_item_id)
      : undefined;
  const itemKey =
    item.source_queue_item_id ||
    (legacyId ? `legacy:${legacyId}` : rawReviewItemRuntimeKey(item) || rawReviewItemKey(item));

  return {
    item_key: itemKey,
    sub_id: item.sub_id,
    field_path: item.field_path,
    field_label: item.field_label,
    raw_value: item.raw_value,
    normalized_value: item.normalized_value,
    engine: item.engine,
    decision: item.decision,
    candidate_json: item.candidate_json || [],
    confidence: item.confidence,
    ai_status: item.ai_status,
    admin_action: item.admin_action,
    status: {
      review_status: item.review_status,
      resolution_status: item.resolution_status,
    },
    runtime_ref: {
      synthetic_bundle_id: item.synthetic_bundle_id || item.source_batch_id,
      analysis_run_id: item.analysis_run_id || item.source_analysis_run_id,
      queue_item_id: item.queue_item_id || item.source_queue_item_id,
    },
    rfi_template_draft: item.rfi_template_draft,
    created_at: item.created_at,
    source_queue_item_id: item.source_queue_item_id,
    source_analysis_run_id: item.source_analysis_run_id,
    source_batch_id: item.source_batch_id,
    source_item_type: item.source_item_type,
    compat: legacyId ? { legacy_review_item_id: legacyId } : undefined,
  };
}

export function toReviewQueueViewItemFromReadView(
  item: ReviewQueueReadViewItem,
): ReviewQueueViewItem {
  const fieldPath = item.observation.field_path || item.target.field_path || 'unknown';

  return {
    item_key: item.id,
    sub_id: item.target.sub_id,
    field_path: fieldPath,
    field_label: item.observation.field_label || item.target.field_label,
    raw_value: item.observation.raw_value,
    normalized_value: item.observation.normalized_value,
    engine: item.observation.engine || 'analysis_runtime',
    decision: item.observation.decision,
    candidate_json: item.observation.candidate_json || [],
    confidence: item.observation.confidence,
    ai_status: item.observation.ai_status,
    status: {
      review_status: item.status?.review_status,
      resolution_status: item.status?.resolution_status,
    },
    runtime_ref: item.runtime_ref,
    actions: item.actions,
  };
}

export function resolveXResolutionTasks({
  apiItems,
  isError,
  showInspectionData,
}: {
  apiItems?: XResolutionTask[];
  isError: boolean;
  showInspectionData: boolean;
}): XResolutionTaskResolution {
  if (apiItems && apiItems.length > 0) {
    return { items: apiItems, source: 'api' };
  }

  if (isError || showInspectionData) {
    return { items: DEMO_X_RESOLUTION_TASKS, source: 'demo' };
  }

  return { items: [], source: 'empty' };
}

export function resolveAnalysisComparisons({
  apiItems,
  isError,
  showInspectionData,
}: {
  apiItems?: AnalysisComparison[];
  isError: boolean;
  showInspectionData: boolean;
}): AnalysisComparisonResolution {
  if (apiItems && apiItems.length > 0) {
    return { items: apiItems, source: 'api' };
  }

  if (isError || showInspectionData) {
    return { items: DEMO_ANALYSIS_COMPARISONS, source: 'demo' };
  }

  return { items: [], source: 'empty' };
}

export function buildReviewQueueSummary(
  items: ReviewQueueViewItem[],
  draftsByItemKey: Record<string, AgentDraft> = {},
): ReviewQueueSummary {
  const aiDrafted = items.filter((item) => draftsByItemKey[getReviewItemKey(item)]).length;

  return {
    totalOpen: items.length,
    mappedCandidates: items.filter((item) => item.decision === 'mapped_candidate').length,
    ambiguousCandidates: items.filter((item) => item.decision === 'ambiguous_candidates').length,
    evidenceRequired: items.filter((item) => item.decision === 'evidence_required').length,
    numericOutliers: items.filter((item) => item.decision === 'numeric_outlier').length,
    aiDrafted,
    aiPending: Math.max(items.length - aiDrafted, 0),
  };
}

export function getReviewItemKey(item: ReviewQueueViewItem) {
  return item.item_key;
}

function rawReviewItemKey(item: LegacyReviewQueueItem) {
  if (item.source_queue_item_id) {
    return item.source_queue_item_id;
  }

  if (item.review_item_id !== undefined && item.review_item_id !== null) {
    return String(item.review_item_id);
  }

  return `${item.sub_id ?? 'draft'}-${item.field_path}-${String(item.raw_value)}`;
}

function rawReviewItemRuntimeKey(item: LegacyReviewQueueItem) {
  const bundleId = item.synthetic_bundle_id || item.source_batch_id || '';
  const analysisRunId = item.analysis_run_id || item.source_analysis_run_id;
  const queueItemId = item.queue_item_id || item.source_queue_item_id;

  if (!analysisRunId || !queueItemId) {
    return undefined;
  }

  return `${bundleId}:${analysisRunId}:${queueItemId}`;
}

export function getReviewItemRuntimeKey(item: ReviewQueueViewItem) {
  const bundleId = item.runtime_ref.synthetic_bundle_id || item.source_batch_id || '';
  const analysisRunId = item.runtime_ref.analysis_run_id || item.source_analysis_run_id;
  const queueItemId = item.runtime_ref.queue_item_id || item.source_queue_item_id;

  if (!analysisRunId || !queueItemId) {
    return undefined;
  }

  return `${bundleId}:${analysisRunId}:${queueItemId}`;
}

export function getXResolutionTaskRuntimeKey(task: XResolutionTask) {
  return `${task.synthetic_bundle_id || ''}:${task.analysis_run_id}:${task.queue_item_id}`;
}

export function findXResolutionTaskForReviewItem(
  item: ReviewQueueViewItem,
  tasks: XResolutionTask[] = [],
) {
  const itemRuntimeKey = getReviewItemRuntimeKey(item);
  if (itemRuntimeKey) {
    return tasks.find((task) => getXResolutionTaskRuntimeKey(task) === itemRuntimeKey);
  }

  const rawValue = normalizeRawForMatching(item.raw_value);
  if (!rawValue) {
    return undefined;
  }

  return tasks.find((task) => normalizeRawForMatching(task.raw_value) === rawValue);
}

function normalizeRawForMatching(value: string | number | undefined | null) {
  if (value === undefined || value === null) {
    return '';
  }

  return String(value).trim().toLowerCase();
}

export function getAiAssistButtonLabel(task?: XResolutionTask) {
  if (!task) return 'AI Draft';

  const labels: Record<string, string> = {
    not_requested: 'AI Assist',
    skipped_with_reason: 'AI Assist',
    queued: 'AI Queued',
    running: 'AI Running',
    succeeded: 'AI Ready',
    failed: 'Retry AI',
    timeout: 'Retry AI',
    stale: 'Refresh AI',
  };

  return labels[task.ai_request_status] || 'AI Assist';
}

export function isAiAssistRequestable(task?: XResolutionTask) {
  if (!task) return false;
  return ['not_requested', 'skipped_with_reason', 'failed', 'timeout', 'stale'].includes(task.ai_request_status);
}

export function getXResolutionAssistPurpose(task: XResolutionTask) {
  const purposes: Record<string, string> = {
    ambiguous_candidates: 'candidate_explanation',
    evidence_required: 'evidence_summary',
    new_governance_candidate: 'new_governance_candidate_packet',
    no_candidate: 'new_governance_candidate_packet',
  };

  return purposes[task.failure_reason] || 'candidate_explanation';
}

export function buildAiAssistReviewState(
  task?: XResolutionTask,
  packet?: XResolutionPacket,
): AiAssistReviewState | undefined {
  if (!task) return undefined;

  const request = packet?.ai_assist_requests?.at(-1);
  const result = packet?.ai_assist_results?.at(-1);
  const requestLabel = request
    ? `${request.purpose} by ${request.requested_by}`
    : task.ai_recommendation === 'recommended'
      ? 'recommended by policy'
      : 'not requested';

  if (task.ai_request_status === 'succeeded') {
    return {
      statusLabel: result ? 'AI result ready' : 'AI result pending',
      tone: result ? 'emerald' : 'indigo',
      requestLabel,
      result,
    };
  }

  const statusMeta: Record<string, Pick<AiAssistReviewState, 'statusLabel' | 'tone'>> = {
    not_requested: { statusLabel: 'AI not requested', tone: 'slate' },
    skipped_with_reason: { statusLabel: 'AI skipped', tone: 'amber' },
    queued: { statusLabel: 'AI request queued', tone: 'indigo' },
    running: { statusLabel: 'AI running', tone: 'indigo' },
    failed: { statusLabel: 'AI failed', tone: 'red' },
    timeout: { statusLabel: 'AI timed out', tone: 'red' },
    stale: { statusLabel: 'AI result stale', tone: 'amber' },
  };
  const meta = statusMeta[task.ai_request_status] || { statusLabel: 'AI assist status unknown', tone: 'slate' };

  return {
    ...meta,
    requestLabel,
    result,
  };
}

export function formatConfidence(confidence?: number) {
  if (confidence === undefined || confidence === null) return '-';
  return `${Math.round(confidence * 100)}%`;
}

export function candidateSummary(item: ReviewQueueViewItem) {
  const first = item.candidate_json?.[0];
  if (!first) return '후보 없음';

  if (first.entity_id) {
    return `${first.entity_id}${first.canonical_name ? ` · ${first.canonical_name}` : ''}`;
  }

  return first.message || '검사 신호 있음';
}

export function actionLabel(action?: string) {
  const labels: Record<string, string> = {
    match_existing_material: '매칭 확정',
    review_numeric_outlier: '수치 확인',
    request_evidence: '증빙 요청',
    review_new_catalog_candidate: '신규 검토',
    select_governance_site: '공장 선택',
    direct_confirm: '직접 확정',
  };

  return labels[action || ''] || '직접 확인';
}

export function buildMockAgentDraft(item: ReviewQueueViewItem): AgentDraft {
  const firstCandidate = item.candidate_json?.[0];
  const itemKey = getReviewItemKey(item);
  const base = {
    item_key: itemKey,
    review_item_id: item.compat?.legacy_review_item_id,
    raw_value: item.raw_value,
    status: 'draft' as const,
    source: 'mock_agent' as const,
    created_at: new Date().toISOString(),
  };

  if (item.decision === 'mapped_candidate' && firstCandidate?.entity_id) {
    return {
      ...base,
      suggested_action: 'match_existing_material',
      target_entity_id: firstCandidate.entity_id,
      explanation:
        `Mock agent draft: SKLearn matched this raw value to governance catalog entity ${firstCandidate.entity_id}. Admin should confirm the governance ID, not invent a new material.`,
    };
  }

  if (item.decision === 'numeric_outlier') {
    return {
      ...base,
      suggested_action: 'review_numeric_outlier',
      explanation:
        'Mock agent draft: the normalized number is retained, but the value is outside the current baseline band and should stay in manager review.',
      rfi_question:
        'Please confirm the reporting period, site scope, and source meter used for this activity value.',
    };
  }

  if (item.decision === 'evidence_required') {
    return {
      ...base,
      suggested_action: 'request_evidence',
      explanation:
        'Mock agent draft: no governance catalog entity is confident enough. This is not an error by itself if the submitter can provide evidence.',
      rfi_question:
        'Please attach evidence such as MSDS, product spec, supplier certificate, or an internal material master reference.',
    };
  }

  return {
    ...base,
    suggested_action: item.admin_action || 'manual_review',
    explanation:
      'Mock agent draft: this item needs manager review because the current rule result does not authorize an automatic final value.',
  };
}

export function buildTransformationRows(
  items: ReviewQueueViewItem[],
  draftsByItemKey: Record<string, AgentDraft>,
): TransformationRow[] {
  return items.map((item) => {
    const itemKey = getReviewItemKey(item);
    const draft = draftsByItemKey[itemKey];
    const fallbackFinalValue = String(item.normalized_value ?? item.raw_value);

    return {
      item_key: itemKey,
      submission_label: `#${String(item.sub_id ?? 0).padStart(5, '0')}`,
      field_label: item.field_label || item.field_path,
      raw_value: String(item.raw_value),
      normalized_value: String(item.normalized_value ?? '-'),
      sl_decision: item.decision,
      sl_summary: candidateSummary(item),
      confidence_label: formatConfidence(item.confidence),
      ai_summary: draft?.explanation || 'AI draft has not been generated yet.',
      final_value: draft?.target_entity_id || fallbackFinalValue,
      decision_label: draft ? 'AI draft' : 'Waiting',
      admin_action: draft?.suggested_action || item.admin_action || 'manual_review',
    };
  });
}

export function buildAnalysisComparisonRows(
  comparisons: AnalysisComparison[],
): AnalysisComparisonRow[] {
  return comparisons.map((comparison) => ({
    ...comparison,
    target_label: comparison.target_id || comparison.queue_item_id,
    review_label: `${comparison.review_status} / ${comparison.resolution_status}`,
    difference_label: differenceLabel(comparison.difference_type, comparison.resolution_status),
    final_value_label: comparison.final_value || 'not applied',
  }));
}

export function differenceLabel(differenceType: string, resolutionStatus?: string) {
  if (differenceType === 'NO_VALUE_CHANGE') return 'No value change';
  if (differenceType === 'CORRECTED_VALUE') return 'Corrected value';
  if (differenceType === 'POLICY_ONLY_CHANGE') return 'Policy change';
  if (differenceType === 'UNRESOLVED' || resolutionStatus === 'RFI_PENDING') return 'Waiting evidence';
  if (differenceType === 'NOT_APPLIED') return 'Not applied';
  return differenceType;
}
