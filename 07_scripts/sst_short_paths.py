#!/usr/bin/env python3
"""Machine-local short-path junctions under C:\\SST (or SST_SHORT_ROOT).

Convenience layer separate from SP02 migration junctions in junctions.py.
Creates ``mklink /J`` links such as ``C:\\SST\\falsifiers`` →
``<workbench>/01_research/A_falsifiers``.

Commands: create, verify, status, remove.
Removal never deletes target trees.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Same directory as junctions.py when run as a script.
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import junctions as jn  # noqa: E402

DEFAULT_SHORT_ROOT = Path(r"C:\SST")

# shortcut name -> relative path under workbench root ("" = root itself)
SHORT_PATH_MAP: dict[str, str] = {
    # Research families
    "falsifiers": "01_research/A_falsifiers",
    "closures": "01_research/B_closures",
    "dynamics": "01_research/C_dynamics",
    "benchmarks": "01_research/D_benchmarks",
    "pipelines": "01_research/E_pipelines",
    "exploratory": "01_research/F_exploratory",
    # Libraries / apps / data
    "knotlibs": "02_libraries/A_knot_libraries",
    "finitecore": "02_libraries/B_finite_core",
    "matevidence": "02_libraries/C_mathematical_evidence",
    "data": "03_data",
    "apps": "05_apps",
    # Frequent tools / templates
    "frameworks": "06_templates/SST_Falsifier_Framework",
    "geometry": "04_tools/A_geometry",
    "euler": "04_tools/A_geometry/4_A004_EulerGenerator",
    "knotplot": "04_tools/A_geometry/4_A001_knotplot",
    "ridgerunner": "04_tools/A_geometry/4_A002_ridgerunner",
    "atlas": "04_tools/A_geometry/4_A003_Atlas_Adapters",
    # Workbench navigation
    "scripts": "07_scripts",
    "docs": "10_docs",
    "research": "01_research",
    "libraries": "02_libraries",
    "tools": "04_tools",
    "templates": "06_templates",
    "root": "",
}


class ShortPathError(RuntimeError):
    """User-facing short-path operation failure."""


def short_root(*, explicit: Path | None = None) -> Path:
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("SST_SHORT_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_SHORT_ROOT.resolve()


def workbench_root(*, explicit: Path | None = None) -> Path:
    if explicit is not None:
        root = Path(explicit).expanduser().resolve()
        if not (root / jn.ROOT_MARKER).is_file():
            raise ShortPathError(
                f"explicit root {root} has no {jn.ROOT_MARKER}"
            )
        return root
    env = os.environ.get("SST_WORKBENCH_ROOT")
    if env:
        root = Path(env).expanduser().resolve()
        if (root / jn.ROOT_MARKER).is_file() or root.is_dir():
            return root
        raise ShortPathError(
            f"SST_WORKBENCH_ROOT={env!r} is not an existing directory"
        )
    try:
        return jn.find_workbench_root()
    except jn.JunctionError as exc:
        raise ShortPathError(str(exc)) from exc


def resolve_target(wb_root: Path, rel: str) -> Path:
    rel = (rel or "").replace("\\", "/").strip().strip("/")
    if not rel:
        return wb_root.resolve()
    return (wb_root / rel).resolve()


def iter_entries(
    wb_root: Path, short_base: Path
) -> list[tuple[str, Path, Path]]:
    """Return (name, link_path, target_path) for each mapping entry."""
    out: list[tuple[str, Path, Path]] = []
    for name, rel in sorted(SHORT_PATH_MAP.items()):
        link = short_base / name
        target = resolve_target(wb_root, rel)
        out.append((name, link, target))
    return out


def cmd_create(
    wb_root: Path, short_base: Path, *, dry_run: bool = False
) -> int:
    errors = 0
    for name, link, target in iter_entries(wb_root, short_base):
        rel = SHORT_PATH_MAP[name] or "."
        print(f"create: {link} -> {target} ({rel})"
              f"{' (dry-run)' if dry_run else ''}")
        if dry_run:
            if not target.is_dir():
                print(f"ERROR: target missing: {target}", file=sys.stderr)
                errors += 1
            continue
        try:
            if not target.is_dir():
                raise ShortPathError(f"target missing: {target}")
            short_base.mkdir(parents=True, exist_ok=True)
            jn.create_junction(link, target)
        except (ShortPathError, jn.JunctionError) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            errors += 1
    return 1 if errors else 0


def cmd_verify(wb_root: Path, short_base: Path) -> int:
    errors = 0
    for name, link, expected in iter_entries(wb_root, short_base):
        try:
            if not expected.is_dir():
                raise ShortPathError(f"target missing: {expected}")
            if not jn.is_junction(link):
                if link.exists():
                    raise ShortPathError(
                        f"expected junction, found real path: {link}"
                    )
                raise ShortPathError(f"missing junction: {link}")
            actual = jn.junction_target(link)
            if actual != expected:
                raise ShortPathError(
                    f"wrong target for {name}: {actual} != {expected}"
                )
            print(f"ok: {link} -> {expected}")
        except (ShortPathError, jn.JunctionError) as e:
            print(f"FAIL: {e}", file=sys.stderr)
            errors += 1
    return 1 if errors else 0


def cmd_remove(
    _wb_root: Path, short_base: Path, *, dry_run: bool = False
) -> int:
    """Remove short-path junctions without touching targets."""
    errors = 0
    for name in sorted(SHORT_PATH_MAP):
        link = short_base / name
        print(f"remove: {link}{' (dry-run)' if dry_run else ''}")
        if dry_run:
            continue
        try:
            if not link.exists() and not _reparse_present(link):
                continue
            jn.remove_junction(link)
        except jn.JunctionError as e:
            print(f"ERROR: {name}: {e}", file=sys.stderr)
            errors += 1
    return 1 if errors else 0


def _reparse_present(path: Path) -> bool:
    try:
        os.lstat(path)
        return jn.is_junction(path)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def cmd_status(wb_root: Path, short_base: Path) -> int:
    print(f"short root: {short_base}")
    print(f"workbench:  {wb_root}")
    print(f"entries:    {len(SHORT_PATH_MAP)}")
    for name, link, expected in iter_entries(wb_root, short_base):
        rel = SHORT_PATH_MAP[name] or "."
        if jn.is_junction(link):
            actual = jn.junction_target(link)
            state = "ok" if actual == expected else f"WRONG->{actual}"
        elif link.exists():
            state = "REAL_DIR"
        else:
            state = "MISSING"
        target_state = "present" if expected.is_dir() else "ABSENT"
        print(f"  [{state}] {name} -> {rel} (target {target_state})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Workbench root (default: .sst-workbench-root / SST_WORKBENCH_ROOT)",
    )
    p.add_argument(
        "--short-root",
        type=Path,
        default=None,
        help=r"Short-path base (default: SST_SHORT_ROOT or C:\SST)",
    )
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("create", help="Create C:\\SST short-path junctions")
    c.add_argument("--dry-run", action="store_true")

    sub.add_parser("verify", help="Verify short-path junction targets")

    r = sub.add_parser(
        "remove", help="Remove short-path junctions (never deletes targets)"
    )
    r.add_argument("--dry-run", action="store_true")

    sub.add_parser("status", help="Show short-path junction status")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    wb = workbench_root(explicit=args.root)
    short = short_root(explicit=args.short_root)
    if args.command == "create":
        return cmd_create(wb, short, dry_run=args.dry_run)
    if args.command == "verify":
        return cmd_verify(wb, short)
    if args.command == "remove":
        return cmd_remove(wb, short, dry_run=args.dry_run)
    if args.command == "status":
        return cmd_status(wb, short)
    raise ShortPathError(f"unknown command: {args.command}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ShortPathError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
