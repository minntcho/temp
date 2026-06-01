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

const source = fs.readFileSync(sourcePath, 'utf8');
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
  buildAnalysisComparisonRows,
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
} = moduleRef.exports;

assert.equal(DEMO_REVIEW_ITEMS.length, 3);

const materialItem = DEMO_REVIEW_ITEMS[0];
const materialDraft = buildMockAgentDraft(materialItem);
assert.equal(materialDraft.suggested_action, 'match_existing_material');
assert.equal(materialDraft.target_entity_id, 'MAT_ALUMINUM_SHEET');
assert.match(materialDraft.explanation, /governance/i);

const outlierDraft = buildMockAgentDraft(DEMO_REVIEW_ITEMS[1]);
assert.equal(outlierDraft.suggested_action, 'review_numeric_outlier');
assert.match(outlierDraft.rfi_question, /period|scope/i);

const evidenceDraft = buildMockAgentDraft(DEMO_REVIEW_ITEMS[2]);
assert.equal(evidenceDraft.suggested_action, 'request_evidence');
assert.match(evidenceDraft.rfi_question, /evidence|spec/i);

const rows = buildTransformationRows(DEMO_REVIEW_ITEMS, {
  [getReviewItemKey(materialItem)]: materialDraft,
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

const resolvedApi = resolveReviewQueueItems({
  apiItems: apiOnlyItems,
  isError: false,
  showInspectionData: true,
});
assert.equal(resolvedApi.source, 'api');
assert.equal(resolvedApi.items.length, 1);
assert.equal(resolvedApi.items[0].raw_value, 'synthetic-api-row');
assert.equal(
  getReviewItemKey({
    ...apiOnlyItems[0],
    source_queue_item_id: 'RQ-9999',
  }),
  'RQ-9999',
);

const resolvedDemo = resolveReviewQueueItems({
  apiItems: undefined,
  isError: true,
  showInspectionData: false,
});
assert.equal(resolvedDemo.source, 'demo');
assert.equal(resolvedDemo.items.length, DEMO_REVIEW_ITEMS.length);

const summary = buildReviewQueueSummary(DEMO_REVIEW_ITEMS, {
  [getReviewItemKey(materialItem)]: materialDraft,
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
const matchedTask = findXResolutionTaskForReviewItem(linkedReviewItem, xResolutionTasks);
assert.equal(matchedTask.task_id, 'XRT-0001');
assert.equal(getAiAssistButtonLabel(matchedTask), 'AI Assist');
assert.equal(getXResolutionAssistPurpose(matchedTask), 'evidence_summary');
assert.equal(isAiAssistRequestable(matchedTask), true);
assert.equal(
  findXResolutionTaskForReviewItem({ ...linkedReviewItem, queue_item_id: 'RQ-4040' }, xResolutionTasks),
  undefined,
);

const queuedTask = { ...matchedTask, ai_request_status: 'queued' };
assert.equal(getAiAssistButtonLabel(queuedTask), 'AI Queued');
assert.equal(isAiAssistRequestable(queuedTask), false);
assert.equal(
  getXResolutionAssistPurpose({ ...matchedTask, failure_reason: 'new_governance_candidate' }),
  'new_governance_candidate_packet',
);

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
