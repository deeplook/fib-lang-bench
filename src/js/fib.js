#!/usr/bin/env node
'use strict';
// Same iterative little-endian decimal algorithm as the native counterparts.
// BigInt is used ONLY for the uint64 index, never for the Fibonacci values.
const fs = require('node:fs');
const MAX_INDEX = 18446744073709551615n;

function parseIndex(text) {
  if (text.length === 0) throw new Error('error: expected a non-negative integer');
  let n = 0n;
  for (let i = 0; i < text.length; i++) {
    const digit = text.charCodeAt(i) - 48;
    if (digit < 0 || digit > 9) throw new Error('error: expected a non-negative integer');
    if (n > MAX_INDEX / 10n || (n === MAX_INDEX / 10n && digit > Number(MAX_INDEX % 10n))) {
      throw new Error('error: integer index is too large');
    }
    n = n * 10n + BigInt(digit);
  }
  return n;
}

function fibonacci(n) {
  const state = new DigitFibonacci(32);
  for (; n > 0n; n--) state.step();
  return state.result(true);
}

// Reusable production kernel; workers can reset and time step() independently.
class DigitFibonacci {
  constructor(capacity, grow = true) {
    this.capacity = capacity; this.grow = grow;
    this.a = new Uint8Array(capacity); this.b = new Uint8Array(capacity);
    this.total = new Uint8Array(capacity); this.reset();
  }
  reset() {
    this.a.fill(0); this.b.fill(0); this.total.fill(0);
    this.a[0] = 0; this.b[0] = 1; this.aLength = 1; this.bLength = 1;
  }
  step() {
    let length = Math.max(this.aLength, this.bLength);
    if (length >= this.capacity) {
      if (!this.grow) throw new RangeError('insufficient digit buffer capacity');
      const capacity = this.capacity * 2;
      const a = new Uint8Array(capacity), b = new Uint8Array(capacity);
      const total = new Uint8Array(capacity);
      a.set(this.a.subarray(0, this.aLength)); b.set(this.b.subarray(0, this.bLength));
      this.a = a; this.b = b; this.total = total; this.capacity = capacity;
    }
    // Locals instead of this.* per digit, and the carry computed as a number
    // like C's `carry = value >= 10` instead of an if/else: same work per
    // digit, about 3x faster in V8 (the if/else became an often-mispredicted
    // branch). See docs/TUNING.md.
    const a = this.a, b = this.b, total = this.total;
    const aLength = this.aLength, bLength = this.bLength;
    let carry = 0;
    for (let i = 0; i < length; i++) {
      let value = carry;
      if (i < aLength) value += a[i];
      if (i < bLength) value += b[i];
      carry = (value >= 10) | 0;
      total[i] = value - 10 * carry;
    }
    if (carry) total[length++] = carry;
    const oldA = this.a; this.a = this.b; this.b = this.total; this.total = oldA;
    this.aLength = this.bLength; this.bLength = length;
  }
  result(newline = false) {
    const output = new Uint8Array(this.aLength + Number(newline));
    for (let i = 0; i < this.aLength; i++) output[i] = this.a[this.aLength - i - 1] + 48;
    if (newline) output[this.aLength] = 10;
    return output;
  }
}

function writeAll(fd, data, writer = fs.writeSync) {
  let offset = 0;
  while (offset < data.length) {
    let count;
    try { count = writer(fd, data, offset, data.length - offset); }
    catch (error) { if (error.code === 'EINTR') continue; throw error; }
    if (!Number.isInteger(count) || count <= 0 || count > data.length - offset) {
      throw new Error('error: could not write output');
    }
    offset += count;
  }
}

function main(args = process.argv.slice(2), { compute = fibonacci, writer = fs.writeSync } = {}) {
  let diagnostic;
  if (args.length !== 1) diagnostic = 'Usage: fib INTEGER (non-negative)';
  else {
    let index;
    try { index = parseIndex(args[0]); }
    catch (error) { diagnostic = error.message; }
    if (!diagnostic) {
      let output;
      try { output = compute(index); }
      catch (error) {
        if (!(error instanceof RangeError)) throw error;
        diagnostic = 'error: could not allocate memory';
      }
      if (!diagnostic) {
        try { writeAll(1, output, writer); return 0; }
        catch (_) { diagnostic = 'error: could not write output'; }
      }
    }
  }
  try { writeAll(2, Buffer.from(`${diagnostic}\n`, 'ascii'), writer); }
  catch (_) { /* A failed stderr must not replace the intended exit status. */ }
  return 1;
}

module.exports = { parseIndex, fibonacci, DigitFibonacci, writeAll, main };
if (require.main === module) process.exitCode = main();
