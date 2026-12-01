"""The Fortran warmed-kernel worker against the shared worker protocol."""
import json
from pathlib import Path
import subprocess

import pytest

from conftest import ROOT, build_fortran


def oracle(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return str(a)


@pytest.fixture(scope='module')
def worker(tmp_path_factory):
    directory = tmp_path_factory.mktemp('fortran-worker')
    binary = directory/'fortran_worker'
    build_fortran(directory, binary, ROOT/'bench/arithmetic/fortran_worker.f90')
    return directory, binary


@pytest.mark.parametrize('n', (0, 1, 2, 1000, 10000))
def test_reports_verified_samples(worker, n):
    directory, binary = worker
    expected = directory/f'oracle-{n}'
    expected.write_text(oracle(n), encoding='ascii')
    run = subprocess.run([str(binary), str(n), '4096', '2', '1', str(expected)],
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    report = json.loads(run.stdout)
    assert set(report) == {'samples_ns', 'result', 'capacity', 'verified_iterations',
                           'buffer_growths', 'clock'}
    assert report['result'] == oracle(n)
    assert (report['capacity'], report['verified_iterations'], report['buffer_growths']) == (4096, 3, 0)
    assert len(report['samples_ns']) == 2
    assert all(type(sample) is int and sample >= 0 for sample in report['samples_ns'])


@pytest.mark.parametrize('params', [('10', '32', '1', '1'), ('10', '31', '1', '0'), ('10', '32', '0', '0'),
                                    ('10', '32', '1', '-1'), ('1000', '32', '1', '0')],
                         ids=['wrong-oracle', 'capacity-not-power-of-two', 'no-runs',
                              'negative-warmups', 'insufficient-capacity'])
def test_rejects_bad_input(worker, params):
    directory, binary = worker
    wrong = directory/'wrong-oracle'
    wrong.write_text('wrong', encoding='ascii')
    run = subprocess.run([str(binary), *params, str(wrong)], capture_output=True, timeout=10)
    assert run.returncode != 0
    assert run.stdout == b''
    assert run.stderr
