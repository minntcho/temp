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
  'auth',
  'authModel.ts',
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
  atob: (value) => Buffer.from(value, 'base64').toString('binary'),
};
vm.runInNewContext(transpiled.outputText, context, { filename: sourcePath });

const {
  decodeAuthToken,
  normalizeRuntimePrincipal,
  resolveRootRedirect,
  resolveDashboardRedirect,
  userHasCapability,
} = moduleRef.exports;

function buildToken(payload) {
  const encodedPayload = Buffer.from(JSON.stringify(payload), 'utf8')
    .toString('base64')
    .replace(/=/g, '')
    .replace(/\+/g, '-')
    .replace(/\//g, '_');
  return `ignored.${encodedPayload}.ignored`;
}

const tokenPrincipal = decodeAuthToken(buildToken({
  sub: 'admin@lges.com',
  company_id: 1,
  principal_version: 1,
}));
assert.equal(tokenPrincipal.email, 'admin@lges.com');
assert.equal(decodeAuthToken('not-a-token'), null);
assert.equal(decodeAuthToken(buildToken({ sub: 'admin@lges.com', tier_level: 0, company_id: 1 })), null);

const user = normalizeRuntimePrincipal({
  user: { user_id: 7, email: 'admin@lges.com' },
  company: { company_id: 1, name: 'LG Energy Solution' },
  supply_chain_tier: 0,
  roles: ['buyer_admin'],
  capabilities: ['governance.submission.approve', 'pcf.dashboard.read'],
});

assert.equal(user.user_id, 7);
assert.equal(user.email, 'admin@lges.com');
assert.equal(user.tier_level, 0);
assert.equal(user.company_id, 1);
assert.equal(user.company_name, 'LG Energy Solution');
assert.deepEqual([...user.roles], ['buyer_admin']);
assert.deepEqual([...user.capabilities], ['governance.submission.approve', 'pcf.dashboard.read']);
assert.equal(userHasCapability(user, 'governance.submission.approve'), true);
assert.equal(userHasCapability(user, 'pcf_submission.submit'), false);
assert.equal(normalizeRuntimePrincipal({ user: { email: 'broken' }, capabilities: [] }), null);

assert.equal(resolveRootRedirect(null, false), null);
assert.equal(resolveRootRedirect(null, true), '/login');
assert.equal(resolveRootRedirect(user, true), '/dashboard');

assert.equal(resolveDashboardRedirect({ user: null, isReady: false, inspectionMode: false }), null);
assert.equal(resolveDashboardRedirect({ user: null, isReady: true, inspectionMode: false }), '/login');
assert.equal(resolveDashboardRedirect({ user: null, isReady: true, inspectionMode: true }), null);
assert.equal(resolveDashboardRedirect({ user, isReady: true, inspectionMode: false }), null);

console.log('auth model tests passed');
