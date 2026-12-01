"""Run each language's native contract suite using the shared build fixtures."""
import re
import subprocess

import pytest

pytestmark = pytest.mark.native


@pytest.mark.parametrize('runtime', ('rust','go','node','swift','objc','java','fortran',
                                     'ruby','ruby-yjit','ruby-zjit','wasm-native','wasm-host'))
def test_native_contracts(runtime, native_contract_factory):
    command = native_contract_factory(runtime)
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout+result.stderr
    if runtime == 'rust':
        assert '5 passed' in result.stdout and '0 failed' in result.stdout
    elif runtime == 'go':
        assert 'PASS' in result.stdout
    elif runtime == 'node':
        assert 'pass 5' in result.stdout and 'fail 0' in result.stdout
    elif runtime == 'java':
        assert 'JavaContract: 1077 checks passed' in result.stdout
    elif runtime.startswith('ruby'):
        assert re.search(r'RubyContract: [1-9]\d* checks passed', result.stdout)
    elif runtime == 'fortran':
        assert re.search(r'FortranContract: [1-9]\d* checks passed', result.stdout)
    elif runtime == 'wasm-native':
        assert re.search(r'[1-9]\d* passed', result.stdout)
        assert '0 failed' in result.stdout
    elif runtime == 'wasm-host':
        assert re.search(r'pass [1-9]\d*', result.stdout)
        assert 'fail 0' in result.stdout
