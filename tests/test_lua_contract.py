"""Run the Lua internal contract script under each installed Lua runtime."""
import subprocess

import pytest

from conftest import ROOT, lua_interpreter
from benchmark import executable_available

pytestmark = pytest.mark.native


@pytest.mark.parametrize('runtime', ('lua', 'luajit'))
def test_lua_contract(runtime):
    interpreter = lua_interpreter(runtime)
    if not executable_available([interpreter]):
        pytest.skip(f'optional {runtime} interpreter is not installed')
    result = subprocess.run([interpreter, str(ROOT/'tests/lua_contract.lua')],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout+result.stderr
    assert result.stdout == 'ok\n'
