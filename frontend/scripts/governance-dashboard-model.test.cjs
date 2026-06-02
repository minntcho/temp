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
  'governanceDashboardModel.ts',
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

const { resolveVisibleGovernanceSubmissions } = moduleRef.exports;

const apiRows = [{ sub_id: 1, workflow_status: 'SUBMITTED' }];
const demoSubmissions = [{ __demo: true, sub_id: 9001, workflow_status: 'SUBMITTED' }];

const liveEmpty = resolveVisibleGovernanceSubmissions({
  submissions: [],
  demoSubmissions,
  showInspectionData: false,
});
assert.equal(liveEmpty.visibleSubmissions.length, 0);
assert.equal(liveEmpty.source, 'empty');
assert.equal(liveEmpty.isUsingDemoRows, false);

const liveMissing = resolveVisibleGovernanceSubmissions({
  submissions: undefined,
  demoSubmissions,
  showInspectionData: false,
});
assert.equal(liveMissing.visibleSubmissions.length, 0);
assert.equal(liveMissing.source, 'empty');
assert.equal(liveMissing.isUsingDemoRows, false);

const liveApi = resolveVisibleGovernanceSubmissions({
  submissions: apiRows,
  demoSubmissions,
  showInspectionData: false,
});
assert.equal(liveApi.visibleSubmissions.length, 1);
assert.equal(liveApi.visibleSubmissions[0].sub_id, 1);
assert.equal(liveApi.source, 'api');
assert.equal(liveApi.isUsingDemoRows, false);

const inspection = resolveVisibleGovernanceSubmissions({
  submissions: apiRows,
  demoSubmissions,
  showInspectionData: true,
});
assert.equal(inspection.visibleSubmissions.length, 2);
assert.equal(inspection.visibleSubmissions[0].sub_id, 1);
assert.equal(inspection.visibleSubmissions[1].sub_id, 9001);
assert.equal(inspection.source, 'inspection');
assert.equal(inspection.isUsingDemoRows, true);

console.log('governance dashboard model tests passed');
