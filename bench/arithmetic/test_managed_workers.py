"""Owned Go/Java/Swift worker integration checks; run after building workers."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.set_int_max_str_digits(0)

class ManagedWorkers(unittest.TestCase):
    def test_workers(self):
        commands = [[str(ROOT / 'bin/arithmetic/go')],
                    ['java', '-cp', str(ROOT / 'bin/arithmetic/java'), 'FibArithmetic'],
                    [str(ROOT / 'bin/arithmetic/swift')]]
        with tempfile.TemporaryDirectory(dir=pathlib.Path.home()/'.hermes/cache/scratch') as tmp:
            oracle = pathlib.Path(tmp)/'oracle'
            for n in (0, 1, 2, 1000, 10000, 50000):
                a, b = 0, 1
                for _ in range(n):
                    a, b = b, a+b
                expected = str(a)
                capacity = 32
                while capacity <= len(str(b)):
                    capacity *= 2
                oracle.write_text(expected)
                for command in commands:
                    with self.subTest(command=command, n=n):
                        p = subprocess.run(command+[str(n), str(capacity), '2', '1', str(oracle)], capture_output=True, text=True)
                        self.assertEqual(p.returncode, 0, p.stderr)
                        data = json.loads(p.stdout)
                        self.assertEqual(data['result'], expected)
                        self.assertEqual(data['capacity'], capacity)
                        self.assertEqual(data['verified_iterations'], 3)
                        self.assertEqual(data['buffer_growths'], 0)
                        self.assertEqual(len(data['samples_ns']), 2)
                        self.assertTrue(all(type(s) is int and s >= 0 for s in data['samples_ns']))
                        self.assertTrue(data['clock'])
            for command in commands:
                for args, text in [(['10','32','1','1'], '54'), (['1000','32','1','0'], '0'),
                                   (['10','31','1','0'], '55'), (['10','32','0','0'], '55'),
                                   (['10','32','1','-1'], '55'), (['10','32','1','0'], '55\n')]:
                    oracle.write_text(text)
                    p = subprocess.run(command+args+[str(oracle)], capture_output=True, text=True)
                    self.assertNotEqual(p.returncode, 0, (command,args,p.stdout))
                    self.assertEqual(p.stdout, '')

if __name__ == '__main__':
    unittest.main()
