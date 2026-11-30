"""Build with: .venv/bin/python setup_cython.py build_ext --inplace."""
from setuptools import Extension, setup
from Cython.Build import cythonize

setup(
    name="fib-cython",
    packages=[],
    py_modules=[],
    ext_modules=cythonize(
        [Extension('_fib_cython', ['_fib_cython.pyx'],
                   extra_compile_args=['-O3'])],
        compiler_directives={
            'language_level': 3,
            'boundscheck': True,
            'wraparound': False,
        },
    ),
)
