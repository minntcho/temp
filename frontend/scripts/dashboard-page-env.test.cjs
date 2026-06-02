const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const pagePath = path.join(__dirname, '..', 'src', 'app', 'dashboard', 'page.tsx');
const pageSource = fs.readFileSync(pagePath, 'utf8');

assert.doesNotMatch(
  pageSource,
  /isDashboardInspectionModeEnabled\(\s*\)/,
  'Dashboard page must not rely on a runtime process.env object in the browser bundle.',
);
assert.match(
  pageSource,
  /NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE:\s*process\.env\.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE/,
  'Dashboard page must directly reference the public env key so Next.js can inline it.',
);

console.log('dashboard page env tests passed');
