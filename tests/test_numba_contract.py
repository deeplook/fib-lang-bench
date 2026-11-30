import importlib.util
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def oracle(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return str(a).encode('ascii')


@unittest.skipUnless(importlib.util.find_spec('numba'), 'optional Numba dependencies are not installed')
class NumbaContractTests(unittest.TestCase):
    def test_growth_carries_random_indices_and_nopython_compilation(self):
        from fib_numba_kernel import DigitFibonacci, run_steps
        rng = random.Random(20261130)
        for n in [0, 1, 2, 10, 93, 94, 1000, 10000] + [rng.randrange(6000) for _ in range(20)]:
            state = DigitFibonacci()
            state.run(n)
            self.assertEqual(state.result(), oracle(n))
            self.assertEqual(state.result(True), oracle(n) + b'\n')
        self.assertTrue(run_steps.nopython_signatures)
        self.assertTrue(run_steps.targetoptions['boundscheck'])

    def test_preallocated_reuse_and_capacity_failure(self):
        from fib_numba_kernel import DigitFibonacci
        state = DigitFibonacci(4096, False)
        for n in (1000, 0, 1, 2, 10000, 10):
            state.reset()
            state.run(n)
            self.assertEqual(state.result(), oracle(n))
            self.assertEqual(state.capacity, 4096)
            self.assertEqual(state.buffer_growths, 0)
        with self.assertRaises(OverflowError):
            DigitFibonacci(32, False).run(1000)

    def test_worker_verifies_results_and_compiles_outside_timing(self):
        with tempfile.TemporaryDirectory() as directory:
            expected = Path(directory) / 'oracle'
            expected.write_bytes(oracle(1000))
            command = [sys.executable, str(ROOT/'bench/arithmetic/numba_worker.py'), '1000', '256', '2', '0', str(expected)]
            result = subprocess.run(command, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data['verified_iterations'], 2)
            self.assertEqual(data['buffer_growths'], 0)
            self.assertEqual(len(data['samples_ns']), 2)
            self.assertEqual(data['result'].encode(), oracle(1000))
            expected.write_text('wrong')
            rejected = subprocess.run(command, capture_output=True, text=True, timeout=60)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertEqual(rejected.stdout, '')
