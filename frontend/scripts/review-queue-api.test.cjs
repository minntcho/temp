const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const sourcePath = path.join(
  __dirname,
  '..',
  'src',
  'components',
  'dashboard',
  'reviewQueueApi.ts',
);

const source = fs.readFileSync(sourcePath, 'utf8');

assert.match(source, /apiClient\.get<ReviewQueueReadViewResponse>\('\/api\/governance\/review-queue'\)/);
assert.doesNotMatch(source, /\/api\/governance\/review-queue-v2/);
assert.doesNotMatch(source, /fetchLegacyReviewQueueViewItems/);
assert.match(source, /toReviewQueueViewItemFromReadView/);

console.log('review queue api tests passed');
