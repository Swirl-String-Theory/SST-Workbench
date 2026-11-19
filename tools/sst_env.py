#!/usr/bin/env python3
"""SST-Workbench ENV Bootstrap v0.1.4 (Python 3.11+, stdlib only).

Loads the registry and local .env, validates selected dependency profiles,
exports a clean environment to child processes, and saves run provenance.
Never modifies the parent terminal or Windows user/system environment.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
import uuid

# Existing Workbench root marker is owned by the repository, not by this bootstrap.
# Detect it by *presence only*: do not parse, migrate, or rewrite its contents.
# In particular, the repository may use a different marker payload or a
# separate catalog schema such as catalog_schema: 1.
ROOT_MARKER = ".sst-workbench-root"
TOKEN = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}")
KEY = re.compile(r"^[A-Za-z_][A-Za-z_0-9]*$")
PROFILES = {"base", "euler", "framework", "e010", "a075", "a075_version", "app07",
            "fvi", "a065", "v048", "atlas", "knots",
            "vortexsim_arc", "pklsa_adapter", "ridgerunner", "knotplot"}


class ConfigError(Exception):
    pass


def root_from(start: Path) -> Path:
    candidate = start.resolve()
    if candidate.is_file():
        candidate = candidate.parent
    for folder in (candidate, *candidate.parents):
        if (folder / ROOT_MARKER).is_file():
            return folder
    raise ConfigError(f"Geen {ROOT_MARKER} gevonden vanaf {start}")


def parse_dotenv(path: Path) -> dict[str, str]:
    """Minimal dotenv parser; intentionally does not unescape backslashes."""
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for number, original in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = original.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            raise ConfigError(f"{path}:{number}: verwacht KEY=VALUE, niet CMD 'set'")
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if not KEY.fullmatch(key):
            raise ConfigError(f"{path}:{number}: ongeldige naam: {key!r}")
        if value.startswith(('"', "'")):
            quote = value[0]
            if len(value) < 2 or value[-1] != quote:
                raise ConfigError(f"{path}:{number}: afsluitend aanhalingsteken ontbreekt")
            value = value[1:-1]
        else:
            # Unquoted trailing comments; preserve Windows path backslashes.
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        if key in out:
            raise ConfigError(f"{path}:{number}: dubbele definitie van {key}")
        out[key] = value
    return out


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def placeholder(value: str) -> bool:
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        return True
    if any(char in value for char in ("<", ">")):
        return True
    if re.search(r"[\\/]path[\\/]to(?:[\\/]|$)", value, flags=re.IGNORECASE):
        return True
    if "v0.x.y" in value.lower() or "<path" in value.lower():
        return True
    return False


def equivalent_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


class Environment:
    def __init__(self, root: Path, inherited: dict[str, str] | None = None):
        self.root = root.resolve()
        self.inherited = dict(os.environ if inherited is None else inherited)
        self.registry_file = self.root / "config" / "env_registry.toml"
        self.dotenv_file = self.root / ".env"
        if not self.registry_file.is_file():
            raise ConfigError(f"Register ontbreekt: {self.registry_file}")
        with self.registry_file.open("rb") as f:
            self.specs = tomllib.load(f)["variables"]
        self.dotenv = parse_dotenv(self.dotenv_file)
        self.warnings: list[str] = []
        for key in self.dotenv:
            if key not in self.specs:
                self.warnings.append(f"Onbekende .env-key {key} (niet geëxporteerd)")
        self.values: dict[str, dict[str, str]] = {}
        self._build()

    def _build(self) -> None:
        raw: dict[str, str] = {}
        sources: dict[str, str] = {}
        explicit: set[str] = set()
        for key, spec in self.specs.items():
            if spec["type"] == "alias":
                continue
            if "default" in spec:
                raw[key] = str(spec["default"])
                sources[key] = "registry"
        for origin, src in (("parent-env", self.inherited), (".env", self.dotenv)):
            for key, value in src.items():
                if key in self.specs and str(value).strip() and value != "AUTO":
                    raw[key] = str(value)
                    sources[key] = origin
                    explicit.add(key)
        # AUTO selects the registry default; not an actual directory path.
        for key, value in self.dotenv.items():
            if key not in self.specs or value != "AUTO":
                continue
            if self.specs[key]["type"] == "alias":
                self.warnings.append(f"{key}=AUTO genegeerd (alias)")
                continue
            if key == "SST_WORKBENCH_ROOT":
                raw[key] = str(self.root)
                sources[key] = "root-marker"
                explicit.discard(key)
            elif "default" in self.specs[key]:
                raw[key] = str(self.specs[key]["default"])
                sources[key] = "registry/AUTO"
                explicit.discard(key)
            else:
                raw.pop(key, None)
                sources.pop(key, None)
                explicit.discard(key)
        # Root always comes from marker, never from untrusted inherited settings.
        requested_root = raw.get("SST_WORKBENCH_ROOT")
        root_conflict = (requested_root and requested_root != "AUTO"
                         and not equivalent_path(requested_root, str(self.root)))
        raw["SST_WORKBENCH_ROOT"] = str(self.root)
        sources["SST_WORKBENCH_ROOT"] = "root-marker"

        # Accept legacy alias as an override iff canonical name isn't explicitly set.
        alias_conflicts: list[tuple[str, str]] = []
        for alias, spec in self.specs.items():
            if spec["type"] != "alias":
                continue
            target = spec["target"]
            legacy = self.dotenv.get(alias, self.inherited.get(alias))
            if not legacy or legacy == "AUTO":
                continue
            # An explicit .env canonical key (even AUTO) takes precedence over
            # legacy variables inherited from the launching terminal.
            if target in self.dotenv:
                if alias in self.dotenv and not equivalent_path(
                    self._simple_expand(legacy, raw), self._simple_expand(raw[target], raw)
                ):
                    alias_conflicts.append((alias, target))
                elif alias not in self.dotenv and not equivalent_path(
                    self._simple_expand(legacy, raw), self._simple_expand(raw[target], raw)
                ):
                    self.warnings.append(
                        f"Geërfde alias {alias} wijkt af en is genegeerd: .env definieert {target}"
                    )
            elif target not in explicit:
                raw[target] = legacy
                sources[target] = f"legacy-alias:{alias}"
            elif not equivalent_path(self._simple_expand(legacy, raw),
                                     self._simple_expand(raw[target], raw)):
                alias_conflicts.append((alias, target))

        cache: dict[str, str] = {}
        resolving: set[str] = set()

        def resolve_key(key: str) -> str:
            if key in cache:
                return cache[key]
            if key in resolving:
                raise ConfigError(f"Circulaire ENV-referentie rond {key}")
            resolving.add(key)
            if key not in raw:
                raise ConfigError(f"Referentie naar niet ingestelde variabele: {key}")
            value = raw[key]

            def repl(match: re.Match[str]) -> str:
                other = match.group(1)
                if other in raw:
                    return resolve_key(other)
                if other in self.inherited:
                    return self.inherited[other]
                raise ConfigError(f"Onbekende variable ${{{other}}} in {key}")

            result = TOKEN.sub(repl, value)
            resolving.remove(key)
            cache[key] = result
            return result

        for key, spec in self.specs.items():
            if spec["type"] == "alias":
                continue
            if key not in raw:
                self.values[key] = dict(value="", status="UNSET", source="-", reason="Geen bekend pad")
                continue
            try:
                value = resolve_key(key)
                status, reason, normalized = self._validate(value, spec)
            except ConfigError as e:
                value, status, reason, normalized = str(raw[key]), "INVALID", str(e), str(raw[key])
            self.values[key] = dict(value=normalized, status=status,
                                    source=sources.get(key, "-"), reason=reason)
        if root_conflict:
            self.values["SST_WORKBENCH_ROOT"]["status"] = "CONFLICT"
            self.values["SST_WORKBENCH_ROOT"]["reason"] = (
                f"Gevraagde root {requested_root!r} wijkt af van marker {self.root}")
        for alias, target in alias_conflicts:
            self.values[target]["status"] = "CONFLICT"
            self.values[target]["reason"] = f"Tegenstrijdige waarden: {alias} en {target}"
        for alias, spec in self.specs.items():
            if spec["type"] == "alias":
                self.values[alias] = dict(self.values[spec["target"]])
                self.values[alias]["source"] = f"alias:{spec['target']}"

    @staticmethod
    def _simple_expand(value: str, raw: dict[str, str]) -> str:
        return TOKEN.sub(lambda m: raw.get(m.group(1), m.group(0)), value)

    def _validate(self, value: str, spec: dict) -> tuple[str, str, str]:
        typ = spec["type"]
        if placeholder(value):
            return "INVALID", "Placeholder of control-character in waarde", value
        if typ == "positive_int":
            try:
                integer = int(value)
            except ValueError:
                return "INVALID", "Geen geheel getal", value
            if integer < 1 or integer > 4096:
                return "INVALID", "Verwacht integer 1..4096", value
            return "READY", "", str(integer)
        if typ == "choice":
            if value not in spec["choices"]:
                return "INVALID", f"Verwacht één van: {', '.join(spec['choices'])}", value
            return "READY", "", value
        if typ == "command":
            # A configured interpreter may be a bare command or a quoted path.
            words = shlex.split(value, posix=(os.name != "nt"))
            if not words:
                return "INVALID", "Lege commandowaarde", value
            executable = words[0].strip('"')
            if not shutil.which(executable) and not Path(executable).is_file():
                return "MISSING", f"Interpreter niet gevonden: {executable}", value
            return "READY", "", value
        if typ in ("dir", "file", "output_dir"):
            # Relative file references are always relative to repo root, not the shell CWD.
            path = Path(value)
            if not path.is_absolute():
                path = self.root / path
            path = path.resolve(strict=False)
            resolved = str(path)
            if typ == "output_dir" and not path.exists():
                return "READY", "Uitvoerdirectory wordt niet automatisch aangemaakt", resolved
            if not path.exists():
                return "MISSING", "Pad bestaat niet", resolved
            if typ == "file" and not path.is_file():
                return "INVALID", "Verwacht een bestand", resolved
            if typ in ("dir", "output_dir") and not path.is_dir():
                return "INVALID", "Verwacht een directory", resolved
            version = spec.get("version")
            if version and version not in resolved:
                return "INVALID", f"Versie-indicatie {version} ontbreekt in pad; verifieer bron", resolved
            return "READY", "", resolved
        return "INVALID", f"Onbekend schema-type {typ}", value

    def required(self, profiles: list[str]) -> list[str]:
        requested = {"base", *profiles}
        unknown = requested - PROFILES
        if unknown:
            raise ConfigError(f"Onbekende profielen: {', '.join(sorted(unknown))}")
        return [key for key, spec in self.specs.items()
                if requested.intersection(spec.get("required_for", []))]

    def blocked(self, profiles: list[str]) -> list[str]:
        return [key for key in self.required(profiles)
                if self.values[key]["status"] != "READY"]

    def child_env(self) -> dict[str, str]:
        result = dict(self.inherited)
        for key in self.specs:
            result.pop(key, None)
        for key, record in self.values.items():
            if record["status"] == "READY":
                result[key] = record["value"]
        return result

    def export_report(self, profiles: list[str]) -> dict:
        return {
            "workbench_root": str(self.root),
            "profiles": sorted({"base", *profiles}),
            "blocked": self.blocked(profiles),
            "variables": self.values,
            "warnings": self.warnings,
        }


def print_doctor(e: Environment, profiles: list[str], as_json: bool) -> int:
    report = e.export_report(profiles)
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"SST-Workbench ENV doctor | root: {e.root}")
        print(f"Profielen: {', '.join(report['profiles'])}")
        print(f"{'STATUS':<10} {'VARIABELE':<31} {'HERKOMST':<30} WAARDE / REDEN")
        print("-" * 115)
        for key, v in e.values.items():
            reason = f" [{v['reason']}]" if v["reason"] else ""
            print(f"{v['status']:<10} {key:<31} {v['source']:<30} {v['value']}{reason}")
        for warning in report["warnings"]:
            print(f"WAARSCHUWING: {warning}")
        if report["blocked"]:
            print("BLOCKED voor gekozen profielen: " + ", ".join(report["blocked"]))
        else:
            print("READY voor gekozen profielen. Dit is GEEN simulatie-/validatie-PASS.")
    return 2 if report["blocked"] else 0


def init_dotenv(e: Environment, sync: bool = False) -> int:
    """Create local .env or append missing template keys without rewriting existing values."""
    template = e.root / ".env.example"
    if not template.exists():
        raise ConfigError(f"Geen .env.example: {template}")
    if not e.dotenv_file.exists():
        shutil.copyfile(template, e.dotenv_file)
        print(f"Aangemaakt: {e.dotenv_file}")
        return 0
    if not sync:
        print(f".env bestaat al, niets overschreven: {e.dotenv_file}")
        return 0
    existing = parse_dotenv(e.dotenv_file)
    suggestions = parse_dotenv(template)
    additions = [(key, val) for key, val in suggestions.items() if key not in existing]
    if not additions:
        print(f".env is actueel; geen wijzigingen: {e.dotenv_file}")
        return 0
    # Append only: retain original file bytes, comments, manual overrides and ordering.
    with e.dotenv_file.open("rb") as stream:
        stream.seek(0, 2)
        size = stream.tell()
        if size:
            stream.seek(-1, 2)
            last_byte = stream.read(1)
        else:
            last_byte = b""
    prefix = b"" if not size or last_byte in (b"\n", b"\r") else b"\n"
    payload = "# Toegevoegd door SST ENV init --sync (bestaande waarden blijven behouden)\n"
    payload += "".join(f"{key}={value}\n" for key, value in additions)
    with e.dotenv_file.open("ab") as stream:
        stream.write(prefix + payload.encode("utf-8"))
    print(f".env aangevuld met {len(additions)} ontbrekende sleutel(s): "
          + ", ".join(key for key, _ in additions))
    return 0


def snapshot_path(e: Environment) -> Path:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = e.root / ".sst" / "env_runs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{now}_{uuid.uuid4().hex[:8]}.json"


def write_snapshot(e: Environment, profiles: list[str], command: list[str], path: Path,
                   returncode: int | None, error: str | None = None) -> None:
    report = e.export_report(profiles)
    report.update({
        "bootstrap_version": "v0.1.4",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": command,
        "exit_code": returncode,
        "execution_error": error,
        "result_note": "Process exit code is not a science validation gate result",
        "registry_sha256": sha256_file(e.registry_file),
        "file_sha256": {key: sha256_file(Path(v["value"]))
                        for key, v in e.values.items()
                        if e.specs[key]["type"] == "file" and v["status"] == "READY"},
    })
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def prepare_command(e: Environment, argv: list[str]) -> list[str]:
    if argv and argv[0] == "--":
        argv = argv[1:]
    if not argv:
        raise ConfigError("Geef een commando op na '--', bv. exec --profile euler -- python script.py")
    if argv[0] in ("python", "@python"):
        configured = e.values["SST_PYTHON"]
        if configured["status"] != "READY":
            raise ConfigError("SST_PYTHON niet uitvoerbaar")
        prefix = shlex.split(configured["value"], posix=(os.name != "nt"))
        prefix = [part.strip('"') for part in prefix]
        argv = prefix + argv[1:]
    return argv


def exec_child(e: Environment, profiles: list[str], argv: list[str], do_shell: bool) -> int:
    blocked = e.blocked(profiles)
    if blocked:
        for key in blocked:
            v = e.values[key]
            print(f"BLOCKED {key}: {v['status']} {v['reason']} -> {v['value']}", file=sys.stderr)
        print("Voer 'run.cmd doctor --profile ...' uit en herstel .env/bronpaden.", file=sys.stderr)
        return 2
    command = ([os.environ.get("COMSPEC", "cmd.exe"), "/K"]
               if do_shell and os.name == "nt" else prepare_command(e, argv))
    if do_shell and os.name != "nt":
        raise ConfigError("'shell' is alleen beschikbaar onder Windows")
    path = snapshot_path(e)
    write_snapshot(e, profiles, command, path, returncode=None)
    print(f"ENV provenance: {path}", file=sys.stderr, flush=True)
    try:
        outcome = subprocess.run(command, env=e.child_env(), cwd=Path.cwd(), check=False)
        write_snapshot(e, profiles, command, path, returncode=outcome.returncode)
        return outcome.returncode
    except OSError as exc:
        write_snapshot(e, profiles, command, path, returncode=127, error=str(exc))
        print(f"Uitvoerfout: {exc}", file=sys.stderr)
        return 127


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SST-Workbench centraal ENV-bootstrap (geen terminal-set nodig)")
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init", help="Maak .env aan; --sync voegt ontbrekende keys toe")
    init.add_argument("--sync", action="store_true", help="Voeg ontbrekende templatekeys toe zonder bestaande waarden te wijzigen")
    doc = sub.add_parser("doctor", help="Toon beschikbare, ontbrekende en ongeldige configuratie")
    doc.add_argument("--profile", action="append", default=[], choices=sorted(PROFILES - {"base"}))
    doc.add_argument("--json", action="store_true", help="Machineleesbaar rapport")
    get = sub.add_parser("get", help="Druk de gevalideerde waarde van één variabele af")
    get.add_argument("key")
    for action in ("exec", "shell"):
        p = sub.add_parser(action, help="Start child-proces met geïsoleerde ENV")
        p.add_argument("--profile", action="append", default=[], choices=sorted(PROFILES - {"base"}))
        if action == "exec":
            p.add_argument("command", nargs=argparse.REMAINDER, help="Na '--': uitvoerbaar bestand en argumenten")
    args = parser.parse_args(argv)
    root = root_from(Path(__file__).resolve())
    e = Environment(root)
    if args.action == "init":
        return init_dotenv(e, sync=args.sync)
    if args.action == "doctor":
        return print_doctor(e, args.profile, args.json)
    if args.action == "get":
        if args.key not in e.values:
            raise ConfigError(f"Onbekende variabele: {args.key}")
        record = e.values[args.key]
        if record["status"] != "READY":
            raise ConfigError(f"{args.key}: {record['status']}: {record['reason']}")
        print(record["value"])
        return 0
    if args.action == "exec":
        return exec_child(e, args.profile, args.command, do_shell=False)
    if args.action == "shell":
        return exec_child(e, args.profile, [], do_shell=True)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ConfigError, OSError, ValueError, KeyError) as error:
        print(f"SST ENV ERROR: {error}", file=sys.stderr)
        sys.exit(2)
