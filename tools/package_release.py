#!/usr/bin/env python3
"""Build, test and verify local release archives without creating a GitHub release."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import tomllib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "fib-lang-bench"
NATIVE = ("fib", "fib_c", "fib_rust", "fib_go", "fib_swift", "fib_objc")
# Optional native entries: shipped and verified only when their compiler is
# installed (so `make -B all` has just rebuilt them), never from a stale bin/.
OPTIONAL_NATIVE = {"fib_fortran": os.environ.get("FC", "gfortran")}


def optional_native():
    return tuple(name for name, compiler in OPTIONAL_NATIVE.items()
                 if shutil.which(compiler) and (ROOT / "bin" / name).is_file())


def check_system_only_dependencies(binary):
    """Optional binaries must not depend on Homebrew dylibs (e.g. libgfortran)."""
    lines = probe(["otool", "-L", str(binary)]).splitlines()[1:]
    foreign = [line.strip() for line in lines
               if not line.strip().startswith(("/usr/lib/", "/System/Library/"))]
    if foreign:
        raise ValueError("{} links non-system libraries: {}".format(binary.name, "; ".join(foreign)))


def run(command, **kwargs):
    return subprocess.run(command, cwd=ROOT, check=True, timeout=600, **kwargs)


def probe(command):
    result = run(command, text=True, capture_output=True)
    return (result.stdout + result.stderr).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def portable_text(text):
    """Release files must not carry the build machine's user name or checkout
    location: repository paths become relative, other home paths start "~"."""
    root, home = str(ROOT), str(Path.home())
    text = text.replace(root + "/", "").replace(root, ".")
    return text.replace(home + "/", "~/").replace(home, "~")


def write_json(path, data):
    path.write_text(portable_text(json.dumps(data, indent=2)) + "\n")


def check_asset_names(publishing, release_name):
    """Every archive must carry the release name, e.g. fib-lang-bench-0.1.3-source.tar.gz."""
    for asset in sorted(publishing.iterdir()):
        if asset.name.endswith(".tar.gz") and not asset.name.startswith(release_name + "-"):
            raise ValueError("release asset {} does not start with {}".format(asset.name, release_name))


def verify_archive(archive, work, basename, python, optional=()):
    extracted = work / "extracted"
    extracted.mkdir()
    with tarfile.open(archive, "r:gz") as bundle:
        bundle.extractall(extracted, filter="data")
    directory = extracted / basename
    for line in (directory / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        if digest(directory / name) != expected:
            raise ValueError("packaged checksum mismatch: " + name)
    commands = {name: [str(directory / "bin" / name)] for name in (*NATIVE, *optional)}
    commands.update({
        "python": [str(python), str(directory / "src/python/fib.py")],
        "node": [shutil.which("node"), str(directory / "src/js/fib.js")],
        "java": [shutil.which("java"), "-cp", str(directory / "bin"), "Fib"],
        "cython": [str(python), str(directory / "src/python/fib_cython.py")],
        "wasm": [shutil.which("node"), str(directory / "src/wasm/fib_wasm.js")],
    })
    checks = []
    # Run outside the checkout so missing launcher dependencies cannot hide.
    for name, command in commands.items():
        for n in (0, 1, 10, 100, 1000, 10000):
            a, b = 0, 1
            for _ in range(n):
                a, b = b, a + b
            expected = (str(a) + "\n").encode("ascii")
            result = subprocess.run(command + [str(n)], cwd=extracted, check=True,
                                    capture_output=True, timeout=120)
            if result.stdout != expected:
                raise ValueError("packaged output mismatch: {} F({})".format(name, n))
        invalid = subprocess.run(command + ["-1"], cwd=extracted, capture_output=True, timeout=120)
        if invalid.returncode != 1 or invalid.stdout or not invalid.stderr:
            raise ValueError("packaged invalid-input contract failed: " + name)
        checks.append({"implementation": name, "indices": [0, 1, 10, 100, 1000, 10000],
                       "outputs": "matched independent oracle", "invalid_input": "passed"})
        print("Verified extracted " + name, flush=True)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"])
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if sys.platform != "darwin" or platform.machine() not in ("arm64", "x86_64"):
        parser.error("native release builds require macOS ARM64 or x86-64")
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?", args.version):
        parser.error("version must be a semantic version, for example 0.1.0")
    release_name = PROJECT + "-" + args.version
    target = "macos-" + platform.machine()
    destination = args.output_dir.absolute() / release_name
    if destination.exists():
        parser.error("release directory already exists; choose a new version or output directory")
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=ROOT,
                      capture_output=True).returncode:
        parser.error("no commits yet; commit the sources first, the source archive uses HEAD")
    if subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=ROOT).returncode:
        parser.error("commit source changes first; the source archive uses HEAD")
    if probe(["git", "ls-files", "--others", "--exclude-standard"]):
        parser.error("commit relevant new files first; untracked files would be omitted")
    commit = probe(["git", "rev-parse", "HEAD"])
    python = Path(sys.executable).absolute()
    started = datetime.now(timezone.utc).isoformat()
    (ROOT / "build").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="release-", dir=ROOT / "build"))
    print("Build workspace: " + str(work), flush=True)
    with (work / "BUILD.log").open("w") as log:
        print("Building all implementations from source", flush=True)
        run(["make", "-B", "all"], stdout=log, stderr=subprocess.STDOUT)
        subprocess.run([str(python), "setup_cython.py", "build_ext", "--inplace", "--force",
                        "--build-temp", str(ROOT / "build/cython"),
                        "--build-lib", str(ROOT / "build/cython/lib")],
                       cwd=ROOT / "src/python", check=True, timeout=600, stdout=log, stderr=subprocess.STDOUT)
    with (work / "TESTS.log").open("w") as log:
        print("Running make test", flush=True)
        run(["make", "test", "TEST_ARGS=", "TEST_REPORT=" + str(work / "TESTS.xml")],
            stdout=log, stderr=subprocess.STDOUT)
    # Preserve provenance if a source was edited during the build or tests.
    if subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=ROOT).returncode or probe(["git", "rev-parse", "HEAD"]) != commit:
        raise ValueError("sources or HEAD changed during the build; no release published")
    basename = release_name + "-" + target
    payload = work / basename
    payload.mkdir()
    extension = "_fib_cython" + sysconfig.get_config_var("EXT_SUFFIX")
    optional = optional_native()
    for program in optional:
        check_system_only_dependencies(ROOT / "bin" / program)
    for filename in (*(f"bin/{name}" for name in (*NATIVE, *optional)), "bin/fib.wasm", "bin/Fib.class",
                     "src/python/fib.py", "src/python/fib_cython.py", f"src/python/{extension}",
                     "src/python/fib_numba.py", "src/python/fib_numba_kernel.py",
                     "src/js/fib.js", "src/wasm/fib_wasm.js", "src/lua/fib.lua", "src/ruby/fib.rb", "README.md", "LICENSE"):
        (payload / filename).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / filename, payload / filename)
    for directory in ("benchmarks", "docs"):
        shutil.copytree(ROOT / directory, payload / directory)
    for filename in ("BUILD.log", "TESTS.log", "TESTS.xml"):
        text = (work / filename).read_text(errors="replace")
        (payload / filename).write_text(portable_text(text))
    (payload / "RUNNING.md").write_text(f"""# {release_name}: prebuilt {target} programs

Tested on macOS {platform.mac_ver()[0]} ({platform.machine()}). Native programs
need no C, Rust, Go or Swift compiler. Only `bin/fib` is a universal ARM64/x86-64
executable; the other native programs target {platform.machine()}.

From this directory, each example prints `55`:

```sh
./bin/fib 10
./bin/fib_c 10
./bin/fib_rust 10
./bin/fib_go 10
./bin/fib_swift 10
./bin/fib_objc 10
python3.15 src/python/fib.py 10
python3.15 src/python/fib_cython.py 10
node src/js/fib.js 10
node src/wasm/fib_wasm.js 10
java -cp bin Fib 10
```

Python and Cython need ordinary GIL-enabled CPython 3.15, tested with
{platform.python_version()}. The extension is specific to macOS {platform.machine()} and
the CPython 3.15 ABI. Node.js and Java runtimes are still needed for their
entries; Java needs JDK/JRE 21 or newer. Exact tested versions are recorded
in `RELEASE.json`. Python virtual environments and compiler installations
are not bundled. No Developer ID signing or notarization is performed.

Optional variants: run `pypy3.11 src/python/fib.py 10` with a PyPy interpreter, or
`python3.15 src/python/fib_numba.py 10` after installing Numba 0.68.1 and NumPy 2.5.5
for CPython. These extra runtimes/dependencies are not bundled. Numba
compiles locally on first use; it is not a precompiled release executable.
Lua: run `lua src/lua/fib.lua 10` (PUC Lua 5.1 or newer) or
`luajit src/lua/fib.lua 10`; neither interpreter is bundled.
Ruby (3.1 or newer): `ruby src/ruby/fib.rb 10`, `ruby --yjit src/ruby/fib.rb 10`
or `ruby --zjit src/ruby/fib.rb 10` where ZJIT exists (tested with Ruby 4.0);
Ruby is not bundled.
{"Fortran: `bin/fib_fortran 10` (gfortran, statically linked runtime; no GCC needed)." if optional else "This build has no Fortran binary (gfortran was not installed)."}

Verify the extracted files with `shasum -a 256 -c SHA256SUMS`.
`TESTS.log` is the fresh full-suite output from this release build;
`TESTS.xml` is its JUnit report, including individual parametrized cases.
`BUILD.log` records build commands. `benchmarks/` holds the saved benchmark
records. See the separate source archive to rebuild or run
the development test suite. The sources are the Git commit recorded in
`RELEASE.json` (`git_commit`).
""")
    metadata = {
        "name": PROJECT, "version": args.version, "target": target,
        "started_utc": started, "built_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": commit, "source_archive": release_name + "-source.tar.gz",
        "system": platform.platform(), "python": sys.version,
        "toolchains": {label: probe(command) for label, command in {
            "clang": ["clang", "--version"], "rust": ["rustc", "--version"],
            "go": ["go", "version"], "swift": ["swiftc", "--version"],
            "node": ["node", "--version"], "java": ["java", "--version"],
            "cython": [str(python), "-c", "import Cython; print(Cython.__version__)"],
        }.items()},
        "full_test_suite": {"command": "make test", "exit_code": 0, "log": "TESTS.log", "junit": "TESTS.xml"},
        "native_dependencies": {filename: probe(["otool", "-L", str(payload / filename)])
                                for filename in (*(f"bin/{name}" for name in (*NATIVE, *optional)),
                                                 f"src/python/{extension}")},
        "files": {str(p.relative_to(payload)): digest(p) for p in sorted(payload.rglob("*")) if p.is_file()},
    }
    write_json(payload / "RELEASE.json", metadata)
    checksums = [digest(p) + "  " + str(p.relative_to(payload))
                 for p in sorted(payload.rglob("*")) if p.is_file()]
    (payload / "SHA256SUMS").write_text("\n".join(checksums) + "\n")
    publishing = work / "assets"
    publishing.mkdir()
    archive = publishing / (basename + ".tar.gz")
    with tarfile.open(archive, "w:gz") as bundle:
        bundle.add(payload, arcname=basename)
    source = publishing / (release_name + "-source.tar.gz")
    with source.open("wb") as stream:
        run(["git", "archive", "--format=tar.gz", "--prefix=" + release_name + "/", commit], stdout=stream)
    print("Checking the extracted release archive", flush=True)
    checks = verify_archive(archive, work, basename, python, optional)
    write_json(publishing / "VERIFICATION.json", {
        "completed_utc": datetime.now(timezone.utc).isoformat(), "status": "passed",
        "archive": archive.name, "sha256": digest(archive), "git_commit": commit,
        "full_test_suite": metadata["full_test_suite"], "checks": checks,
    })
    (publishing / "SHA256SUMS").write_text("".join(
        digest(p) + "  " + p.name + "\n" for p in sorted(publishing.iterdir()) if p.is_file()))
    check_asset_names(publishing, release_name)
    destination.parent.mkdir(parents=True, exist_ok=True)
    publishing.rename(destination)
    print("Verified local release: " + str(destination), flush=True)


if __name__ == "__main__":
    main()
