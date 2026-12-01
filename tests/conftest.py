"""Isolated, session-shared executables for the cross-runtime CLI contracts."""
from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

import pytest

# Reference values for large indices (F(50,000) has 10,450 digits) exceed
# Python's default int-to-str limit. Lift it for the whole session, instead of
# relying on whichever test module happens to import code that does.
if hasattr(sys, 'set_int_max_str_digits'):
    sys.set_int_max_str_digits(0)

from benchmark import RUBY_MODES, default_lua, default_pypy, default_ruby, executable_available, ruby_mode_available


def lua_interpreter(name):
    return str(default_lua(name))


def ruby_command(mode):
    """Interpreter and JIT flags for a Ruby mode; skips when unavailable."""
    interpreter = default_ruby()
    if not executable_available([str(interpreter)]) or not ruby_mode_available(interpreter, mode):
        pytest.skip(f'optional {mode}: needs Ruby 3.1+ accepting {RUBY_MODES[mode] or "no JIT flag"}')
    return (str(interpreter), *RUBY_MODES[mode])


FORTRAN_FLAGS = ('-O3', '-std=f2018', '-Wall', '-Wextra', '-Werror')


def fortran_compiler():
    """FC from make (BENCH_FC), else gfortran on PATH."""
    return os.environ.get('BENCH_FC', 'gfortran')


def build_fortran(directory, output, *sources):
    """Compile Fortran sources with the shared fib_digits module; skip if no compiler."""
    compiler = fortran_compiler()
    if not executable_available([compiler]):
        pytest.skip(f'optional Fortran compiler {compiler} is not installed')
    if 'SDKROOT' not in os.environ:
        sdk = subprocess.run(['xcrun', '--show-sdk-path'], capture_output=True, text=True)
        if sdk.returncode == 0:
            os.environ['SDKROOT'] = sdk.stdout.strip()
    modules = directory/'modules'
    modules.mkdir(exist_ok=True)
    build([compiler, *FORTRAN_FLAGS, '-J', modules, '-o', output,
           SRC/'fortran/fib_digits.f90', *sources])

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'src'
RUNTIMES = ('asm', 'asm-x86_64', 'c', 'rust', 'go', 'swift', 'objc',
            'python', 'node', 'java', 'cython', 'wasm', 'pypy', 'numba', 'lua', 'luajit',
            'fortran', 'ruby', 'ruby-yjit', 'ruby-zjit')
OBJC_FLAGS = ('-O3', '-fobjc-arc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
              '-framework', 'Foundation')


@dataclass
class CliProgram:
    name: str
    command: tuple[str, ...]
    directory: Path
    architecture: str | None = None
    environment: dict[str, str] | None = None

    def run(self, *arguments):
        return subprocess.run([*self.command, *map(str, arguments)], cwd=ROOT,
                              env=self.environment, text=True, capture_output=True, timeout=60)


def build(command):
    result = subprocess.run(list(map(str, command)), cwd=ROOT,
                            text=True, capture_output=True, timeout=120)
    assert result.returncode == 0, (
        f"Build failed: {' '.join(map(str, command))}\n{result.stdout}{result.stderr}"
    )


@pytest.fixture(scope='session')
def program_factory(tmp_path_factory):
    """Keep all runtime builds alive until session end, independent of test order."""
    base = tmp_path_factory.mktemp('cli-programs')
    programs = {}

    def obtain(name):
        if name in programs:
            return programs[name]
        directory = base / name
        directory.mkdir(exist_ok=True)  # a skipped runtime may be requested again
        binary = directory / 'fib'
        architecture = None
        environment = None
        if name in ('asm', 'asm-x86_64'):
            if sys.platform != 'darwin':
                pytest.skip('direct assembly source CLI tests require macOS')
            architecture = 'arm64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x86_64'
            if name == 'asm-x86_64':
                if architecture != 'arm64':
                    pytest.skip('the native assembly case already covers Intel hosts')
                probe = subprocess.run(['arch', '-x86_64', '/usr/bin/true'], capture_output=True)
                if probe.returncode:
                    pytest.skip('x86-64 execution requires Rosetta on Apple Silicon')
                architecture = 'x86_64'
            source = 'fib_arm64.s' if architecture == 'arm64' else 'fib_x86_64.s'
            build(['clang', '-arch', architecture, '-o', binary, SRC/'asm'/source])
            command = (str(binary),)
        elif name == 'c':
            build(['clang', '-O3', '-std=c11', '-Wall', '-Wextra', '-Werror', '-o', binary, SRC/'c/fib.c'])
            command = (str(binary),)
        elif name == 'rust':
            build(['rustc', '--edition=2021', '-O', '-D', 'warnings', '-o', binary, SRC/'rust/fib.rs'])
            command = (str(binary),)
        elif name == 'go':
            build(['go', 'build', '-o', binary, SRC/'go/fib.go'])
            command = (str(binary),)
        elif name == 'swift':
            build(['swiftc', '-parse-as-library', '-O', '-warnings-as-errors', SRC/'swift/fib.swift', '-o', binary])
            command = (str(binary),)
        elif name == 'objc':
            build(['clang', *OBJC_FLAGS, SRC/'objc/fib_objc.m', '-o', binary])
            command = (str(binary),)
        elif name == 'java':
            build(['javac', '-Xlint:all', '-Werror', '-d', directory,
                   SRC/'java/Fib.java', ROOT/'tests/JavaContract.java'])
            command = ('java', '-cp', str(directory), 'Fib')
        elif name in ('python', 'cython', 'numba'):
            if name == 'numba':
                if importlib.util.find_spec('numba') is None:
                    pytest.skip('optional Numba dependencies are not installed')
                environment = dict(os.environ, FIB_NUMBA_CACHE='1', NUMBA_DISABLE_JIT='0',
                                   NUMBA_BOUNDSCHECK='1', NUMBA_CACHE_DIR=str(directory/'numba-cache'))
            script = {'python': 'fib.py', 'cython': 'fib_cython.py', 'numba': 'fib_numba.py'}[name]
            command = (sys.executable, str(SRC/'python'/script))
        elif name == 'pypy':
            interpreter = default_pypy()
            if not executable_available([str(interpreter)]):
                pytest.skip('optional PyPy interpreter is not installed')
            command = (str(interpreter), str(SRC/'python/fib.py'))
        elif name in RUBY_MODES:
            command = (*ruby_command(name), str(SRC/'ruby/fib.rb'))
        elif name == 'fortran':
            build_fortran(directory, binary, SRC/'fortran/fib.f90')
            command = (str(binary),)
        elif name in ('lua', 'luajit'):
            interpreter = lua_interpreter(name)
            if not executable_available([interpreter]):
                pytest.skip(f'optional {name} interpreter is not installed')
            command = (interpreter, str(SRC/'lua/fib.lua'))
        elif name in ('node', 'wasm'):
            script = 'js/fib.js' if name == 'node' else 'wasm/fib_wasm.js'
            command = ('node', str(SRC/script))
        else:
            raise ValueError('unknown runtime: '+name)
        programs[name] = CliProgram(name, command, directory, architecture, environment)
        return programs[name]

    return obtain


@pytest.fixture(scope='session', params=RUNTIMES)
def cli(request, program_factory):
    return program_factory(request.param)


@pytest.fixture(scope='session', params=('asm', 'asm-x86_64', 'c'))
def fault_cli(request, program_factory):
    program = program_factory(request.param)
    binary = program.directory/'fault_fib'
    if program.name == 'c':
        wrapped = program.directory/'fault_fib.o'
        build(['clang', '-O3', '-std=c11', '-Wall', '-Wextra', '-Werror',
               '-Dmalloc=test_malloc', '-Drealloc=test_realloc', '-Dfree=test_free',
               '-Dwrite=test_write', '-c', SRC/'c/fib.c', '-o', wrapped])
        link_flags = []
    else:
        source_name = 'fib_arm64.s' if program.architecture == 'arm64' else 'fib_x86_64.s'
        source = (SRC/'asm'/source_name).read_text()
        instruction = 'bl' if program.architecture == 'arm64' else 'callq'
        for symbol in ('malloc', 'realloc', 'free', 'write'):
            source = source.replace(f'{instruction} _{symbol}\n', f'{instruction} _test_{symbol}\n')
        wrapped = program.directory/'fault_fib.s'
        wrapped.write_text(source)
        link_flags = ['-arch', program.architecture]
    build(['clang', *link_flags, '-Wall', '-Wextra', '-Werror', '-o', binary,
           wrapped, ROOT/'tests/fault_io.c'])

    def invoke(index, **settings):
        environment = {key: value for key, value in os.environ.items() if not key.startswith('TEST_')}
        environment.update(settings)
        return subprocess.run([str(binary), str(index)], text=True, capture_output=True,
                              env=environment, timeout=30)

    return invoke


@pytest.fixture(scope='session')
def native_contract_factory(program_factory):
    commands = {}

    def obtain(name):
        if name in commands:
            return commands[name]
        if name in RUBY_MODES:
            commands[name] = (*ruby_command(name), str(ROOT/'tests/ruby_contract.rb'))
            return commands[name]
        runtime = 'wasm' if name.startswith('wasm-') else name
        program = program_factory(runtime)
        binary = program.directory/'native_contract'
        if name == 'rust':
            build(['rustc', '--edition=2021', '--test', '-O', '-D', 'warnings',
                   ROOT/'tests/rust_contract.rs', '-o', binary])
            command = (str(binary),)
        elif name == 'go':
            source = program.directory/'fib.go'
            tests = program.directory/'go_contract_test.go'
            shutil.copy2(SRC/'go/fib.go', source)
            shutil.copy2(ROOT/'tests/go_contract_test.go', tests)
            command = ('go', 'test', '-v', str(source), str(tests))
        elif name == 'swift':
            build(['swiftc', '-parse-as-library', '-O', '-warnings-as-errors', '-D', 'FIB_TESTING',
                   SRC/'swift/fib.swift', ROOT/'tests/swift_contract.swift', '-o', binary])
            command = (str(binary),)
        elif name == 'objc':
            build(['clang', *OBJC_FLAGS, '-DFIB_TESTING=1', ROOT/'tests/objc_contract.m', '-o', binary])
            command = (str(binary),)
        elif name == 'java':
            command = ('java', '-cp', str(program.directory), 'JavaContract')
        elif name == 'node':
            command = ('node', '--test', str(ROOT/'tests/node_contract.test.js'))
        elif name == 'fortran':
            build_fortran(program.directory, binary, ROOT/'tests/fortran_contract.f90')
            command = (str(binary),)
        elif name == 'wasm-native':
            build(['rustc', '--edition=2021', '--test', '-O', '-D', 'warnings',
                   ROOT/'tests/wasm_contract.rs', '-o', binary])
            command = (str(binary),)
        elif name == 'wasm-host':
            command = ('node', '--test', str(ROOT/'tests/wasm_contract.test.js'))
        else:
            raise ValueError('unknown native contract: '+name)
        commands[name] = command
        return command

    return obtain
