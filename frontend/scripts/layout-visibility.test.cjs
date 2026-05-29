const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const layoutPath = path.join(__dirname, '..', 'src', 'app', 'layout.tsx');
const layoutSource = fs.readFileSync(layoutPath, 'utf8');

assert.doesNotMatch(
  layoutSource,
  /initial=\{\{\s*opacity:\s*0/,
  'Root layout must not start the whole app at opacity 0.',
);
assert.doesNotMatch(
  layoutSource,
  /exit=\{\{\s*opacity:\s*0/,
  'Root layout must not hide the whole app during route transitions.',
);

console.log('layout visibility tests passed');
