import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const LOCKFILE = path.join(ROOT, 'package-lock.json');
const SCRIPT = path.join(ROOT, 'scripts', 'patch-bundled-aws-cdk-lib-deps.js');
const BUNDLED = 'node_modules/aws-cdk-lib/node_modules/minimatch';

function bundledVersion() {
  const lockfile = JSON.parse(fs.readFileSync(LOCKFILE, 'utf8'));
  return lockfile.packages?.[BUNDLED]?.version;
}

function isPatched(version) {
  const [major, minor, patch] = String(version)
    .split('.')
    .map((part) => Number(part));
  if (![major, minor, patch].every(Number.isInteger)) {
    return false;
  }
  if (major > 11) {
    return true;
  }
  if (major < 11) {
    return false;
  }
  return minor > 0 || patch >= 1;
}

test('bundled aws-cdk-lib minimatch stays patched without rewriting a patched lockfile', () => {
  const before = bundledVersion();
  assert.equal(isPatched(before), true);

  const result = spawnSync(process.execPath, [SCRIPT], {
    cwd: ROOT,
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(bundledVersion(), before);
});
