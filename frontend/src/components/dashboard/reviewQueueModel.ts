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

export interface ReviewQueueItem {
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
  rfi_template_draft?: string | null;
  created_at?: string | null;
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
  items: ReviewQueueItem[];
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

export const DEMO_REVIEW_ITEMS: ReviewQueueItem[] = [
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
  apiItems?: ReviewQueueItem[];
  isError: boolean;
  showInspectionData: boolean;
}): ReviewQueueResolution {
  if (apiItems && apiItems.length > 0) {
    return { items: apiItems, source: 'api' };
  }

  if (isError || showInspectionData) {
    return { items: DEMO_REVIEW_ITEMS, source: 'demo' };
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
  items: ReviewQueueItem[],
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

export function getReviewItemKey(item: ReviewQueueItem) {
  if (item.source_queue_item_id) {
    return item.source_queue_item_id;
  }

  if (item.review_item_id !== undefined && item.review_item_id !== null) {
    return String(item.review_item_id);
  }

  return `${item.sub_id ?? 'draft'}-${item.field_path}-${String(item.raw_value)}`;
}

export function getReviewItemRuntimeKey(item: ReviewQueueItem) {
  const bundleId = item.synthetic_bundle_id || item.source_batch_id || '';
  const analysisRunId = item.analysis_run_id || item.source_analysis_run_id;
  const queueItemId = item.queue_item_id || item.source_queue_item_id;

  if (!analysisRunId || !queueItemId) {
    return undefined;
  }

  return `${bundleId}:${analysisRunId}:${queueItemId}`;
}

export function getXResolutionTaskRuntimeKey(task: XResolutionTask) {
  return `${task.synthetic_bundle_id || ''}:${task.analysis_run_id}:${task.queue_item_id}`;
}

export function findXResolutionTaskForReviewItem(
  item: ReviewQueueItem,
  tasks: XResolutionTask[] = [],
) {
  const itemRuntimeKey = getReviewItemRuntimeKey(item);
  if (!itemRuntimeKey) {
    return undefined;
  }

  return tasks.find((task) => getXResolutionTaskRuntimeKey(task) === itemRuntimeKey);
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

export function formatConfidence(confidence?: number) {
  if (confidence === undefined || confidence === null) return '-';
  return `${Math.round(confidence * 100)}%`;
}

export function candidateSummary(item: ReviewQueueItem) {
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

export function buildMockAgentDraft(item: ReviewQueueItem): AgentDraft {
  const firstCandidate = item.candidate_json?.[0];
  const itemKey = getReviewItemKey(item);
  const base = {
    item_key: itemKey,
    review_item_id: item.review_item_id,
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
  items: ReviewQueueItem[],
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
