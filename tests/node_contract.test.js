'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { parseIndex, fibonacci, writeAll, main } = require('../src/js/fib.js');

test('parses the full unsigned index range exactly', () => {
  assert.equal(parseIndex('18446744073709551615'), 18446744073709551615n);
  assert.equal(parseIndex('000100'), 100n);
  assert.throws(() => parseIndex('18446744073709551616'), /integer index is too large/);
  for (const input of ['', '-1', '+1', '1 ', '１', '1\n']) {
    assert.throws(() => parseIndex(input), /expected a non-negative integer/);
  }
});

test('digit buffers match an independent BigInt reference through growth boundaries', () => {
  // BigInt is only the oracle here, not the production result representation.
  let a = 0n, b = 1n;
  for (let n = 0n; n <= 1100n; n++) {
    assert.equal(Buffer.from(fibonacci(n)).toString('ascii'), `${a}\n`);
    [a, b] = [b, a + b];
  }
});

test('writes all bytes across partial writes and EINTR', () => {
  const output = [];
  let calls = 0;
  const expected = fibonacci(1000n);
  writeAll(1, expected, (fd, data, offset, length) => {
    if (++calls % 5 === 1) throw Object.assign(new Error('interrupted'), { code: 'EINTR' });
    const count = Math.min(length, 7);
    output.push(...data.subarray(offset, offset + count));
    return count;
  });
  assert.deepEqual(Uint8Array.from(output), expected);
});

test('rejects zero-length and impossible write counts and propagates errors', () => {
  for (const count of [0, -1, 50, NaN, 0.5]) {
    assert.throws(() => writeAll(1, Buffer.from('123\n'), () => count), /could not write output/);
  }
  const failure = Object.assign(new Error('bad descriptor'), { code: 'EBADF' });
  assert.throws(() => writeAll(1, Buffer.from('123\n'), () => { throw failure; }), failure);
});

test('reports recoverable buffer size errors', () => {
  const messages = [];
  const status = main(['100'], {
    compute() { throw new RangeError('invalid typed array length'); },
    writer(fd, data, offset, length) {
      messages.push([fd, Buffer.from(data.subarray(offset, offset + length)).toString()]);
      return length;
    },
  });
  assert.equal(status, 1);
  assert.deepEqual(messages, [[2, 'error: could not allocate memory\n']]);
});
