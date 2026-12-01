"""Shared decimal kernels and real worker protocol (independent integer oracle)."""
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from benchmark import RUBY_MODES, default_ruby, ruby_mode_available

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "python"))
SCRATCH = Path.home() / '.hermes/cache/scratch'


def oracle(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return str(a)


class SharedStateTests(unittest.TestCase):
    def test_python_and_cython_preallocated_reuse(self):
        for module in ('fib', '_fib_cython'):
            state = importlib.import_module(module).DigitState(4096, False)
            for n in (1000, 0, 1, 2, 10000, 10):
                state.reset()
                state.run(n)
                self.assertEqual(bytes(state.ascii()), oracle(n).encode())
                self.assertEqual(state.capacity, 4096)
                self.assertEqual(state.buffer_growths, 0)
            tiny = importlib.import_module(module).DigitState(32, False)
            with self.assertRaises((ValueError, OverflowError)):
                tiny.run(1000)

    def test_real_workers(self):
        commands = [([sys.executable], 'python_worker.py'),
                    (['node'], 'node_worker.js'),
                    ([sys.executable], 'cython_worker.py')]
        # Optional Lua runtimes run the same worker; skipped when not installed.
        commands += [([runtime], 'lua_worker.lua') for runtime in ('lua', 'luajit')
                     if shutil.which(runtime)]
        # Optional Ruby modes (interpreter, YJIT, ZJIT) run one worker.
        ruby = default_ruby()
        commands += [([str(ruby), *flags], 'ruby_worker.rb') for mode, flags in RUBY_MODES.items()
                     if ruby_mode_available(ruby, mode)]
        with tempfile.TemporaryDirectory(dir=SCRATCH) as directory:
            expected = Path(directory) / 'oracle'
            for command, worker in commands:
                for n in (0, 1, 2, 1000, 10000):
                    expected.write_text(oracle(n), encoding='ascii')
                    args = command + [str(ROOT / 'bench' / 'arithmetic' / worker), str(n), '4096', '1', '1', str(expected)]
                    run = subprocess.run(args, capture_output=True, cwd=directory, timeout=40)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    report = json.loads(run.stdout)
                    self.assertEqual(set(report), {'samples_ns', 'result', 'capacity', 'verified_iterations', 'buffer_growths', 'clock'})
                    self.assertEqual(report['result'], oracle(n))
                    self.assertEqual(report['capacity'], 4096)
                    self.assertEqual(report['verified_iterations'], 2)
                    self.assertEqual(report['buffer_growths'], 0)
                    self.assertEqual(len(report['samples_ns']), 1)
                    self.assertIs(type(report['samples_ns'][0]), int)
                    self.assertGreaterEqual(report['samples_ns'][0], 0)
                expected.write_text('wrong', encoding='ascii')
                for params in [('10','32','1','1'), ('10','31','1','0'), ('10','32','0','0'), ('10','32','1','-1'), ('1000','32','1','0')]:
                    run = subprocess.run(command + [str(ROOT / 'bench' / 'arithmetic' / worker)] + list(params) + [str(expected)], capture_output=True, timeout=10)
                    self.assertNotEqual(run.returncode, 0)
                    self.assertEqual(run.stdout, b'')
                    self.assertTrue(run.stderr)


if __name__ == '__main__':
    unittest.main()
