'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const host = require('../src/wasm/fib_wasm.js');
const wasmPath = path.join(__dirname, '..', 'bin', 'fib.wasm');
function oracle(n) {
  let a = 0n, b = 1n;
  for (let i = 0; i < n; i++) [a, b] = [b, a + b];
  return `${a}\n`;
}
function invoke(args, options = {}) {
  const out = ['', '', ''];
  const writer = (fd, bytes, offset, length) => {
    out[fd] += Buffer.from(bytes.subarray(offset, offset + length)).toString();
    return length;
  };
  return { status: host.main(args, { writer, ...options }), out };
}
test('standalone ABI, exact arithmetic, repeated calls and memory growth', () => {
  const module = new WebAssembly.Module(fs.readFileSync(wasmPath));
  assert.deepEqual(WebAssembly.Module.imports(module), []);
  const names = WebAssembly.Module.exports(module).map(e => e.name);
  for (const name of ['memory', 'fibonacci', 'result_ptr', 'result_len']) assert.ok(names.includes(name));
  const adapter = host.loadModule(wasmPath);
  const originalMemory = adapter.exports.memory.buffer;
  let retained;
  for (const n of [0, 1, 2, 7, 100, 200, 1000, 50000, 0, 100]) {
    const result = adapter.fibonacci(BigInt(n));
    assert.equal(Buffer.from(result).toString(), oracle(n));
    if (n === 50000) retained = result;
  }
  assert.notEqual(adapter.exports.memory.buffer, originalMemory);
  assert.equal(Buffer.from(retained).toString(), oracle(50000));
});
test('CLI contract and real subprocess output', () => {
  for (const args of [[], ['1', '2']]) assert.deepEqual(invoke(args), { status: 1, out: ['', '', 'Usage: fib INTEGER (non-negative)\n'] });
  for (const input of ['', '-1', '+1', '1.0', ' 1', '１']) {
    assert.equal(invoke([input]).out[2], 'error: expected a non-negative integer\n');
  }
  assert.equal(invoke(['18446744073709551616']).out[2], 'error: integer index is too large\n');
  assert.equal(invoke(['0007']).out[1], '13\n');
  const run = spawnSync(process.execPath, [path.join(__dirname, '..', 'src', 'wasm', 'fib_wasm.js'), '50000'], { encoding: 'utf8' });
  assert.equal(run.status, 0);
  assert.equal(run.stderr, '');
  assert.equal(run.stdout, oracle(50000));
});
test('environment selects module without changing CLI arguments', () => {
  const cli = path.join(__dirname, '..', 'src', 'wasm', 'fib_wasm.js');
  const missing = spawnSync(process.execPath, [cli, '7'], {
    encoding: 'utf8', env: { ...process.env, FIB_WASM_MODULE: `${wasmPath}.missing` }
  });
  assert.equal(missing.status, 1);
  assert.equal(missing.stdout, '');
  assert.equal(missing.stderr, 'error: could not load WebAssembly module\n');
  const valid = spawnSync(process.execPath, [cli, '7'], {
    encoding: 'utf8', env: { ...process.env, FIB_WASM_MODULE: wasmPath }
  });
  assert.equal(valid.status, 0);
  assert.equal(valid.stdout, '13\n');
});
test('full uint64 parser reaches adapter without truncation', () => {
  for (const text of ['9223372036854775808', '18446744073709551615']) {
    let received;
    const result = invoke([text], { load: () => ({ fibonacci(n) { received = n; return Buffer.from('ok\n'); } }) });
    assert.equal(received, BigInt(text));
    assert.equal(result.status, 0);
  }
});
test('load, allocation status, traps and output errors remain distinct', () => {
  assert.throws(() => host.loadModule(__filename));
  assert.throws(() => host.loadModule(`${wasmPath}.missing`));
  assert.equal(invoke(['7'], { load() { throw new Error('bad module'); } }).out[2], 'error: could not load WebAssembly module\n');
  assert.equal(invoke(['7'], { load: () => ({ fibonacci() { throw new WebAssembly.RuntimeError('unreachable'); } }) }).out[2], 'error: WebAssembly execution failed\n');
  assert.throws(() => host.readResult({ fibonacci: () => 1 }, 7n), /could not allocate memory/);
  assert.throws(() => host.readResult({ fibonacci: () => 9 }, 7n), /WebAssembly execution failed/);
  assert.throws(() => host.readResult({ fibonacci() { throw new RangeError('trap'); } }, 7n), /trap/);
  assert.equal(invoke(['7'], { load: () => ({ fibonacci() { throw Object.assign(new Error('allocation'), { allocationFailure: true }); } }) }).out[2], 'error: could not allocate memory\n');
  let stderr = '';
  const status = host.main(['7'], { writer(fd, data, offset, length) {
    if (fd === 1) throw new Error('broken pipe');
    stderr += Buffer.from(data.subarray(offset, offset + length)).toString(); return length;
  } });
  assert.equal(status, 1);
  assert.equal(stderr, 'error: could not write output\n');
});
test('short writes and interrupted writes use shared writer contract', () => {
  let output = '', interrupted = false;
  assert.equal(host.main(['100'], { writer(fd, data, offset) {
    if (!interrupted) { interrupted = true; throw Object.assign(new Error(), { code: 'EINTR' }); }
    output += String.fromCharCode(data[offset]); return 1;
  } }), 0);
  assert.equal(output, oracle(100));
});
