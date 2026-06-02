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
  'dashboardMode.ts',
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
  process: { env: {} },
};
vm.runInNewContext(transpiled.outputText, context, { filename: sourcePath });

const { isDashboardInspectionModeEnabled } = moduleRef.exports;

assert.equal(isDashboardInspectionModeEnabled({}), false);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'true' }), true);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: '1' }), true);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'yes' }), true);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'false' }), false);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: '0' }), false);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'unexpected' }), false);

console.log('dashboard mode tests passed');
