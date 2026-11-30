#!/usr/bin/env python3
"""Measure Python, PyPy, Cython and cold/cached/warm Numba separately."""
import argparse
import json
import os
import platform
import random
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from arithmetic_benchmark import make_input, validate_worker_result
from benchmark import artifact, default_pypy, index_value, positive_count, nonnegative_count, summarize
from python_versions_benchmark import atomic_json, oracle

ROOT = Path(__file__).resolve().parents[1]
PY_SRC = ROOT / 'src/python'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pypy', type=Path, default=default_pypy())
    parser.add_argument('--indices', nargs='+', type=index_value, default=[1000, 10000, 50000])
    parser.add_argument('--runs', type=positive_count, default=5)
    parser.add_argument('--cli-warmups', type=nonnegative_count, default=1)
    parser.add_argument('--kernel-warmups', type=positive_count, default=3)
    parser.add_argument('--output', type=Path, default=ROOT/'benchmarks/python-runtimes.json')
    args = parser.parse_args()
    if args.output.exists() or len(set(args.indices)) != len(args.indices):
        parser.error('output already exists or duplicate indices')
    python = str(Path(sys.executable).absolute())
    pypy = str(args.pypy.absolute())
    probe = subprocess.run([python, '-c', 'import numba,numpy,Cython; print(numba.__version__,numpy.__version__,Cython.__version__)'],
                           text=True, capture_output=True, check=True)
    report = {'status': 'running', 'timestamp_utc': datetime.now(timezone.utc).isoformat(),
              'system': {'platform': platform.platform(), 'machine': platform.machine(),
                         'cpu': subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip() if sys.platform=='darwin' else platform.processor()},
              'versions': {'cpython': sys.version, 'pypy': subprocess.check_output([pypy, '--version'], text=True).strip(),
                           'numba_numpy_cython': probe.stdout.strip()},
              'runs': args.runs, 'cli_warmups': args.cli_warmups, 'kernel_warmups': args.kernel_warmups,
              'method': 'Fresh CLI processes in seeded shuffled order; warmed preallocated kernels in persistent workers.',
              'numba_policy': 'CPU nopython; boundscheck enabled; cold disables disk cache; cached CLI primes its own cache; kernel compilation excluded.',
              'sources': {name: artifact(ROOT/name) for name in ('src/python/fib.py','src/python/fib_cython.py','src/python/_fib_cython.pyx',
                         'src/python/fib_numba.py','src/python/fib_numba_kernel.py','bench/arithmetic/python_worker.py',
                         'bench/arithmetic/cython_worker.py','bench/arithmetic/numba_worker.py')},
              'interpreters': {'cpython': artifact(Path(python)), 'pypy': artifact(Path(pypy))},
              'seed': 20261130, 'cli': [], 'arithmetic': [], 'execution_order': []}
    extension = subprocess.check_output([python, '-c', 'import _fib_cython; print(_fib_cython.__file__)'], cwd=PY_SRC, text=True).strip()
    report['cython_extension'] = artifact(Path(extension))
    worker_extension = subprocess.check_output([python, '-c',
        'import sys; sys.path.insert(0,sys.argv[1]); import _fib_cython; print(_fib_cython.__file__)',
        str(ROOT/'bin/arithmetic/cython')], text=True).strip()
    report['cython_worker_extension'] = artifact(Path(worker_extension))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    partial = args.output.with_suffix('.partial.json')
    (ROOT/'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='runtime-benchmark-', dir=ROOT/'build') as temporary:
        work = Path(temporary)
        settings = dict(os.environ, NUMBA_DISABLE_JIT='0', NUMBA_BOUNDSCHECK='1')
        settings.pop('NUMBA_DEBUG_CACHE', None)
        cold = dict(settings, FIB_NUMBA_CACHE='0', NUMBA_CACHE_DIR=str(work/'cold-cache'))
        cached = dict(settings, FIB_NUMBA_CACHE='1', NUMBA_CACHE_DIR=str(work/'warm-cache'))
        commands = {'python': [python, str(PY_SRC/'fib.py')], 'pypy': [pypy, str(PY_SRC/'fib.py')],
                    'cython': [python, str(PY_SRC/'fib_cython.py')],
                    'numba_cold': [python, str(PY_SRC/'fib_numba.py')],
                    'numba_cached': [python, str(PY_SRC/'fib_numba.py')]}
        environments = {name: cached if name == 'numba_cached' else cold for name in commands}
        report['commands'] = commands
        start = time.perf_counter()
        subprocess.run(commands['numba_cached']+['0'], env=cached, check=True, capture_output=True, timeout=120)
        report['numba_cache_priming_seconds'] = time.perf_counter()-start
        cache_probe = subprocess.run(commands['numba_cached']+['10'], env=dict(cached,NUMBA_DEBUG_CACHE='1'),
                                     check=True,capture_output=True,timeout=120,text=True)
        if 'data loaded' not in cache_probe.stdout or cache_probe.stdout.splitlines().count('55') != 1:
            raise ValueError('Numba cached mode did not demonstrably load compiled code')
        report['numba_cache_loading_probe'] = cache_probe.stdout
        report['numba_cache_files'] = [artifact(p) for p in (work/'warm-cache').rglob('*') if p.is_file()]
        rng = random.Random(report['seed'])
        with open(os.devnull,'wb') as sink:
            for n in args.indices:
                expected = oracle(n)
                for name, command in commands.items():
                    actual = subprocess.run(command+[str(n)],env=environments[name],capture_output=True,check=True,timeout=120).stdout
                    if actual != expected:
                        raise ValueError('output mismatch for '+name)
                for _ in range(args.cli_warmups):
                    for name, command in commands.items():
                        subprocess.run(command+[str(n)],env=environments[name],stdout=sink,stderr=subprocess.PIPE,check=True,timeout=120)
                row = {'n':n,'digits':len(expected)-1,'implementations':{}}
                samples = {name:[] for name in commands}
                report['cli'].append(row)
                for trial in range(args.runs):
                    order=list(commands); rng.shuffle(order)
                    report['execution_order'].append({'n':n,'trial':trial+1,'order':order})
                    for name in order:
                        start=time.perf_counter_ns()
                        subprocess.run(commands[name]+[str(n)],env=environments[name],stdout=sink,stderr=subprocess.PIPE,check=True,timeout=120)
                        elapsed=(time.perf_counter_ns()-start)/1e6
                        samples[name].append(elapsed); row['implementations'][name]=summarize(samples[name])
                        atomic_json(partial,report)
                        print('CLI F({}) {}/{} {}: {:.3f} ms'.format(n,trial+1,args.runs,name,elapsed),flush=True)
        workers={'python':[python,str(ROOT/'bench/arithmetic/python_worker.py')],
                 'pypy':[pypy,str(ROOT/'bench/arithmetic/python_worker.py')],
                 'cython':[python,str(ROOT/'bench/arithmetic/cython_worker.py')],
                 'numba':[python,str(ROOT/'bench/arithmetic/numba_worker.py')]}
        for n in args.indices:
            expected,capacity=make_input(n)
            reference=work/'oracle'; reference.write_text(expected)
            row={'n':n,'digits':len(expected),'implementations':{}}
            report['arithmetic'].append(row)
            for name,command in workers.items():
                print('Warmed kernel F({}) {}: starting'.format(n,name),flush=True)
                result=subprocess.run(command+[str(n),str(capacity),str(args.runs),str(args.kernel_warmups),str(reference)],
                                      env=cold,check=True,capture_output=True,text=True,timeout=900,cwd=ROOT)
                row['implementations'][name]=validate_worker_result(json.loads(result.stdout),expected,capacity,args.runs,args.kernel_warmups)
                atomic_json(partial,report)
                print('Warmed kernel F({}) {}: {:.3f} ms'.format(n,name,row['implementations'][name]['median_ms']),flush=True)
        for name, original in report['sources'].items():
            if artifact(ROOT/name)['sha256'] != original['sha256']:
                raise ValueError('source changed during measurement: '+name)
    report['status']='complete'; report['completed_utc']=datetime.now(timezone.utc).isoformat()
    atomic_json(args.output,report); partial.unlink()
    print('Saved '+str(args.output),flush=True)


if __name__ == '__main__':
    main()
