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
  'emissionComparisonModel.ts',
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
  DEMO_EMISSION_COMPARISON_SERIES,
  buildEmissionComparisonSummary,
  buildEmissionDeltaReasons,
  formatSignedTco2e,
} = moduleRef.exports;

assert.equal(DEMO_EMISSION_COMPARISON_SERIES.length, 6);

const summary = buildEmissionComparisonSummary(DEMO_EMISSION_COMPARISON_SERIES);
assert.equal(summary.latestMonth, '2026-06');
assert.equal(summary.latestInitial, 620);
assert.equal(summary.latestApplied, 598);
assert.equal(summary.latestDelta, -22);
assert.equal(summary.totalAbsDelta, 86);
assert.equal(summary.changedQueueItemCount, 8);

const reasons = buildEmissionDeltaReasons(DEMO_EMISSION_COMPARISON_SERIES);
assert.equal(reasons.length, 3);
assert.equal(reasons[0].queue_item_id, 'RQ-0004');
assert.equal(reasons[0].month, '2026-05');
assert.equal(reasons[0].delta_tco2e, -28);
assert.equal(formatSignedTco2e(-28), '-28 tCO2e');
assert.equal(formatSignedTco2e(14), '+14 tCO2e');
assert.equal(formatSignedTco2e(0), '0 tCO2e');

console.log('emission comparison model tests passed');
