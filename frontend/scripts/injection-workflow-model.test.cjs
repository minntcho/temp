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
  buildInjectionEmissionSeries,
  buildInjectionReviewQueueRows,
  buildInjectionWorkflowSummary,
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

const nextAfterTrimmed = advanceInjectionWorkflow(trimmedToThree);
assert.equal(nextAfterTrimmed.currentBatch.batch_id, 'IB-202702-0050');
assert.equal(nextAfterTrimmed.appliedBatches.length, 4);

const trimmedToZero = keepLatestInjectionBatches(variedState, 0);
assert.equal(trimmedToZero.activeBatchIndex, -1);
assert.equal(trimmedToZero.currentBatch, null);
assert.equal(trimmedToZero.appliedBatches.length, 0);

console.log('injection workflow model tests passed');
