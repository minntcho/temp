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
  'anomalyReviewModel.ts',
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
  DEMO_ANOMALY_CANDIDATES,
  autoStatusLabel,
  buildAnomalyQueueSummary,
  formatAnomalyScore,
  reasonCodeLabel,
  resolveAnomalyCandidates,
} = moduleRef.exports;

assert.equal(DEMO_ANOMALY_CANDIDATES.length, 3);

const apiCandidate = {
  candidate_id: 'AC-7777',
  company_id: 'C-777',
  site_id: 'SITE-777',
  line_id: 'LINE-777',
  meter_id: 'MTR-777',
  product_id: 'PRD-777',
  activity_type: 'electricity',
  period_start: '2026-05',
  period_end: '2026-05',
  metric: 'electricity_intensity',
  auto_status: 'AUTO_SUSPECTED',
  score: '0.88',
  severity: 'HIGH',
  reason_code: 'intensity_spike',
  baseline_value: '2.4',
  observed_value: '3.9',
  delta_pct: '62.5',
  baseline_window_start: '2024-01',
  baseline_window_end: '2026-04',
  created_at: '2026-05-29T10:00:00',
};

const resolvedApi = resolveAnomalyCandidates({
  apiItems: [apiCandidate],
  isError: false,
  showInspectionData: true,
});
assert.equal(resolvedApi.source, 'api');
assert.equal(resolvedApi.items.length, 1);
assert.equal(resolvedApi.items[0].candidate_id, 'AC-7777');

const resolvedDemo = resolveAnomalyCandidates({
  apiItems: undefined,
  isError: true,
  showInspectionData: false,
});
assert.equal(resolvedDemo.source, 'demo');
assert.equal(resolvedDemo.items.length, DEMO_ANOMALY_CANDIDATES.length);

const summary = buildAnomalyQueueSummary(DEMO_ANOMALY_CANDIDATES);
assert.equal(summary.total, 3);
assert.equal(summary.suspected, 2);
assert.equal(summary.blocked, 1);
assert.equal(summary.highSeverity, 2);
assert.equal(summary.needsEvidence, 1);

assert.equal(autoStatusLabel('AUTO_SUSPECTED'), '검토 필요');
assert.equal(autoStatusLabel('AUTO_BLOCKED'), '계산 차단');
assert.equal(reasonCodeLabel('gradual_drift'), '점진 드리프트');
assert.equal(formatAnomalyScore('0.91'), '91%');

console.log('anomaly review model tests passed');
