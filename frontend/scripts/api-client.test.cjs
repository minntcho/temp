const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const sourcePath = path.join(__dirname, '..', 'src', 'lib', 'api.ts');
const source = fs.readFileSync(sourcePath, 'utf8');
const transpiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2020,
    esModuleInterop: true,
  },
});

let token = null;
let removedKey = null;
const moduleRef = { exports: {} };
const context = {
  exports: moduleRef.exports,
  module: moduleRef,
  require,
  console,
  process,
  window: {
    location: {
      href: '/dashboard',
    },
  },
  localStorage: {
    getItem: () => token,
    removeItem: (key) => {
      removedKey = key;
      token = null;
    },
  },
};
vm.runInNewContext(transpiled.outputText, context, { filename: sourcePath });

const apiClient = moduleRef.exports.default;
const rejected = apiClient.interceptors.response.handlers[0].rejected;

async function catchRejected(error) {
  try {
    await rejected(error);
  } catch (caught) {
    return caught;
  }
  throw new Error('expected interceptor to reject the response error');
}

(async () => {
  token = null;
  removedKey = null;
  context.window.location.href = '/dashboard';

  await catchRejected({ response: { status: 401 } });
  assert.equal(context.window.location.href, '/dashboard');
  assert.equal(removedKey, null);

  token = 'expired-token';
  removedKey = null;
  context.window.location.href = '/dashboard';

  await catchRejected({ response: { status: 401 } });
  assert.equal(removedKey, 'access_token');
  assert.equal(context.window.location.href, '/login');

  console.log('api client tests passed');
})();
