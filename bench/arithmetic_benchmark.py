#!/usr/bin/env python3
"""Compare in-process iterative decimal-digit Fibonacci kernels."""
import argparse, json, math, os, platform, shutil, statistics, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
from benchmark import RUBY_MODES, default_lua, default_pypy, default_ruby, ruby_mode_available
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)
ROOT=Path(__file__).resolve().parents[1]
ARITH=ROOT/"bench/arithmetic"
DEFAULTS=("asm","c","rust","go","swift","objc","python","node","java","cython","wasm")
def executable_available(command):
 executable=command[0]
 if os.path.dirname(executable): return Path(executable).is_file() and os.access(executable,os.X_OK)
 return shutil.which(executable) is not None
def make_input(n):
 a,b=0,1
 for _ in range(n): a,b=b,a+b
 digits=str(a); capacity=32
 while capacity<=len(str(b)): capacity*=2
 return digits,capacity
def validate_worker_result(data,expected,capacity,runs,warmups):
 if data.get("result")!=expected or data.get("capacity")!=capacity: raise ValueError("worker returned incorrect result or capacity")
 if data.get("verified_iterations")!=runs+warmups or data.get("buffer_growths")!=0: raise ValueError("worker did not verify every iteration or reported buffer growth")
 samples=data.get("samples_ns")
 if not isinstance(samples,list) or len(samples)!=runs or any(type(x)is not int or x<0 for x in samples): raise ValueError("worker returned invalid elapsed-nanosecond samples")
 if not isinstance(data.get("clock"),str) or not data["clock"]: raise ValueError("worker did not identify its clock")
 return {"samples_ns":samples,"median_ms":statistics.median(samples)/1e6,"min_ms":min(samples)/1e6,"max_ms":max(samples)/1e6,"buffer_growths":0,"verified_iterations":runs+warmups,"clock":data["clock"]}
def main():
 p=argparse.ArgumentParser(description=__doc__); p.add_argument("--implementations",nargs="+",choices=DEFAULTS+("pypy","numba","lua","luajit","fortran",*RUBY_MODES),default=list(DEFAULTS)); p.add_argument("--indices",nargs="+",type=int,default=[1000,10000,50000]); p.add_argument("--runs",type=int,default=11); p.add_argument("--warmups",type=int,default=1); p.add_argument("--timeout",type=float,default=900); p.add_argument("--worker-dir",type=Path,default=ROOT/"bin/arithmetic"); p.add_argument("--node",default=os.environ.get("BENCH_NODE","node"),help="Node.js runtime for Node and Wasm workers"); p.add_argument("--java",default=os.environ.get("BENCH_JAVA","java"),help="Java runtime for the Java worker"); p.add_argument("--cython-python",default=str(ROOT/".venv/bin/python"),help="Python runtime containing the compiled Cython extension"); p.add_argument("--json",action="store_true"); p.add_argument("--output",type=Path); p.add_argument("--pypy",default=str(default_pypy())); p.add_argument("--numba-python",default=str(ROOT/".venv/bin/python")); p.add_argument("--lua",default=str(default_lua("lua")),help="PUC Lua interpreter"); p.add_argument("--luajit",default=str(default_lua("luajit")),help="LuaJIT interpreter"); p.add_argument("--ruby",default=str(default_ruby()),help="Ruby 3.1+ interpreter"); args=p.parse_args()
 if len(set(args.implementations))!=len(args.implementations) or args.runs<1 or args.warmups<0 or args.timeout<=0 or not math.isfinite(args.timeout) or any(n<0 for n in args.indices) or not args.indices: p.error("indices, runs, warmups, timeout, or implementation selection is invalid")
 node=shutil.which(args.node) or args.node
 java=shutil.which(args.java) or args.java
 workers={"asm":[str((args.worker_dir/"asm").resolve())],"c":[str((args.worker_dir/"c").resolve())],"objc":[str((args.worker_dir/"objc").resolve())],"rust":[str((args.worker_dir/"rust").resolve())],"go":[str((args.worker_dir/"go").resolve())],"swift":[str((args.worker_dir/"swift").resolve())],"python":[sys.executable,str(ARITH/"python_worker.py")],"node":[node,str(ARITH/"js_worker.js")],"java":[java,"-cp",str(args.worker_dir/"java"),"FibArithmetic"],"cython":[args.cython_python,str(ARITH/"cython_worker.py")],"wasm":[node,str(ARITH/"wasm_worker.js")],"pypy":[args.pypy,str(ARITH/"python_worker.py")],"numba":[args.numba_python,str(ARITH/"numba_worker.py")],"lua":[args.lua,str(ARITH/"lua_worker.lua")],"luajit":[args.luajit,str(ARITH/"lua_worker.lua")],"fortran":[str((args.worker_dir/"fortran").resolve())],**{mode:[args.ruby,*flags,str(ARITH/"ruby_worker.rb")] for mode,flags in RUBY_MODES.items()}}
 runtime_names={"node":"Node.js runtime","wasm":"Node.js runtime","java":"Java runtime","cython":"Cython Python interpreter","pypy":"PyPy interpreter","numba":"Numba Python interpreter","lua":"Lua interpreter","luajit":"LuaJIT interpreter",**{mode:"Ruby interpreter" for mode in RUBY_MODES}}
 for name in args.implementations:
  if not executable_available(workers[name]): raise ValueError("{} not found for selected implementation {!r}: {}".format(runtime_names.get(name,"worker executable"),name,workers[name][0]))
  if name in RUBY_MODES and not ruby_mode_available(args.ruby,name): raise ValueError("Ruby for {!r} must be 3.1 or newer and accept {}".format(name," ".join(RUBY_MODES[name]) or "no JIT flag"))
  if name in ("asm","c","rust","go","swift","objc","fortran") and not Path(workers[name][0]).is_file(): raise ValueError("worker executable not found for {!r}: {}".format(name,workers[name][0]))
 report={"benchmark_kind":"arithmetic-only","timestamp_utc":datetime.now(timezone.utc).isoformat(),"system":{"platform":platform.platform(),"machine":platform.machine()},"timing_boundary":"preloaded worker in-process clock","included":["iterative digit addition, carry propagation, and loop control"],"excluded":["process startup","explicit buffer allocation","buffer reset","result validation/conversion","output","WebAssembly module loading/compilation/instantiation"],"method":"Each worker warms and measures the production digit kernel in one process; oracle validation occurs outside each timed interval.","runs":args.runs,"warmups":args.warmups,"implementations":args.implementations,"results":[]}
 report["worker_commands"]={name:workers[name] for name in args.implementations}
 report["runtime_versions"]={}
 for name in ("pypy","numba","lua","luajit",*RUBY_MODES):
  if name in args.implementations:
   probe=subprocess.run([workers[name][0],"-v" if name in ("lua","luajit",*RUBY_MODES) else "--version"],capture_output=True,text=True,check=True)
   report["runtime_versions"][name]=(probe.stdout+probe.stderr).strip()
 report["numba_compilation"]="signature compiled before timing; bounds checks enabled" if "numba" in args.implementations else None
 scratch=Path.home()/".hermes/cache/scratch"; scratch.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix="arithmetic-benchmark-",dir=scratch) as td:
  oracle_file=Path(td)/"oracle"
  for n in args.indices:
   expected,capacity=make_input(n); oracle_file.write_text(expected); row={"n":n,"digits":len(expected)}
   for name in args.implementations:
    proc=subprocess.run(workers[name]+[str(n),str(capacity),str(args.runs),str(args.warmups),str(oracle_file)],text=True,capture_output=True,timeout=args.timeout,cwd=ROOT,env=dict(os.environ,FIB_NUMBA_CACHE="0",NUMBA_DISABLE_JIT="0",NUMBA_BOUNDSCHECK="1") if name=="numba" else None)
    if proc.returncode: raise RuntimeError("{} worker failed: {}".format(name,proc.stderr.strip()))
    payload=json.loads(proc.stdout); row[name]=validate_worker_result(payload,expected,capacity,args.runs,args.warmups)
   report["results"].append(row)
 text=json.dumps(report,indent=2)+"\n"
 if args.output:
  target=args.output
  if target.exists(): raise FileExistsError("refusing to overwrite "+str(target))
  target.parent.mkdir(parents=True,exist_ok=True); fd,tmp=tempfile.mkstemp(prefix="."+target.name+".",dir=target.parent)
  try:
   with os.fdopen(fd,"w") as f: f.write(text); f.flush(); os.fsync(f.fileno())
   os.link(tmp,target)
  finally:
   try: os.unlink(tmp)
   except FileNotFoundError: pass
 elif args.json: print(text,end="")
 else:
  for row in report["results"]: print("n={}: {}".format(row["n"],"; ".join("{} {:.3f} ms".format(k,row[k]["median_ms"]) for k in args.implementations)))
if __name__=="__main__":
 try: main()
 except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,json.JSONDecodeError) as e: print("error: {}".format(e),file=sys.stderr); sys.exit(1)
