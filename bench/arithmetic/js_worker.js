#!/usr/bin/env node
'use strict';
// Arithmetic-only worker using fib.js's production digit kernel.
const fs = require('node:fs');
const path = require('node:path');
const { DigitFibonacci } = require(path.join(__dirname, '..', '..', 'src', 'js', 'fib.js'));

function run(n, capacity, runs, warmups, oraclePath) {
  if (!Number.isSafeInteger(n) || n < 0 || !Number.isSafeInteger(capacity) || capacity < 32 ||
      (capacity & (capacity - 1)) !== 0 || !Number.isInteger(runs) || runs <= 0 ||
      !Number.isInteger(warmups) || warmups < 0) throw new Error('invalid parameters');
  const expected = fs.readFileSync(oraclePath);
  if (expected.length === 0 || [...expected].some(byte => byte < 48 || byte > 57)) throw new Error('invalid oracle');
  const state = new DigitFibonacci(capacity, false);
  const samples = [];
  let verified = 0;
  let result;
  for (const measured of [...Array(warmups).fill(false), ...Array(runs).fill(true)]) {
    state.reset();
    const start = process.hrtime.bigint();
    for (let i = 0; i < n; i++) state.step();
    const elapsed = Number(process.hrtime.bigint() - start);
    result = Buffer.from(state.result()).toString('ascii');
    if (!Buffer.from(result, 'ascii').equals(expected)) throw new Error('oracle mismatch');
    verified++;
    if (measured) samples.push(elapsed);
  }
  return { samples_ns: samples, result, capacity, verified_iterations: verified,
    buffer_growths: 0, clock: 'process.hrtime.bigint' };
}

try {
  if (process.argv.length !== 7) throw new Error('expected INDEX CAPACITY MEASURED_RUNS WARMUPS ORACLE_FILE');
  const [n, capacity, runs, warmups] = process.argv.slice(2, 6).map(Number);
  const report = run(n, capacity, runs, warmups, process.argv[6]);
  process.stdout.write(JSON.stringify(report) + '\n');
} catch (error) {
  process.stderr.write(`error: ${error.message}\n`);
  process.exitCode = 1;
}
