'use strict';
const fs=require('node:fs');
const [indexS,capacityS,runsS,warmS,oracleFile,...extra]=process.argv.slice(2);
function fail(){process.stderr.write('error: invalid worker request or arithmetic failure\n');process.exit(1)}
function decimal(raw){return Array.from(raw, d=>String.fromCharCode(48+d)).reverse().join('')}
try {
 if(extra.length||![indexS,capacityS,runsS,warmS,oracleFile].every(x=>x!==undefined)||!/^\d+$/.test(indexS)||!/^[1-9]\d*$/.test(runsS)||!/^(0|[1-9]\d*)$/.test(warmS))fail();
 const n=BigInt(indexS),cap=Number(capacityS),runs=Number(runsS),warm=Number(warmS);
 if(!Number.isSafeInteger(cap)||cap<32||(cap&(cap-1))!==0||!Number.isSafeInteger(runs)||!Number.isSafeInteger(warm))fail();
 const oracle=fs.readFileSync(oracleFile);if(oracle.includes(10)||oracle.includes(13)||oracle.length===0)fail();
 const bytes=fs.readFileSync(require('node:path').join(__dirname,'..','..','bin','arithmetic','fib.wasm'));const e=new WebAssembly.Instance(new WebAssembly.Module(bytes)).exports;
 if(e.prepare(cap)!==0)fail(); const verify=()=>{if(e.reset()!==0||e.run(n)!==0)fail();const got=decimal(new Uint8Array(e.memory.buffer,e.digits_ptr(),e.digits_len()));if(got!==oracle.toString('ascii'))fail();return got};
 for(let i=0;i<warm;i++)verify();const samples=[],total=warm+runs;let result='';
 for(let i=0;i<runs;i++){if(e.reset()!==0)fail();const start=process.hrtime.bigint();if(e.run(n)!==0)fail();const end=process.hrtime.bigint();samples.push(Number(end-start));const got=decimal(new Uint8Array(e.memory.buffer,e.digits_ptr(),e.digits_len()));if(got!==oracle.toString('ascii'))fail();result=got;}
 if(total!==warm+runs)fail();process.stdout.write(JSON.stringify({samples_ns:samples,result,capacity:cap,verified_iterations:total,buffer_growths:0,clock:'process.hrtime.bigint'})+'\n');
} catch { fail(); }
