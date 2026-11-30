"""The same public CLI contract, parametrized over every runtime and input."""
from functools import lru_cache
import os
from pathlib import Path
import random
import subprocess

import pytest

pytestmark = pytest.mark.cli


@lru_cache(maxsize=None)
def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a+b
    return str(a)+'\n'


def assert_fibonacci(cli, n, argument=None):
    result = cli.run(str(n) if argument is None else argument)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ''
    assert result.stdout == fibonacci(n)


@pytest.mark.parametrize('n', (0, 1, 2, 3, 10, 20, 93, 94, 100, 1000))
def test_fibonacci_values(cli, n):
    assert_fibonacci(cli, n)


@pytest.mark.parametrize('n', (150, 151, 300, 600, 1200, 2500, 5000, 10000))
def test_grows_beyond_old_fixed_buffers(cli, n):
    assert_fibonacci(cli, n)


@pytest.mark.parametrize('n', random.Random(42).sample(range(2000), 20))
def test_deterministic_random_indices(cli, n):
    assert_fibonacci(cli, n)


@pytest.mark.parametrize(('n', 'argument'), [(0, '0000'), (100, '000100')])
def test_leading_zeroes(cli, n, argument):
    assert_fibonacci(cli, n, argument)


@pytest.mark.parametrize('arguments', [(), ('4', '5')], ids=['missing', 'extra'])
def test_requires_exactly_one_argument(cli, arguments):
    result = cli.run(*arguments)
    assert result.returncode == 1
    assert result.stdout == ''
    assert result.stderr == 'Usage: fib INTEGER (non-negative)\n'


INVALID = ('', 'abc', '-1', '+1', '1.5', ' 1', '1 ', '12x', '１')
OVERFLOW = ('18446744073709551616', '184467440737095516150', '9'*100)


@pytest.mark.parametrize('argument', INVALID+OVERFLOW,
                         ids=['empty','letters','negative','sign','fraction','leading-space',
                              'trailing-space','suffix','unicode','uint64-overflow','overflow-digit','long-overflow'])
def test_rejects_invalid_negative_and_overflow_inputs(cli, argument):
    result = cli.run(argument)
    assert result.returncode == 1
    assert result.stdout == ''
    expected = ('error: integer index is too large\n' if argument in OVERFLOW
                else 'error: expected a non-negative integer\n')
    assert result.stderr == expected


@pytest.mark.skipif(not Path('/dev/full').exists(), reason='requires /dev/full')
def test_reports_output_failure(cli):
    with open('/dev/full', 'wb') as output:
        result = subprocess.run([*cli.command, '100'], env=cli.environment,
                                stdout=output, stderr=subprocess.PIPE, timeout=30)
    assert result.returncode == 1


def test_reports_unwritable_stdout(cli):
    def read_only_stdout():
        fd = os.open(os.devnull, os.O_RDONLY)
        os.dup2(fd, 1)
        if fd != 1:
            os.close(fd)
    result = subprocess.run([*cli.command, '100'], env=cli.environment,
                            stderr=subprocess.PIPE, preexec_fn=read_only_stdout, timeout=30)
    assert result.returncode == 1
    assert result.stderr == b'error: could not write output\n'


# Allocation failures apply only to the libc-backed ASM/C adapters. Each fail
# point is independently selectable; the final point proves successful cleanup.
def allocation_calls(n):
    calls, capacity = 4, 32
    while capacity <= len(fibonacci(n+1).strip()):
        capacity *= 2
        calls += 3
    return calls


@pytest.mark.fault
@pytest.mark.parametrize('fail_at', range(1, allocation_calls(1000)+2))
def test_allocation_failure_cleanup(fault_cli, fail_at):
    result = fault_cli(1000, TEST_ALLOC_FAIL_AT=str(fail_at))
    if fail_at <= allocation_calls(1000):
        assert result.returncode == 1
        assert result.stdout == ''
        assert result.stderr == 'error: could not allocate memory\n'
    else:
        assert result.returncode == 0, result.stderr
        assert result.stdout == fibonacci(1000)


@pytest.mark.fault
@pytest.mark.parametrize('index', ('18446744073709551614', '18446744073709551615'))
def test_accepts_full_unsigned_index_range_before_allocation(fault_cli, index):
    result = fault_cli(index, TEST_ALLOC_FAIL_AT='1')
    assert result.returncode == 1
    assert result.stderr == 'error: could not allocate memory\n'


@pytest.mark.fault
def test_partial_and_interrupted_writes(fault_cli):
    result = fault_cli(1000, TEST_WRITE_MODE='partial')
    assert result.returncode == 0, result.stderr
    assert result.stdout == fibonacci(1000)


@pytest.mark.fault
def test_zero_length_write_does_not_loop_forever(fault_cli):
    result = fault_cli(1000, TEST_WRITE_MODE='zero')
    assert result.returncode == 1
    assert result.stderr == 'error: could not write output\n'
