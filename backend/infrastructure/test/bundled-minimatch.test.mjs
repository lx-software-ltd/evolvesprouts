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
const TOP_LEVEL = 'node_modules/minimatch';

function readLockfile() {
  return JSON.parse(fs.readFileSync(LOCKFILE, 'utf8'));
}

function writeLockfile(lockfile) {
  fs.writeFileSync(LOCKFILE, `${JSON.stringify(lockfile, null, 2)}\n`);
}

function runPatch() {
  return spawnSync(process.execPath, [SCRIPT], {
    cwd: ROOT,
    encoding: 'utf8',
  });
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

test('a patched bundled minimatch stays put when it differs from the top-level pin', () => {
  const original = fs.readFileSync(LOCKFILE, 'utf8');
  const lockfile = JSON.parse(original);
  const topLevel = lockfile.packages?.[TOP_LEVEL]?.version;
  const bundled = lockfile.packages?.[BUNDLED]?.version;
  assert.equal(isPatched(topLevel), true);
  assert.equal(isPatched(bundled), true);

  const drifted = topLevel === '11.0.12' ? '11.0.13' : '11.0.12';
  lockfile.packages[BUNDLED].version = drifted;
  writeLockfile(lockfile);

  try {
    const result = runPatch();
    assert.equal(result.status, 0, result.stderr);
    assert.equal(readLockfile().packages[BUNDLED].version, drifted);
  } finally {
    fs.writeFileSync(LOCKFILE, original);
  }
});

test('an unpatched bundled minimatch is rewritten to the patched top-level pin', () => {
  const original = fs.readFileSync(LOCKFILE, 'utf8');
  const lockfile = JSON.parse(original);
  const topLevel = lockfile.packages?.[TOP_LEVEL]?.version;
  assert.equal(isPatched(topLevel), true);

  lockfile.packages[BUNDLED].version = '10.2.6';
  writeLockfile(lockfile);

  try {
    const result = runPatch();
    assert.equal(result.status, 0, result.stderr);
    assert.equal(readLockfile().packages[BUNDLED].version, topLevel);
  } finally {
    fs.writeFileSync(LOCKFILE, original);
  }
});
