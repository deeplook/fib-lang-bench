'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
function oracle(n){let a=0n,b=1n;for(let i=0;i<n;i++)[a,b]=[b,a+b];return a.toString();}
test('prepared standalone ABI resets, rejects insufficient space, returns raw digits',()=>{
 const m=new WebAssembly.Module(fs.readFileSync(path.join(root,'bin','fib.wasm')));
 assert.deepEqual(WebAssembly.Module.imports(m),[]);
 const e=new WebAssembly.Instance(m).exports;
 assert.equal(typeof e.prepare,'function');
 assert.equal(e.prepare(32),0);
 for(const n of [0,1,2,100,7]){assert.equal(e.reset(),0);assert.equal(e.run(BigInt(n)),0);const raw=new Uint8Array(e.memory.buffer,e.digits_ptr(),e.digits_len());assert.equal(Array.from(raw).reverse().join(''),oracle(n));}
 assert.equal(e.reset(),0);assert.notEqual(e.run(1000n),0);
 assert.equal(e.digits_len(),0);
 assert.notEqual(e.prepare(31),0);
});
test('real workers validate all iterations, report elapsed ns and reject bad inputs',()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'fib-lang-bench-rust-wasm-'));
 try{for(const n of [0,1,2,1000,10000,50000]){
  const file=path.join(dir,'oracle');fs.writeFileSync(file,oracle(n));let capacity=32;while(capacity<=oracle(n+1).length)capacity*=2;
  for(const cmd of [[path.join(root,'bin/arithmetic/rust')],[process.execPath,path.join(root,'bench/arithmetic/wasm_worker.js')]]){
   const run=(args)=>spawnSync(cmd[0],[...cmd.slice(1),...args],{encoding:'utf8'});
   const args=[String(n),String(capacity),'2','1',file];const p=run(args);assert.equal(p.status,0,p.stderr);const report=JSON.parse(p.stdout);assert.equal(report.result,oracle(n));assert.equal(report.capacity,capacity);assert.equal(report.verified_iterations,3);assert.equal(report.buffer_growths,0);   assert.equal(report.samples_ns.length,2);assert.ok(report.samples_ns.every(v=>Number.isSafeInteger(v)&&v>=0));assert.match(report.clock,/Instant|hrtime/);
   fs.writeFileSync(file,'999');const bad=run(args);assert.notEqual(bad.status,0);assert.equal(bad.stdout,'');fs.writeFileSync(file,oracle(n));
   for(const invalid of [[String(n),'31','1','0',file],[String(n),String(capacity),'0','0',file],['-1',String(capacity),'1','0',file]]){const bad=run(invalid);assert.notEqual(bad.status,0);assert.equal(bad.stdout,'');}
   if(n>=1000){const bad=run([String(n),'32','1','0',file]);assert.notEqual(bad.status,0);assert.equal(bad.stdout,'');}
  }
 }}finally{fs.rmSync(dir,{recursive:true,force:true});}
});
