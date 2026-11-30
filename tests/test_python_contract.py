import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class PythonContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("fib_python", ROOT / "src/python/fib.py")
        assert spec is not None and spec.loader is not None
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def test_full_index_range(self):
        self.assertEqual(self.module.parse_index("18446744073709551615"), 2**64 - 1)
        with self.assertRaises(ValueError):
            self.module.parse_index("18446744073709551616")

    def test_memory_error_is_reported_by_cli(self):
        messages = []
        with patch.object(self.module, "fibonacci", side_effect=MemoryError), \
             patch.object(self.module, "write_all", side_effect=lambda fd, data: messages.append((fd, bytes(data)))):
            self.assertEqual(self.module.main(["100"]), 1)
        self.assertEqual(messages, [(2, b"error: could not allocate memory\n")])

    def test_retries_short_and_interrupted_writes(self):
        output = bytearray()
        calls = 0
        def writer(fd, data):
            nonlocal calls
            calls += 1
            if calls % 5 == 1:
                raise InterruptedError()
            count = min(7, len(data))
            output.extend(data[:count])
            return count
        expected = self.module.fibonacci(1000)
        self.module.write_all(1, expected, writer=writer)
        self.assertEqual(output, expected)

    def test_zero_length_write_fails(self):
        with self.assertRaises(OSError):
            self.module.write_all(1, b"123\n", writer=lambda fd, data: 0)


if __name__ == "__main__":
    unittest.main()
