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
  DEMO_REVIEW_ITEMS,
  buildMockAgentDraft,
  buildTransformationRows,
  getReviewItemKey,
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

console.log('review queue model tests passed');
