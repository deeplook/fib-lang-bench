#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { parseIndex, writeAll } = require('../js/fib.js');
const MEMORY_ERROR = 'error: could not allocate memory';
const EXECUTION_ERROR = 'error: WebAssembly execution failed';

function readResult(exports, index) {
  const status = exports.fibonacci(index);
  if (status === 1) throw Object.assign(new Error(MEMORY_ERROR), { allocationFailure: true });
  if (status !== 0) throw new Error(EXECUTION_ERROR);
  const pointer = exports.result_ptr() >>> 0;
  const length = exports.result_len() >>> 0;
  // Re-read memory after computation, which can grow it. Copy so callers retain
  // stable bytes even after the module replaces its owned output on another call.
  return new Uint8Array(exports.memory.buffer, pointer, length).slice();
}

function loadModule(filename = process.env.FIB_WASM_MODULE || path.join(__dirname, '..', '..', 'bin', 'fib.wasm')) {
  const module = new WebAssembly.Module(fs.readFileSync(filename));
  if (WebAssembly.Module.imports(module).length !== 0) throw new Error('module must be standalone');
  const { exports } = new WebAssembly.Instance(module, {});
  if (!(exports.memory instanceof WebAssembly.Memory) ||
      ['fibonacci', 'result_ptr', 'result_len'].some(name => typeof exports[name] !== 'function')) {
    throw new Error('invalid Fibonacci ABI');
  }
  return { exports, fibonacci: index => readResult(exports, index) };
}

function main(args = process.argv.slice(2), options = {}) {
  const { writer = fs.writeSync, load = loadModule } = options;
  let diagnostic, index;
  if (args.length !== 1) diagnostic = 'Usage: fib INTEGER (non-negative)';
  else {
    try { index = parseIndex(args[0]); }
    catch (error) { diagnostic = error.message; }
  }
  if (!diagnostic) {
    let adapter;
    try { adapter = load(); }
    catch (_) { diagnostic = 'error: could not load WebAssembly module'; }
    if (!diagnostic) {
      let output;
      try { output = adapter.fibonacci(index); }
      catch (error) {
        diagnostic = error.allocationFailure === true ? MEMORY_ERROR : EXECUTION_ERROR;
      }
      if (!diagnostic) {
        try { writeAll(1, output, writer); return 0; }
        catch (_) { diagnostic = 'error: could not write output'; }
      }
    }
  }
  try { writeAll(2, Buffer.from(`${diagnostic}\n`, 'ascii'), writer); }
  catch (_) { /* Preserve failure status even when stderr fails. */ }
  return 1;
}

module.exports = { main, loadModule, readResult };
if (require.main === module) process.exitCode = main();
