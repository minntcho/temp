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
  'injectionWorkflowModel.ts',
);

const source = fs.readFileSync(sourcePath, 'utf8');
const dashboardPageSource = fs.readFileSync(
  path.join(__dirname, '..', 'src', 'app', 'dashboard', 'page.tsx'),
  'utf8',
);

assert.doesNotMatch(source, /\bLegacyReviewQueueItem\b/);
assert.doesNotMatch(dashboardPageSource, /\btoLegacyReviewQueueViewItem\b/);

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
  INITIAL_INJECTION_WORKFLOW_STATE,
  advanceInjectionWorkflow,
  buildInjectedAnomalyCandidates,
  buildInjectedAnalysisComparisons,
  buildInjectedAppliedResults,
  buildInjectedReviewEvent,
  buildInjectedReviewQueueItems,
  buildInjectionEmissionSeries,
  buildInjectionReviewQueueRows,
  buildInjectionWorkflowSummary,
  buildLatestInjectedReviewEventMap,
  appendInjectedReviewEvent,
  filterInjectedReviewEvents,
  keepLatestInjectionBatches,
  resetInjectionWorkflow,
} = moduleRef.exports;

assert.equal(INITIAL_INJECTION_WORKFLOW_STATE.activeBatchIndex, -1);
assert.equal(INITIAL_INJECTION_WORKFLOW_STATE.currentBatch, null);
assert.equal(JSON.stringify(INITIAL_INJECTION_WORKFLOW_STATE.appliedBatches), '[]');

const initialSummary = buildInjectionWorkflowSummary(INITIAL_INJECTION_WORKFLOW_STATE);
assert.equal(initialSummary.batchLabel, 'No injected batch');
assert.equal(initialSummary.queueItemCount, 0);

const initialSeries = buildInjectionEmissionSeries(INITIAL_INJECTION_WORKFLOW_STATE);
assert.equal(initialSeries.at(-1).month, '2026-05');

const firstState = advanceInjectionWorkflow(INITIAL_INJECTION_WORKFLOW_STATE);
assert.equal(firstState.currentBatch.batch_id, 'IB-202606-0042');
assert.equal(firstState.currentBatch.analysis_run_id, 'AR-0002');
assert.equal(firstState.currentBatch.random_seed, 42);
assert.equal(firstState.currentBatch.submitted_row_count, 4);
assert.equal(firstState.currentBatch.initial_result_count, 4);
assert.equal(firstState.currentBatch.queue_item_count, 3);

const firstSummary = buildInjectionWorkflowSummary(firstState);
assert.equal(firstSummary.batchLabel, 'IB-202606-0042');
assert.equal(firstSummary.analysisRunLabel, 'AR-0002');
assert.equal(firstSummary.queueItemCount, 3);
assert.equal(firstSummary.injectedBatchCount, 1);

const firstQueueRows = buildInjectionReviewQueueRows(firstState);
assert.equal(firstQueueRows.length, 3);
assert.equal(
  JSON.stringify(firstQueueRows.map((row) => row.item_type).sort()),
  JSON.stringify(['ANOMALY_REVIEW', 'FIELD_REVIEW', 'PROXY_REVIEW']),
);
assert(!firstQueueRows.some((row) => row.effect_type === 'normal_monthly_submission'));

const firstProjectedReviewItems = buildInjectedReviewQueueItems(firstState);
assert.equal(firstProjectedReviewItems.length, 3);
assert.equal(firstProjectedReviewItems[0].item_key, 'RQ-0005');
assert.equal(firstProjectedReviewItems[0].source_queue_item_id, 'RQ-0005');
assert.equal(firstProjectedReviewItems[0].source_analysis_run_id, 'AR-0002');
assert.equal(firstProjectedReviewItems[0].runtime_ref.synthetic_bundle_id, 'IB-202606-0042');
assert.equal(firstProjectedReviewItems[0].runtime_ref.analysis_run_id, 'AR-0002');
assert.equal(firstProjectedReviewItems[0].runtime_ref.queue_item_id, 'RQ-0005');
assert.equal(Object.hasOwn(firstProjectedReviewItems[0], 'queue_status'), false);
assert.equal(firstProjectedReviewItems[0].engine, 'analysis_run_projection');
assert.equal(firstProjectedReviewItems[0].decision, 'evidence_required');
assert.equal(firstProjectedReviewItems[1].decision, 'numeric_outlier');
assert.equal(firstProjectedReviewItems[1].candidate_json[0].metric, 'electricity_intensity_spike');

const firstInjectedAnomalies = buildInjectedAnomalyCandidates(firstState);
assert.equal(firstInjectedAnomalies.length, 1);
assert.equal(firstInjectedAnomalies[0].candidate_id, 'AC-RQ-0006');
assert.equal(firstInjectedAnomalies[0].period_start, '2026-06');
assert.equal(firstInjectedAnomalies[0].reason_code, 'electricity_intensity_spike');
assert.equal(firstInjectedAnomalies[0].auto_status, 'AUTO_SUSPECTED');

const firstPendingSeries = buildInjectionEmissionSeries(firstState, {});
assert.equal(firstPendingSeries.at(-1).month, '2026-06');
assert.equal(firstPendingSeries.at(-1).applied_tco2e, firstPendingSeries.at(-1).initial_tco2e);
assert.equal(firstPendingSeries.at(-1).changed_queue_items, 0);

const pendingComparisons = buildInjectedAnalysisComparisons(firstState, {});
assert.equal(pendingComparisons.length, 3);
assert.equal(pendingComparisons[0].queue_item_id, 'RQ-0005');
assert.equal(pendingComparisons[0].review_status, 'UNREVIEWED');
assert.equal(pendingComparisons[0].resolution_status, 'OPEN');
assert.equal(pendingComparisons[0].difference_type, 'NOT_APPLIED');
assert.equal(pendingComparisons[0].final_value, '');

const acceptedProxyEvent = buildInjectedReviewEvent(firstState, 'RQ-0005', 'ACCEPT_PROXY');
assert.equal(acceptedProxyEvent.queue_item_id, 'RQ-0005');
assert.equal(acceptedProxyEvent.analysis_run_id, 'AR-0002');
assert.equal(acceptedProxyEvent.review_status, 'ACCEPTED_EXCEPTION');
assert.equal(acceptedProxyEvent.resolution_status, 'RESOLVED');
assert.equal(acceptedProxyEvent.applied_policy, 'ACCEPT_PROXY');

let reviewEventLog = appendInjectedReviewEvent(firstState, [], 'RQ-0005', 'ACCEPT_PROXY');
reviewEventLog = appendInjectedReviewEvent(firstState, reviewEventLog, 'RQ-0005', 'REQUEST_EVIDENCE');
assert.equal(reviewEventLog.length, 2);
assert.equal(reviewEventLog[0].queue_item_id, 'RQ-0005');
assert.equal(reviewEventLog[1].queue_item_id, 'RQ-0005');
assert.notEqual(reviewEventLog[0].review_event_id, reviewEventLog[1].review_event_id);
assert.equal(reviewEventLog[0].sequence, 1);
assert.equal(reviewEventLog[1].sequence, 2);

const latestReviewEventMap = buildLatestInjectedReviewEventMap(reviewEventLog);
assert.equal(latestReviewEventMap['RQ-0005'].action, 'REQUEST_EVIDENCE');
assert.equal(
  buildInjectedAnalysisComparisons(firstState, latestReviewEventMap).find((item) => item.queue_item_id === 'RQ-0005').difference_type,
  'UNRESOLVED',
);

const firstAppliedSeries = buildInjectionEmissionSeries(firstState, {
  [acceptedProxyEvent.queue_item_id]: acceptedProxyEvent,
});
assert.equal(firstAppliedSeries.at(-1).applied_tco2e, 794);
assert.equal(firstAppliedSeries.at(-1).changed_queue_items, 1);
assert.equal(firstAppliedSeries.at(-1).reasons.length, 1);
assert.equal(firstAppliedSeries.at(-1).reasons[0].policy, 'ACCEPT_PROXY');

const evidenceEvent = buildInjectedReviewEvent(firstState, 'RQ-0007', 'REQUEST_EVIDENCE');
assert.equal(evidenceEvent.review_status, 'NEEDS_EVIDENCE');
assert.equal(evidenceEvent.resolution_status, 'RFI_PENDING');
assert.equal(evidenceEvent.applied_policy, 'REQUEST_EVIDENCE_NO_APPLY');
const appliedResults = buildInjectedAppliedResults(firstState, {
  [acceptedProxyEvent.queue_item_id]: acceptedProxyEvent,
  [evidenceEvent.queue_item_id]: evidenceEvent,
});
assert.equal(appliedResults.length, 1);
assert.equal(appliedResults[0].applied_id, 'APP-RQ-0005');
assert.equal(appliedResults[0].queue_item_id, 'RQ-0005');
assert.equal(appliedResults[0].applied_value, '794');
assert.equal(appliedResults[0].applied_policy, 'ACCEPT_PROXY');

const reviewedComparisons = buildInjectedAnalysisComparisons(firstState, {
  [acceptedProxyEvent.queue_item_id]: acceptedProxyEvent,
  [evidenceEvent.queue_item_id]: evidenceEvent,
});
const acceptedComparison = reviewedComparisons.find((item) => item.queue_item_id === 'RQ-0005');
const evidenceComparison = reviewedComparisons.find((item) => item.queue_item_id === 'RQ-0007');
assert.equal(acceptedComparison.final_value, '794');
assert.equal(acceptedComparison.applied_policy, 'ACCEPT_PROXY');
assert.equal(acceptedComparison.review_status, 'ACCEPTED_EXCEPTION');
assert.equal(acceptedComparison.resolution_status, 'RESOLVED');
assert.equal(acceptedComparison.difference_type, 'CORRECTED_VALUE');
assert.equal(evidenceComparison.final_value, '');
assert.equal(evidenceComparison.applied_policy, 'REQUEST_EVIDENCE_NO_APPLY');
assert.equal(evidenceComparison.review_status, 'NEEDS_EVIDENCE');
assert.equal(evidenceComparison.resolution_status, 'RFI_PENDING');
assert.equal(evidenceComparison.difference_type, 'UNRESOLVED');

const evidenceOnlySeries = buildInjectionEmissionSeries(firstState, {
  [evidenceEvent.queue_item_id]: evidenceEvent,
});
assert.equal(evidenceOnlySeries.at(-1).applied_tco2e, evidenceOnlySeries.at(-1).initial_tco2e);
assert.equal(evidenceOnlySeries.at(-1).changed_queue_items, 0);

const firstSeries = buildInjectionEmissionSeries(firstState);
assert.equal(firstSeries.at(-1).month, '2026-06');
assert.equal(firstSeries.at(-1).changed_queue_items, 3);
assert.equal(firstSeries.at(-1).reasons[0].queue_item_id, 'RQ-0005');

const secondState = advanceInjectionWorkflow(firstState);
assert.equal(secondState.currentBatch.batch_id, 'IB-202607-0043');
assert.equal(secondState.currentBatch.analysis_run_id, 'AR-0003');
assert.equal(secondState.currentBatch.random_seed, 43);
const secondSeries = buildInjectionEmissionSeries(secondState);
assert.equal(secondSeries.at(-2).month, '2026-06');
assert.equal(secondSeries.at(-1).month, '2026-07');
assert.equal(secondState.appliedBatches.length, 2);
assert.equal(buildInjectionReviewQueueRows(secondState).length, 6);

const thirdState = advanceInjectionWorkflow(secondState);
assert.equal(thirdState.currentBatch.batch_id, 'IB-202608-0044');
assert.equal(thirdState.currentBatch.analysis_run_id, 'AR-0004');
assert.equal(thirdState.currentBatch.random_seed, 44);
assert.equal(thirdState.appliedBatches.length, 3);
assert.equal(buildInjectionReviewQueueRows(thirdState).length, 9);

const thirdSummary = buildInjectionWorkflowSummary(thirdState);
assert.equal(thirdSummary.injectedBatchCount, 3);
assert.equal(thirdSummary.submittedRowCount, 12);
assert.equal(thirdSummary.initialResultCount, 12);
assert.equal(thirdSummary.queueItemCount, 9);

const thirdSeries = buildInjectionEmissionSeries(thirdState);
assert.equal(thirdSeries.at(-3).month, '2026-06');
assert.equal(thirdSeries.at(-2).month, '2026-07');
assert.equal(thirdSeries.at(-1).month, '2026-08');

let variedState = INITIAL_INJECTION_WORKFLOW_STATE;
for (let index = 0; index < 8; index += 1) {
  variedState = advanceInjectionWorkflow(variedState);
}

const generatedBatches = variedState.appliedBatches.slice(2);
const generatedScenarioIds = new Set(generatedBatches.map((batch) => batch.scenario_id));
assert(generatedScenarioIds.size >= 4);

const generatedEffectTypes = new Set(
  generatedBatches.flatMap((batch) => batch.queue_rows.map((row) => row.effect_type)),
);
assert(generatedEffectTypes.has('seasonal_recovery'));
assert(generatedEffectTypes.has('production_energy_decoupling'));
assert(buildInjectedAnomalyCandidates(variedState).some((candidate) => candidate.reason_code === 'production_energy_decoupling'));

const generatedInitials = generatedBatches.map((batch) => batch.emission_point.initial_tco2e);
const generatedInitialSteps = generatedInitials
  .slice(1)
  .map((value, index) => value - generatedInitials[index]);
assert(new Set(generatedInitialSteps).size > 1);

const generatedDeltas = generatedBatches.map((batch) => batch.emission_point.delta_tco2e);
assert(generatedDeltas.some((value) => value > 0));
assert(generatedDeltas.some((value) => value < 0));

const resetState = resetInjectionWorkflow(variedState);
assert.equal(resetState.activeBatchIndex, -1);
assert.equal(resetState.currentBatch, null);
assert.equal(resetState.appliedBatches.length, 0);
assert.equal(buildInjectionReviewQueueRows(resetState).length, 0);
assert.equal(buildInjectionEmissionSeries(resetState).at(-1).month, '2026-05');

const trimmedToThree = keepLatestInjectionBatches(variedState, 3);
assert.equal(trimmedToThree.appliedBatches.length, 3);
assert.equal(trimmedToThree.appliedBatches[0].batch_id, 'IB-202611-0047');
assert.equal(trimmedToThree.currentBatch.batch_id, 'IB-202701-0049');
assert.equal(trimmedToThree.activeBatchIndex, 7);
assert.equal(buildInjectionReviewQueueRows(trimmedToThree).length, 9);
assert.equal(buildInjectionWorkflowSummary(trimmedToThree).submittedRowCount, 12);
assert.equal(buildInjectionEmissionSeries(trimmedToThree).at(-3).month, '2026-11');
assert.equal(buildInjectionEmissionSeries(trimmedToThree).at(-1).month, '2027-01');
const mixedReviewLog = [
  appendInjectedReviewEvent(variedState, [], 'RQ-0005', 'ACCEPT_PROXY')[0],
  appendInjectedReviewEvent(variedState, [], 'RQ-0023', 'CONFIRM')[0],
];
const filteredReviewLog = filterInjectedReviewEvents(trimmedToThree, mixedReviewLog);
assert.equal(filteredReviewLog.length, 1);
assert.equal(filteredReviewLog[0].queue_item_id, 'RQ-0023');

const nextAfterTrimmed = advanceInjectionWorkflow(trimmedToThree);
assert.equal(nextAfterTrimmed.currentBatch.batch_id, 'IB-202702-0050');
assert.equal(nextAfterTrimmed.appliedBatches.length, 4);

const trimmedToZero = keepLatestInjectionBatches(variedState, 0);
assert.equal(trimmedToZero.activeBatchIndex, -1);
assert.equal(trimmedToZero.currentBatch, null);
assert.equal(trimmedToZero.appliedBatches.length, 0);

console.log('injection workflow model tests passed');
