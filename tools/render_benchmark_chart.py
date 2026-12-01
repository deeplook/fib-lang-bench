#!/usr/bin/env python3
"""Render both README landscape benchmark graphics from saved raw records.

Run: uv run --no-project --python 3.15 --with matplotlib==3.11.2 python tools/render_benchmark_chart.py
"""
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

ROOT = Path(__file__).resolve().parents[1]
LABELS = {
    'asm': 'Assembly / ARM64', 'c': 'C', 'rust': 'Rust', 'go': 'Go',
    'swift': 'Swift', 'objc': 'Objective-C', 'python': 'Python',
    'node': 'JavaScript', 'java': 'Java', 'cython': 'Cython', 'wasm': 'WebAssembly',
}


def first_version(text, pattern):
    """First match of `pattern` (one group) in a recorded version string."""
    match = re.search(pattern, text or '')
    if not match:
        raise ValueError(f'no version matching {pattern!r} in {text!r}')
    return match.group(1)


def toolchain_labels(record):
    """Compiler or runtime version per entry, read from a cross-language record."""
    tools, build = record['toolchain_versions'], record['build']
    clang = 'Clang ' + first_version(tools['clang'], r'clang version (\S+)')
    rustc = first_version(tools['rust'], r'rustc (\S+)')
    node = first_version(build['node_version'], r'v(\S+)')
    return {
        'asm': clang, 'c': clang, 'objc': clang,
        'rust': 'rustc ' + rustc,
        'go': 'Go ' + first_version(tools['go'], r'go version go(\S+)'),
        'swift': 'Swift ' + first_version(tools['swift'], r'Swift version (\S+)'),
        'java': 'OpenJDK ' + first_version(build['java_version'], r'openjdk (\S+)'),
        'node': 'Node.js ' + node,
        'wasm': f'rustc {rustc} + Node.js {node}',
        'python': 'CPython ' + first_version(build['python_version'], r'Python (\S+)'),
        'cython': 'Cython ' + build['cython_version'],
    }

CROSS_LANGUAGE_RECORD = 'benchmarks/all-implementations-2026-12-01-js.json'
LUA_RECORD = 'benchmarks/lua.json'
FORTRAN_RECORD = 'benchmarks/fortran.json'
RUBY_RECORD = 'benchmarks/ruby.json'
REFERENCE = 'https://github.com/deeplook/fib-lang-bench'


def add_reference(fig, color):
    """Project link in the lower right corner of every chart."""
    fig.text(.955, .052, REFERENCE, fontsize=12, ha='right', color=color, url=REFERENCE)


def main():
    # One single-session run of all eleven base implementations.
    record = json.loads((ROOT / CROSS_LANGUAGE_RECORD).read_text())
    row = next(r for r in record['results'] if r['n'] == 50000)
    values = {name: row[name]['median_ms'] / 1000 for name in LABELS}
    labels = dict(LABELS)
    versions = toolchain_labels(record)
    runtime_path = ROOT / 'benchmarks/python-runtimes.json'
    if runtime_path.exists():
        runtime = json.loads(runtime_path.read_text())
        cli = next(r for r in runtime['cli'] if r['n'] == 50000)['implementations']
        numba_version = runtime['versions']['numba_numpy_cython'].split()[0]
        labels.update(pypy='PyPy', numba='Numba')
        versions.update(pypy='PyPy ' + first_version(runtime['versions']['pypy'], r'PyPy (\S+)'),
                        numba='Numba ' + numba_version)
        values.update(pypy=cli['pypy']['median_ms']/1000,
                      numba=cli['numba_cold']['median_ms']/1000)
    lua_path = ROOT / LUA_RECORD
    if lua_path.exists():
        lua = json.loads(lua_path.read_text())
        lua_row = next(r for r in lua['results'] if r['n'] == 50000)
        labels.update(lua='Lua', luajit='LuaJIT')
        versions.update(lua='Lua ' + first_version(lua['build']['lua_version'], r'Lua (\S+)'),
                        luajit='LuaJIT ' + first_version(lua['build']['luajit_version'], r'LuaJIT (\d+\.\d+)'))
        values.update(lua=lua_row['lua']['median_ms']/1000, luajit=lua_row['luajit']['median_ms']/1000)
    fortran_path = ROOT / FORTRAN_RECORD
    if fortran_path.exists():
        fortran = json.loads(fortran_path.read_text())
        fortran_row = next(r for r in fortran['results'] if r['n'] == 50000)
        labels.update(fortran='Fortran')
        versions.update(fortran='gfortran ' + first_version(fortran['toolchain_versions']['gfortran'],
                                                            r'(\d+\.\d+\.\d+)\s*$'))
        values.update(fortran=fortran_row['fortran']['median_ms']/1000)
    ruby_path = ROOT / RUBY_RECORD
    if ruby_path.exists():
        ruby = json.loads(ruby_path.read_text())
        ruby_row = next(r for r in ruby['results'] if r['n'] == 50000)
        ruby_version = 'Ruby ' + first_version(ruby['build']['ruby_version'], r'ruby (\S+)')
        for mode, label, suffix in (('ruby', 'Ruby', ''), ('ruby-yjit', 'Ruby + YJIT', ' --yjit'),
                                    ('ruby-zjit', 'Ruby + ZJIT', ' --zjit')):
            if mode in ruby_row:
                labels[mode] = label
                versions[mode] = ruby_version + suffix
                values[mode] = ruby_row[mode]['median_ms'] / 1000
    names = sorted(values, key=values.get)
    ink, muted, rule = '#172d3a', '#526774', '#d9e3e9'
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'svg.fonttype': 'path',
                         'svg.hashsalt': 'fib-lang-bench', 'font.size': 15})
    fig = plt.figure(figsize=(16, 9), facecolor='white')
    fig.text(.05, .954, 'BENCHMARK SNAPSHOT  /  APPLE M4', fontsize=12,
             color=muted, weight='bold')
    fig.text(.05, .885, f'Fibonacci (iter.) across {len(names)} implementations', fontsize=31,
             color=ink, weight='bold')
    fig.text(.05, .834, 'F(50,000)  /  10,450 decimal digits  /  CPU only', fontsize=17, color=muted)
    fig.text(.05, .769, 'IMPLEMENTATION', fontsize=11.5, color=muted, weight='bold')
    fig.text(.205, .769, 'COMPILER / RUNTIME', fontsize=11.5, color=muted, weight='bold')
    fig.text(.40, .769, 'ELAPSED TIME  /  LOG SCALE', fontsize=11.5, color=muted, weight='bold')
    fig.text(.865, .769, 'MEDIAN, s', fontsize=11.5, ha='right', color=muted, weight='bold')
    fig.text(.955, .769, 'TIME / ASM', fontsize=11.5, ha='right', color=muted, weight='bold')
    ax = fig.add_axes([.40, .217, .34, .526])
    ax.set_xscale('log')
    ax.set_xlim(.4, 60)
    # Smaller row text once the rows get dense (more than 16 entries).
    row_font = 15 if len(names) <= 16 else 13.5
    ax.set_ylim(len(names)-.45, -.55)
    for i, name in enumerate(names):
        color = '#1c536b'
        ax.hlines(i, .4, 60, color='#edf2f5', linewidth=1, zorder=0)
        ax.barh(i, values[name]-.4, left=.4, height=.42, color=color, zorder=3)
        # Match the figure labels exactly to the plot's actual axis transform.
        y = fig.transFigure.inverted().transform(ax.transData.transform((1, i)))[1]
        fig.text(.05, y, labels[name], va='center', fontsize=row_font, color=ink,
                 weight='bold' if name == 'asm' else 'normal')
        fig.text(.205, y, versions[name], va='center', fontsize=row_font - 2.5, color=muted)
        fig.text(.865, y, f'{values[name]:.3f}', va='center', ha='right',
                 fontsize=row_font + 1, family='DejaVu Sans Mono', color=ink)
        fig.text(.955, y, f'{values[name]/values["asm"]:.2f}x', va='center', ha='right',
                 fontsize=row_font - 1, family='DejaVu Sans Mono', color=muted)
    ax.xaxis.set_major_locator(FixedLocator([.5, 1, 2, 5, 10, 20, 50]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f'{value:g} s'))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(axis='x', labelsize=11.5, colors=muted, length=0, pad=10)
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.grid(axis='x', color=rule, linewidth=.7, zorder=1)
    fig.text(.05, .128, 'Lower is faster. Medians of 5–11 measured runs, after 1 warmup. '
             'PyPy, Numba, Lua, Fortran and Ruby from separate runs.',
             fontsize=12, color=muted)
    fig.text(.05, .090, 'Same iterative algorithm and decimal digits (Lua: tables). Numba CLI includes JIT compilation.',
             fontsize=12, color=muted)
    fig.text(.05, .052, 'Fresh-process CLI wall time includes startup, allocation, arithmetic, formatting and output.',
             fontsize=12, color=muted)
    destination = ROOT / 'docs/images'
    destination.mkdir(parents=True, exist_ok=True)
    add_reference(fig, muted)
    fig.savefig(destination / 'benchmark-landscape.svg', facecolor='white', metadata={'Date': None})
    fig.savefig(destination / 'benchmark-landscape.png', facecolor='white', dpi=180,
                metadata={'Software': 'Matplotlib'})
    plt.close(fig)
    render_teaser()
    render_python_versions()
    if (ROOT / 'benchmarks/python-runtimes.json').exists():
        render_python_runtimes()
    print('Rendered landscape charts as SVG and PNG from saved benchmark records.')


def render_teaser():
    """Lean README header chart: the eleven default entries from one session,
    plus the plain Ruby interpreter from its own record, sized for a ~880 px
    README column, without versions or footnotes. Ratios use the same assembly
    time as the full chart, so both charts show the same numbers."""
    record = json.loads((ROOT / CROSS_LANGUAGE_RECORD).read_text())
    row = next(r for r in record['results'] if r['n'] == 50000)
    labels = {'asm': 'Assembly', 'c': 'C', 'rust': 'Rust', 'go': 'Go', 'swift': 'Swift',
              'objc': 'Objective-C', 'python': 'Python', 'node': 'JavaScript', 'java': 'Java',
              'cython': 'Cython', 'wasm': 'WebAssembly'}
    values = {name: row[name]['median_ms'] / 1000 for name in labels}
    ruby_path = ROOT / RUBY_RECORD
    if ruby_path.exists():
        ruby = json.loads(ruby_path.read_text())
        ruby_row = next(r for r in ruby['results'] if r['n'] == 50000)
        labels['ruby'] = 'Ruby'
        values['ruby'] = ruby_row['ruby']['median_ms'] / 1000
    names = sorted(values, key=values.get)
    ink, muted, rule, color, accent = '#172d3a', '#526774', '#d9e3e9', '#1c536b', '#b5542c'
    fig = plt.figure(figsize=(10, 5.6), facecolor='white')
    fig.text(.05, .915, f'Same Fibonacci, same digits, {len(names)} languages', fontsize=22,
             color=ink, weight='bold')
    fig.text(.05, .855, 'F(50,000): 10,450 decimal digits, one byte each. '
             'Time relative to direct assembly source.', fontsize=12.5, color=muted)
    ax = fig.add_axes([.215, .2, .62, .6])
    # Bars in units of the assembly time, so the gridlines read as ratios.
    ratios = {name: values[name] / values['asm'] for name in names}
    lower, upper = .75, 160
    ax.set_xscale('log')
    ax.set_xlim(lower, upper)
    ax.set_ylim(len(names) - .5, -.6)
    for tick in (1, 2, 5, 10, 20, 50, 100):
        ax.axvline(tick, color=rule, linewidth=.9, zorder=1)
    for i, name in enumerate(names):
        bar = accent if name == 'asm' else color
        ratio = ratios[name]
        ax.barh(i, ratio - lower, left=lower, height=.58, color=bar, zorder=3)
        # Same formatting as the TIME / ASM column of the full chart.
        ax.text(ratio * 1.06, i, f'{ratio:.2f}x',
                va='center', fontsize=12.5, family='DejaVu Sans Mono', color=ink)
        y = fig.transFigure.inverted().transform(ax.transData.transform((1, i)))[1]
        fig.text(.05, y, labels[name], va='center', fontsize=13.5, color=ink,
                 weight='bold' if name == 'asm' else 'normal')
    ax.xaxis.set_major_locator(FixedLocator([1, 2, 5, 10, 20, 50, 100]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f'{value:g}x'))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(axis='x', labelsize=10.5, colors=muted, length=0, pad=6)
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    caption = ('Bars on a log scale. Fresh-process CLI, median of 11 runs, Apple M4. '
               'Lower is faster.')
    if 'ruby' in values:
        caption += ' Ruby from a separate session.'
    fig.text(.05, .075, caption, fontsize=10.5, color=muted)
    fig.text(.05, .03, REFERENCE, fontsize=10.5, color=muted, url=REFERENCE)
    destination = ROOT / 'docs/images'
    fig.savefig(destination / 'teaser.svg', facecolor='white', metadata={'Date': None})
    fig.savefig(destination / 'teaser.png', facecolor='white', dpi=180,
                metadata={'Software': 'Matplotlib'})
    plt.close(fig)


def render_python_versions():
    report = json.loads((ROOT / 'benchmarks/python-versions.json').read_text())
    row = next(r for r in report['results'] if r['n'] == 50000)['implementations']
    versions = report['release_selection']['python_versions']
    entries = [(version, row[version+'/python']['median_ms']/1000,
                row[version+'/cython']['median_ms']/1000) for version in versions]
    runtime = json.loads((ROOT/'benchmarks/python-runtimes.json').read_text())
    cli = next(r for r in runtime['cli'] if r['n'] == 50000)['implementations']
    entries += [('PyPy 8.0.1', cli['pypy']['median_ms']/1000, None),
                ('Numba 0.68.1', cli['numba_cold']['median_ms']/1000, None)]
    ink, muted, rule, color = '#172d3a', '#526774', '#d9e3e9', '#1c536b'
    fig = plt.figure(figsize=(16, 9), facecolor='white')
    fig.text(.05, .954, 'PYTHON VERSIONS & RUNTIMES  /  APPLE M4', fontsize=12,
             color=muted, weight='bold')
    fig.text(.05, .885, 'Fibonacci (iter.) across Python runtimes', fontsize=31,
             color=ink, weight='bold')
    fig.text(.05, .834, 'F(50,000)  /  10,450 decimal digits  /  CPU only', fontsize=17, color=muted)
    fig.text(.05, .769, 'PYTHON / RUNTIME', fontsize=11.5, color=muted, weight='bold')
    fig.text(.20, .769, 'CLI  /  SECONDS', fontsize=11.5, color=muted, weight='bold')
    fig.text(.61, .769, 'CYTHON 3.3.2  /  SECONDS', fontsize=11.5, color=muted, weight='bold')
    for variant, left, limit, ticks in [('python', .20, 65, [0, 15, 30, 45, 60]),
                                        ('cython', .61, 2.6, [0, .5, 1, 1.5, 2])]:
        ax = fig.add_axes([left, .217, .345, .526])
        ax.set_xlim(0, limit)
        ax.set_ylim(len(entries)-.45, -.55)
        for i, (version, python_seconds, cython_seconds) in enumerate(entries):
            value = python_seconds if variant == 'python' else cython_seconds
            ax.hlines(i, 0, limit, color='#edf2f5', linewidth=1, zorder=0)
            if value is not None:
                ax.barh(i, value, height=.36, color=color, zorder=3)
                ax.text(value+limit*.017, i, f'{value:.3f}', va='center', fontsize=15,
                        family='DejaVu Sans Mono', color=ink)
            else:
                ax.text(limit*.5, i, '—', va='center', fontsize=16, color=muted)
            if variant == 'python':
                y = fig.transFigure.inverted().transform(ax.transData.transform((0, i)))[1]
                fig.text(.05, y, version, va='center', fontsize=16, color=ink)
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f'{value:g} s'))
        ax.tick_params(axis='x', labelsize=11.5, colors=muted, length=0, pad=10)
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(axis='x', color=rule, linewidth=.7, zorder=1)
    fig.text(.20, .15, 'Lower is faster. Medians of 5 measured runs, after 1 warmup.',
             fontsize=12, color=muted)
    fig.text(.05, .090, 'CPython rows use pure Python. PyPy: Python 3.11.17. Numba: CPython 3.15.2, cold JIT.',
             fontsize=12, color=muted)
    fig.text(.05, .052, 'Each column has its own linear scale. A dash indicates no Cython measurement for that runtime.',
             fontsize=12, color=muted)
    destination = ROOT / 'docs/images'
    add_reference(fig, muted)
    fig.savefig(destination / 'python-versions-landscape.svg', facecolor='white', metadata={'Date': None})
    fig.savefig(destination / 'python-versions-landscape.png', facecolor='white', dpi=180,
                metadata={'Software': 'Matplotlib'})
    plt.close(fig)


def render_python_runtimes():
    report = json.loads((ROOT / 'benchmarks/python-runtimes.json').read_text())
    if report['status'] != 'complete':
        raise ValueError('runtime comparison is incomplete')
    cli = next(r for r in report['cli'] if r['n'] == 50000)['implementations']
    warm = next(r for r in report['arithmetic'] if r['n'] == 50000)['implementations']
    numba_version, _, cython_version = report['versions']['numba_numpy_cython'].split()
    pypy_version = re.search(r'PyPy ([^ ]+)', report['versions']['pypy']).group(1)
    language_version = re.search(r'Python ([^ ]+)', report['versions']['pypy']).group(1)
    variants = [('python', 'CPython / '+report['versions']['cpython'].split()[0]),
                ('pypy', 'PyPy / '+pypy_version), ('cython', 'Cython / '+cython_version),
                ('numba', 'Numba / '+numba_version)]
    ink, muted, rule, color = '#172d3a', '#526774', '#d9e3e9', '#1c536b'
    fig = plt.figure(figsize=(16, 9), facecolor='white')
    fig.text(.05, .954, 'PYTHON RUNTIME COMPARISON  /  APPLE M4', fontsize=12, color=muted, weight='bold')
    fig.text(.05, .885, 'Fibonacci (iter.): Python, PyPy, Cython, Numba', fontsize=29, color=ink, weight='bold')
    fig.text(.05, .834, 'F(50,000)  /  10,450 decimal digits  /  CPU only', fontsize=17, color=muted)
    fig.text(.05, .769, 'RUNTIME / COMPILER', fontsize=11.5, color=muted, weight='bold')
    for data, left, right, label, lower in [(cli, .30, .59, 'FRESH CLI / s', .01),
                                            (warm, .65, .955, 'WARM KERNEL / s', .01)]:
        fig.text(left, .769, label, fontsize=11.5, color=muted, weight='bold')
        ax = fig.add_axes([left, .217, .19, .526])
        ax.set_xscale('log'); ax.set_xlim(lower, 100); ax.set_ylim(3.55, -.55)
        for i, (name, title) in enumerate(variants):
            key = 'numba_cold' if data is cli and name == 'numba' else name
            value = data[key]['median_ms'] / 1000
            ax.hlines(i, lower, 100, color='#edf2f5', linewidth=1, zorder=0)
            ax.barh(i, value-lower, left=lower, height=.30, color=color, zorder=3)
            y = fig.transFigure.inverted().transform(ax.transData.transform((1, i)))[1]
            if data is cli:
                fig.text(.05, y, title, va='center', fontsize=15, color=ink)
            fig.text(right, y, f'{value:.3f}', va='center', ha='right', fontsize=16,
                     family='DejaVu Sans Mono', color=ink)
        ax.xaxis.set_major_locator(FixedLocator([.01, .1, 1, 10, 100]))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f'{value:g}'))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.tick_params(axis='x', labelsize=11.5, colors=muted, length=0, pad=10)
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(axis='x', color=rule, linewidth=.7, zorder=1)
    fig.text(.30, .15, f'Logarithmic time axes. Lower is faster. {report["runs"]} measured runs.', fontsize=12, color=muted)
    cached = cli['numba_cached']['median_ms'] / 1000
    fig.text(.05, .090, f'Numba CLI includes JIT compilation; disk-cached CLI: {cached:.3f} s. PyPy implements Python {language_version}.', fontsize=12, color=muted)
    fig.text(.05, .052, 'Warmed kernels exclude startup, compilation, explicit allocation, reset, formatting and validation.', fontsize=12, color=muted)
    destination = ROOT / 'docs/images'
    add_reference(fig, muted)
    fig.savefig(destination / 'python-runtimes-landscape.svg', facecolor='white', metadata={'Date': None})
    fig.savefig(destination / 'python-runtimes-landscape.png', facecolor='white', dpi=180,
                metadata={'Software': 'Matplotlib'})
    plt.close(fig)


if __name__ == '__main__':
    main()
