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

const { decodeAuthToken, resolveRootRedirect, resolveDashboardRedirect } = moduleRef.exports;

function buildToken(payload) {
  const encodedPayload = Buffer.from(JSON.stringify(payload), 'utf8')
    .toString('base64')
    .replace(/=/g, '')
    .replace(/\+/g, '-')
    .replace(/\//g, '_');
  return `ignored.${encodedPayload}.ignored`;
}

const user = { email: 'admin@lges.com', tier_level: 0, company_id: 1 };
const decodedUser = decodeAuthToken(buildToken({ sub: 'admin@lges.com', tier_level: 0, company_id: 1 }));

assert.equal(decodedUser.email, user.email);
assert.equal(decodedUser.tier_level, user.tier_level);
assert.equal(decodedUser.company_id, user.company_id);
assert.equal(decodeAuthToken('not-a-token'), null);
assert.equal(decodeAuthToken(buildToken({ sub: 'admin@lges.com', tier_level: '0', company_id: 1 })), null);

assert.equal(resolveRootRedirect(null, false), null);
assert.equal(resolveRootRedirect(null, true), '/login');
assert.equal(resolveRootRedirect(user, true), '/dashboard');

assert.equal(resolveDashboardRedirect({ user: null, isReady: false, inspectionMode: false }), null);
assert.equal(resolveDashboardRedirect({ user: null, isReady: true, inspectionMode: false }), '/login');
assert.equal(resolveDashboardRedirect({ user: null, isReady: true, inspectionMode: true }), null);
assert.equal(resolveDashboardRedirect({ user, isReady: true, inspectionMode: false }), null);

console.log('auth model tests passed');
