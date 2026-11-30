"""Cython arithmetic and exact CLI contract, using an independent int oracle."""
import importlib
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "python"))


def oracle(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return bytearray(str(a).encode('ascii') + b'\n')


class CythonContractTests(unittest.TestCase):
    def setUp(self):
        self.native = importlib.import_module('_fib_cython')
        self.cli = importlib.import_module('fib_cython')

    def test_results_and_repeated_buffer_growth(self):
        for n in (0, 1, 2, 3, 10, 93, 94, 153, 154, 155, 307, 308, 309,
                  614, 615, 616, 1230, 2460, 5000, 10000, 50000):
            with self.subTest(n=n):
                result = self.native.fibonacci(n)
                self.assertIs(type(result), bytearray)
                self.assertEqual(result, oracle(n))

    def test_native_unsigned_index_boundaries(self):
        for n in (-1, 1 << 64):
            with self.subTest(n=n), self.assertRaises(OverflowError):
                self.native.fibonacci(n)

    def test_wrapper_exports_native_function(self):
        self.assertIs(self.cli.fibonacci, self.native.fibonacci)

    def test_main_success(self):
        with patch.object(self.cli, 'write_all') as writer:
            self.assertEqual(self.cli.main(['10']), 0)
        writer.assert_called_once_with(1, bytearray(b'55\n'))

    def test_usage_and_invalid_indices(self):
        cases = [([], 'Usage: fib INTEGER (non-negative)'),
                 (['1', '2'], 'Usage: fib INTEGER (non-negative)')]
        cases += [([s], 'error: expected a non-negative integer')
                  for s in ('', '-1', '+1', ' 1', '1 ', '1.0', '١', '１')]
        cases += [([s], 'error: integer index is too large')
                  for s in ('18446744073709551616', '9' * 1000)]
        for args, message in cases:
            with self.subTest(args=args), patch.object(self.cli, 'fibonacci') as compute, patch.object(self.cli, 'write_all') as writer:
                self.assertEqual(self.cli.main(args), 1)
                compute.assert_not_called()
                writer.assert_called_once_with(2, (message + '\n').encode('ascii'))

    def test_max_uint64_is_parsed_without_loss_before_compute(self):
        for text in ('18446744073709551615', '00018446744073709551615'):
            with self.subTest(text=text), patch.object(self.cli, 'fibonacci', return_value=bytearray(b'0\n')) as compute, patch.object(self.cli, 'write_all'):
                self.assertEqual(self.cli.main([text]), 0)
                compute.assert_called_once_with((1 << 64) - 1)

    def test_recoverable_compute_allocation_failures(self):
        for error in (MemoryError, OverflowError):
            with self.subTest(error=error), patch.object(self.cli, 'fibonacci', side_effect=error), patch.object(self.cli, 'write_all') as writer:
                self.assertEqual(self.cli.main(['10']), 1)
                writer.assert_called_once_with(2, b'error: could not allocate memory\n')

    def test_output_failure_reports_error(self):
        with patch.object(self.cli, 'write_all', side_effect=[OSError('broken pipe'), None]) as writer:
            self.assertEqual(self.cli.main(['10']), 1)
        self.assertEqual(writer.call_args_list[-1].args, (2, b'error: could not write output\n'))

    def test_error_reporting_failure_is_ignored(self):
        with patch.object(self.cli, 'write_all', side_effect=OSError('closed')):
            self.assertEqual(self.cli.main(['bad']), 1)

    def test_default_arguments(self):
        with patch.object(self.cli.sys, 'argv', ['fib_cython.py', '0002']), patch.object(self.cli, 'write_all') as writer:
            self.assertEqual(self.cli.main(), 0)
        writer.assert_called_once_with(1, bytearray(b'1\n'))

    def test_real_cli(self):
        for args, code, out, err in [(['10'], 0, b'55\n', b''),
                                     (['0'], 0, b'0\n', b''),
                                     (['-1'], 1, b'', b'error: expected a non-negative integer\n'),
                                     ([], 1, b'', b'Usage: fib INTEGER (non-negative)\n')]:
            with self.subTest(args=args):
                run = subprocess.run([sys.executable, str(ROOT / 'src/python/fib_cython.py')] + args,
                                     capture_output=True, timeout=10)
                self.assertEqual((run.returncode, run.stdout, run.stderr), (code, out, err))


if __name__ == '__main__':
    unittest.main()
