const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const sourcePath = path.join(
  __dirname,
  '..',
  'src',
  'components',
  'dashboard',
  'reviewQueueModel.ts',
);
const retirementDocPath = path.join(
  __dirname,
  '..',
  '..',
  'docs',
  'architecture',
  'validation-log-bridge-retirement.md',
);

const source = fs.readFileSync(sourcePath, 'utf8');
const retirementDoc = fs.readFileSync(retirementDocPath, 'utf8');
const transpiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2020,
  },
});

const moduleRef = { exports: {} };
const context = {
  exports: moduleRef.exports,
  module: moduleRef,
  require,
  console,
};
vm.runInNewContext(transpiled.outputText, context, { filename: sourcePath });

const {
  DEMO_ANALYSIS_COMPARISONS,
  DEMO_REVIEW_ITEMS,
  DEMO_X_RESOLUTION_PACKETS_BY_TASK_ID,
  DEMO_X_RESOLUTION_TASKS,
  buildAnalysisComparisonRows,
  buildAiAssistReviewState,
  buildMockAgentDraft,
  buildReviewQueueSummary,
  buildTransformationRows,
  findXResolutionTaskForReviewItem,
  getAiAssistButtonLabel,
  getReviewItemKey,
  getXResolutionAssistPurpose,
  isAiAssistRequestable,
  resolveAnalysisComparisons,
  resolveReviewQueueItems,
  resolveXResolutionTasks,
  toLegacyReviewQueueViewItem,
  toReviewQueueViewItemFromReadView,
} = moduleRef.exports;

assert.doesNotMatch(source, /export interface ReviewQueueItem\b/);
assert.match(source, /export interface LegacyReviewQueueItem\b/);
assert.match(source, /toLegacyReviewQueueViewItem/);
assert.doesNotMatch(source, /\btoReviewQueueViewItem\(/);
const legacyReviewItemIdLines = source
  .split(/\r?\n/)
  .map((line) => line.trim())
  .filter((line) => line.includes('legacy_review_item_id'));
assert.deepEqual(legacyReviewItemIdLines, [
  'legacy_review_item_id?: number;',
  'compat: legacyId ? { legacy_review_item_id: legacyId } : undefined,',
  'review_item_id: item.compat?.legacy_review_item_id,',
]);
assert.match(
  source,
  /export function buildMockAgentDraft\(item: ReviewQueueViewItem\): AgentDraft \{[\s\S]*review_item_id: item\.compat\?\.legacy_review_item_id,/,
);
assert.match(
  retirementDoc,
  /Frontend legacy review ids may be read only by mock draft compatibility code\./,
);

assert.equal(DEMO_REVIEW_ITEMS.length, 3);

const materialItem = DEMO_REVIEW_ITEMS[0];
const materialViewItem = toLegacyReviewQueueViewItem(materialItem);
const materialDraft = buildMockAgentDraft(materialViewItem);
assert.equal(materialDraft.suggested_action, 'match_existing_material');
assert.equal(materialDraft.target_entity_id, 'MAT_ALUMINUM_SHEET');
assert.match(materialDraft.explanation, /governance/i);

const outlierDraft = buildMockAgentDraft(toLegacyReviewQueueViewItem(DEMO_REVIEW_ITEMS[1]));
assert.equal(outlierDraft.suggested_action, 'review_numeric_outlier');
assert.match(outlierDraft.rfi_question, /period|scope/i);

const evidenceDraft = buildMockAgentDraft(toLegacyReviewQueueViewItem(DEMO_REVIEW_ITEMS[2]));
assert.equal(evidenceDraft.suggested_action, 'request_evidence');
assert.match(evidenceDraft.rfi_question, /evidence|spec/i);

const demoViewItems = DEMO_REVIEW_ITEMS.map(toLegacyReviewQueueViewItem);
const rows = buildTransformationRows(demoViewItems, {
  [getReviewItemKey(materialViewItem)]: materialDraft,
});
assert.equal(rows[0].final_value, 'MAT_ALUMINUM_SHEET');
assert.equal(rows[0].decision_label, 'AI draft');
assert.equal(rows[1].decision_label, 'Waiting');

const apiOnlyItems = [
  {
    review_item_id: 777,
    sub_id: 9001,
    field_path: 'activity_data.raw_input',
    field_label: '소재명',
    raw_value: 'synthetic-api-row',
    normalized_value: 'synthetic-api-row',
    engine: 'synthetic_import',
    decision: 'evidence_required',
    candidate_json: [],
    confidence: 0.2,
    ai_status: 'not_run',
    admin_action: 'request_evidence',
    queue_status: 'OPEN',
  },
];

const apiViewItems = apiOnlyItems.map(toLegacyReviewQueueViewItem);
const resolvedApi = resolveReviewQueueItems({
  apiItems: apiViewItems,
  isError: false,
  showInspectionData: true,
});
assert.equal(resolvedApi.source, 'api');
assert.equal(resolvedApi.items.length, 1);
assert.equal(resolvedApi.items[0].raw_value, 'synthetic-api-row');

const legacyViewItem = toLegacyReviewQueueViewItem({
  ...apiOnlyItems[0],
  review_item_id: 777,
  queue_status: 'OPEN',
  bridge_status: 'CLOSED',
  bridge_status_source: 'validation_log',
  runtime_status_source: 'analysis_review_event_projection',
  synthetic_bundle_id: 'pcf_runtime',
  analysis_run_id: 'AR-0001',
  queue_item_id: 'RQ-0001',
});

assert.equal(legacyViewItem.item_key, 'legacy:777');
assert.equal(legacyViewItem.sub_id, 9001);
assert.equal(legacyViewItem.runtime_ref.analysis_run_id, 'AR-0001');
assert.equal(legacyViewItem.runtime_ref.queue_item_id, 'RQ-0001');
assert.equal(legacyViewItem.status.review_status, undefined);
assert.equal(legacyViewItem.status.resolution_status, undefined);
assert.equal(Object.hasOwn(legacyViewItem, 'review_item_id'), false);
assert.equal(Object.hasOwn(legacyViewItem, 'queue_status'), false);
assert.equal(Object.hasOwn(legacyViewItem, 'bridge_status'), false);
assert.equal(Object.hasOwn(legacyViewItem, 'bridge_status_source'), false);
assert.equal(
  getReviewItemKey(toLegacyReviewQueueViewItem({
    ...apiOnlyItems[0],
    source_queue_item_id: 'RQ-9999',
  })),
  'RQ-9999',
);

const resolvedDemo = resolveReviewQueueItems({
  apiItems: undefined,
  isError: true,
  showInspectionData: false,
});
assert.equal(resolvedDemo.source, 'demo');
assert.equal(resolvedDemo.items.length, DEMO_REVIEW_ITEMS.length);
assert.equal(resolvedDemo.items[0].item_key, 'legacy:90001');
assert.equal(Object.hasOwn(resolvedDemo.items[0], 'queue_status'), false);

const readViewItem = toReviewQueueViewItemFromReadView({
  id: 'runtime:pcf_runtime:AR-0001:RQ-0001',
  runtime_ref: {
    synthetic_bundle_id: 'pcf_runtime',
    analysis_run_id: 'AR-0001',
    queue_item_id: 'RQ-0001',
    initial_result_id: 'IAR-0001',
  },
  target: {
    sub_id: 9001,
    activity_id: 1234,
    field_path: 'activity_data.raw_input',
    field_label: 'Material',
  },
  observation: {
    field_path: 'activity_data.raw_input',
    field_label: 'Material',
    raw_value: 'synthetic-api-row',
    normalized_value: 'UNKNOWN',
    engine: 'analysis_runtime',
    decision: 'evidence_required',
    candidate_json: [],
    confidence: 0.2,
    ai_status: 'not_run',
  },
  status: {
    review_status: 'HUMAN_CONFIRMED',
    resolution_status: 'RESOLVED',
    source: 'analysis_review_event_projection',
  },
  actions: {
    can_open_comparison: true,
    comparison_url: '/api/analysis-runs/AR-0001/review-queue/RQ-0001/comparison',
  },
});

assert.equal(readViewItem.item_key, 'runtime:pcf_runtime:AR-0001:RQ-0001');
assert.equal(readViewItem.sub_id, 9001);
assert.equal(readViewItem.field_path, 'activity_data.raw_input');
assert.equal(readViewItem.field_label, 'Material');
assert.equal(readViewItem.raw_value, 'synthetic-api-row');
assert.equal(readViewItem.normalized_value, 'UNKNOWN');
assert.equal(readViewItem.status.review_status, 'HUMAN_CONFIRMED');
assert.equal(readViewItem.status.resolution_status, 'RESOLVED');
assert.equal(readViewItem.runtime_ref.synthetic_bundle_id, 'pcf_runtime');
assert.equal(readViewItem.runtime_ref.analysis_run_id, 'AR-0001');
assert.equal(readViewItem.runtime_ref.queue_item_id, 'RQ-0001');
assert.equal(readViewItem.runtime_ref.initial_result_id, 'IAR-0001');
assert.equal(readViewItem.actions.can_open_comparison, true);
assert.equal(
  readViewItem.actions.comparison_url,
  '/api/analysis-runs/AR-0001/review-queue/RQ-0001/comparison',
);
assert.equal(Object.hasOwn(readViewItem, 'review_item_id'), false);
assert.equal(Object.hasOwn(readViewItem, 'queue_status'), false);
assert.equal(Object.hasOwn(readViewItem, 'bridge_status'), false);
assert.equal(Object.hasOwn(readViewItem, 'bridge_status_source'), false);
assert.equal(Object.hasOwn(readViewItem, 'legacy_bridge'), false);
assert.equal(Object.hasOwn(readViewItem, 'rfi_template_draft'), false);
assert.equal(Object.hasOwn(readViewItem, 'compat'), false);

const summary = buildReviewQueueSummary(demoViewItems, {
  [getReviewItemKey(materialViewItem)]: materialDraft,
});
assert.equal(summary.totalOpen, 3);
assert.equal(summary.evidenceRequired, 1);
assert.equal(summary.numericOutliers, 1);
assert.equal(summary.aiDrafted, 1);
assert.equal(summary.aiPending, 2);

const linkedReviewItem = {
  ...apiOnlyItems[0],
  synthetic_bundle_id: 'pcf_runtime',
  analysis_run_id: 'AR-0001',
  queue_item_id: 'RQ-0001',
};
const linkedViewItem = toLegacyReviewQueueViewItem(linkedReviewItem);
const xResolutionTasks = [
  {
    synthetic_bundle_id: 'pcf_runtime',
    task_id: 'XRT-0001',
    x_type: 'material',
    raw_value: 'synthetic-api-row',
    target_governance_id_type: 'material_id',
    program_status: 'failed',
    failure_reason: 'evidence_required',
    candidate_count: 0,
    ai_recommendation: 'recommended',
    ai_request_status: 'not_requested',
    review_status: 'pending',
    apply_status: 'not_applied',
    impact_level: 'medium',
    analysis_run_id: 'AR-0001',
    queue_item_id: 'RQ-0001',
    validation_log_id: 777,
    created_at: '2026-06-01T10:00:00',
  },
];
const matchedTask = findXResolutionTaskForReviewItem(linkedViewItem, xResolutionTasks);
assert.equal(matchedTask.task_id, 'XRT-0001');
assert.equal(getAiAssistButtonLabel(matchedTask), 'AI Assist');
assert.equal(getXResolutionAssistPurpose(matchedTask), 'evidence_summary');
assert.equal(isAiAssistRequestable(matchedTask), true);
assert.equal(
  findXResolutionTaskForReviewItem(
    {
      ...linkedViewItem,
      runtime_ref: {
        ...linkedViewItem.runtime_ref,
        queue_item_id: 'RQ-4040',
      },
    },
    xResolutionTasks,
  ),
  undefined,
);
assert.equal(
  findXResolutionTaskForReviewItem(
    toLegacyReviewQueueViewItem({
      ...apiOnlyItems[0],
      raw_value: '高导热复合片',
    }),
    DEMO_X_RESOLUTION_TASKS,
  ).task_id,
  'XRT-DEMO-0001',
);

const queuedTask = { ...matchedTask, ai_request_status: 'queued' };
assert.equal(getAiAssistButtonLabel(queuedTask), 'AI Queued');
assert.equal(isAiAssistRequestable(queuedTask), false);
assert.equal(
  getXResolutionAssistPurpose({ ...matchedTask, failure_reason: 'new_governance_candidate' }),
  'new_governance_candidate_packet',
);

const resolvedDemoTasks = resolveXResolutionTasks({
  apiItems: undefined,
  isError: true,
  showInspectionData: true,
});
assert.equal(resolvedDemoTasks.source, 'demo');
assert.equal(resolvedDemoTasks.items.length, 1);
assert.equal(DEMO_X_RESOLUTION_TASKS[0].ai_request_status, 'succeeded');

const demoAiState = buildAiAssistReviewState(
  DEMO_X_RESOLUTION_TASKS[0],
  DEMO_X_RESOLUTION_PACKETS_BY_TASK_ID[DEMO_X_RESOLUTION_TASKS[0].task_id],
);
assert.equal(demoAiState.statusLabel, 'AI result ready');
assert.equal(demoAiState.requestLabel, 'new_governance_candidate_packet by inspection@local');
assert.equal(demoAiState.result.recommended_action, 'recommend_request_evidence');
assert.equal(demoAiState.result.missing_information.join('|'), 'MSDS|Supplier material code');

const queuedAiState = buildAiAssistReviewState(
  {
    ...matchedTask,
    ai_request_status: 'queued',
  },
  {
    ai_assist_requests: [
      {
        request_id: 'AIR-0002',
        task_id: matchedTask.task_id,
        purpose: 'evidence_summary',
        requested_by: 'buyer-admin@local',
        status: 'queued',
      },
    ],
    ai_assist_results: [],
  },
);
assert.equal(queuedAiState.statusLabel, 'AI request queued');
assert.equal(queuedAiState.requestLabel, 'evidence_summary by buyer-admin@local');
assert.equal(queuedAiState.result, undefined);

assert.equal(buildAiAssistReviewState(undefined, undefined), undefined);

const comparisonRows = buildAnalysisComparisonRows(DEMO_ANALYSIS_COMPARISONS);
assert.equal(comparisonRows.length, 3);
assert.equal(comparisonRows[0].initial_policy, 'PROXY_USED');
assert.equal(comparisonRows[0].final_value, '12400');
assert.equal(comparisonRows[0].difference_label, 'No value change');
assert.equal(comparisonRows[1].difference_label, 'Waiting evidence');
assert.equal(comparisonRows[2].difference_label, 'Not applied');

const resolvedComparisonApi = resolveAnalysisComparisons({
  apiItems: [DEMO_ANALYSIS_COMPARISONS[0]],
  isError: false,
  showInspectionData: true,
});
assert.equal(resolvedComparisonApi.source, 'api');
assert.equal(resolvedComparisonApi.items.length, 1);

const resolvedComparisonDemo = resolveAnalysisComparisons({
  apiItems: undefined,
  isError: true,
  showInspectionData: false,
});
assert.equal(resolvedComparisonDemo.source, 'demo');
assert.equal(resolvedComparisonDemo.items.length, DEMO_ANALYSIS_COMPARISONS.length);

console.log('review queue model tests passed');
