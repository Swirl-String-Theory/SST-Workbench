"""Launcher-only dependency check; no scientific gates are evaluated."""
import argparse
import importlib
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--interpreter-only", action="store_true")
    a = p.parse_args()
    print(f"[ENV] sys.executable={sys.executable}")
    print(f"[ENV] sys.prefix={sys.prefix}; base_prefix={sys.base_prefix}")
    print(f"[ENV] Python {sys.version.split()[0]}")
    if Path(sys.prefix).resolve() == Path(sys.base_prefix).resolve():
        print("[BLOCKED] Interpreter is not a virtual environment. No global fallback.")
        return 2
    if sys.version_info < (3, 11):
        print("[BLOCKED] Python >= 3.11 required (3.14 is the original baseline).")
        return 2
    if a.interpreter_only:
        return 0
    missing = []
    for name in ("numpy", "scipy", "matplotlib.pyplot", "jsonschema", "pybind11", "setuptools", "wheel"):
        try:
            mod = importlib.import_module(name)
            print(f"[ENV] {name}: import OK ({getattr(mod, '__file__', None)})")
        except Exception as exc:
            missing.append(name)
            print(f"[BLOCKED] {name}: {type(exc).__name__}: {exc}")
    if missing:
        print("[BLOCKED] Dependency check failed. Run run_00_install.cmd using the same interpreter, then retry.")
        return 2
    print("[ENV] READY (dependency imports only; no scientific or GPU validation).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
