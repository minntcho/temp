const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const composePath = path.join(__dirname, '..', '..', 'docker-compose.yml');
const composeSource = fs.readFileSync(composePath, 'utf8');

const frontendBlockMatch = composeSource.match(
  /\r?\n  frontend:\r?\n(?<block>[\s\S]*?)(?=\r?\n  [a-zA-Z0-9_-]+:|\r?\nvolumes:|\r?\nnetworks:|$)/,
);

assert.ok(frontendBlockMatch, 'docker-compose.yml must define a frontend service block.');

const frontendBlock = frontendBlockMatch.groups.block;
const expectedArg =
  'NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=${NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE:-false}';

assert.match(
  frontendBlock,
  /build:\s*\r?\n\s+context:\s+\.\/frontend\s*\r?\n\s+args:/,
  'The frontend service must keep explicit build args under its ./frontend build context.',
);
assert.ok(
  frontendBlock.includes(expectedArg),
  'The frontend compose build args must pass dashboard inspection mode with a false default.',
);

const dockerfilePath = path.join(__dirname, '..', 'Dockerfile');
const dockerfileSource = fs.readFileSync(dockerfilePath, 'utf8');

assert.match(
  dockerfileSource,
  /ARG\s+NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=false/,
  'The frontend Dockerfile must accept dashboard inspection mode as a build arg with a false default.',
);
assert.match(
  dockerfileSource,
  /ENV\s+NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=\$\{NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE\}/,
  'The frontend Dockerfile must expose dashboard inspection mode to the Next.js build environment.',
);

console.log('compose inspection build arg tests passed');
