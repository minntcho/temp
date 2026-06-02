const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const frontendRoot = path.join(__dirname, '..');

const requiredFiles = [
  'src/app/console/layout.tsx',
  'src/app/console/dashboard/page.tsx',
  'src/app/console/approvals/page.tsx',
  'src/app/console/ai-rfi/page.tsx',
  'src/app/console/audit/page.tsx',
  'src/app/console/ledger/page.tsx',
  'src/app/console/supply-chain/page.tsx',
  'src/app/console/compliance/page.tsx',
  'src/components/layout/Sidebar.tsx',
];

for (const relativePath of requiredFiles) {
  assert.ok(
    fs.existsSync(path.join(frontendRoot, relativePath)),
    `Expected rough console shell file to exist: ${relativePath}`,
  );
}

const sidebarSource = fs.readFileSync(
  path.join(frontendRoot, 'src', 'components', 'layout', 'Sidebar.tsx'),
  'utf8',
);

for (const route of [
  '/console/dashboard',
  '/console/approvals',
  '/console/ai-rfi',
  '/console/supply-chain',
  '/console/ledger',
  '/console/compliance',
  '/console/settings',
]) {
  assert.ok(sidebarSource.includes(`path: '${route}'`), `Sidebar must link to ${route}`);
}

assert.doesNotMatch(
  sidebarSource,
  /path: '\/(dashboard|approvals|ai-rfi|supply-chain|audit|compliance|settings)'/,
  'Rough console sidebar must not claim top-level app routes.',
);

console.log('console shell tests passed');
