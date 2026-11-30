"""Native worker process contract tests (run from repository root)."""
import json

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.set_int_max_str_digits(0)

class NativeWorkers(unittest.TestCase):
    def test_real_workers(self):
        with tempfile.TemporaryDirectory(dir=Path.home()/'.hermes/cache/scratch') as temp:
            oracle = Path(temp)/'oracle'
            for name in ('asm', 'c', 'objc'):
                binary = ROOT/'arithmetic/bin'/name
                self.assertTrue(binary.exists(), f'missing arithmetic worker: {name}')
                for n in (0, 1, 2, 1000, 10000, 50000):
                    a, b = 0, 1
                    for _ in range(n):
                        a, b = b, a+b
                    expected = str(a)
                    oracle.write_text(expected)
                    capacity = 32
                    while capacity <= len(str(b)):
                        capacity *= 2
                    args = [str(binary), str(n), str(capacity), '2', '1', str(oracle)]
                    p = subprocess.run(args, text=True, capture_output=True)
                    self.assertEqual(p.returncode, 0, p.stderr)
                    data = json.loads(p.stdout)
                    self.assertEqual(data['result'], expected)
                    self.assertEqual(data['capacity'], capacity)
                    self.assertEqual(data['verified_iterations'], 3)
                    self.assertEqual(data['buffer_growths'], 0)
                    self.assertEqual(len(data['samples_ns']), 2)
                    self.assertTrue(all(isinstance(x, int) and x >= 0 for x in data['samples_ns']))
                    oracle.write_text('wrong')
                    p = subprocess.run(args, capture_output=True)
                    self.assertNotEqual(p.returncode, 0)
                    self.assertEqual(p.stdout, b'')
                for values in [('1000','32','1','0'), ('0','31','1','0'), ('0','33','1','0'), ('0','32','0','0'), ('-1','32','1','0')]:
                    p = subprocess.run([str(binary), *values, str(oracle)], capture_output=True)
                    self.assertNotEqual(p.returncode, 0)
                    self.assertEqual(p.stdout, b'')

if __name__ == '__main__':
    unittest.main()
