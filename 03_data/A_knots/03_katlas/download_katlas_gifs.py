#!/usr/bin/env python3
"""Download Knot Atlas table GIFs from katlas.org wiki table pages.

Fetches the Rolfsen, Hoste–Thistlethwaite K11, and Thistlethwaite Link table
pages, collects diagram <img> .gif URLs, and saves them under
gifs/<table>/<Name>.gif (skip-if-exists by default).

Usage
-----
  python download_katlas_gifs.py
  python download_katlas_gifs.py --table rolfsen --out gifs --force
  python download_katlas_gifs.py --delay 0.5
"""
from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote, urljoin, urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as e:  # pragma: no cover
    raise SystemExit(
        "download_katlas_gifs.py requires requests and beautifulsoup4\n"
        f"  pip install requests beautifulsoup4\n({e})"
    ) from e

TIMEOUT = 60
USER_AGENT = "SST-Workbench-Katlas-GIF/1.0 (+local research archive)"
DEFAULT_DELAY_S = 0.25
MANIFEST_NAME = "DOWNLOAD_MANIFEST.json"


@dataclass(frozen=True)
class TableSpec:
    key: str
    url: str
    name_re: re.Pattern[str]
    expected_count: int


TABLES: dict[str, TableSpec] = {
    "rolfsen": TableSpec(
        key="rolfsen",
        url="https://katlas.org/wiki/The_Rolfsen_Knot_Table",
        name_re=re.compile(r"^\d+_\d+\.gif$", re.IGNORECASE),
        expected_count=250,
    ),
    "ht11": TableSpec(
        key="ht11",
        url="https://katlas.org/wiki/The_Hoste-Thistlethwaite_Knot_Table_K11a1-K11n185",
        name_re=re.compile(r"^K11[an]\d+\.gif$", re.IGNORECASE),
        expected_count=552,
    ),
    "links": TableSpec(
        key="links",
        url="https://katlas.org/wiki/The_Thistlethwaite_Link_Table_L2a1-L11n459",
        name_re=re.compile(r"^L\d+[an]\d+\.gif$", re.IGNORECASE),
        expected_count=1424,
    ),
}

TABLE_KEYS = tuple(TABLES.keys())


def gif_basename(url: str) -> str:
    return Path(unquote(urlparse(url).path)).name


def dest_path(out_root: Path, table_key: str, file_url: str) -> Path:
    return out_root / table_key / gif_basename(file_url)


def extract_gif_urls(html: str, page_url: str, name_re: re.Pattern[str]) -> list[str]:
    """Collect absolute .gif img URLs whose basename matches name_re (unique, stable order)."""
    soup = BeautifulSoup(html, "html.parser")
    found: list[str] = []
    seen: set[str] = set()
    for img in soup.find_all("img"):
        raw = (img.get("src") or "").strip()
        if not raw:
            continue
        full = urljoin(page_url, raw)
        name = gif_basename(full)
        if not name.lower().endswith(".gif"):
            continue
        if not name_re.match(name):
            continue
        if full in seen:
            continue
        seen.add(full)
        found.append(full)
    return found


def fetch_text(session: requests.Session, url: str) -> str:
    r = session.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    return r.text


def download_file(
    session: requests.Session,
    file_url: str,
    dest: Path,
    *,
    force: bool = False,
) -> str:
    """Download one file. Returns 'skip' | 'ok'."""
    if dest.exists() and not force:
        return "skip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with session.get(file_url, stream=True, timeout=TIMEOUT) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 15):
                    if chunk:
                        f.write(chunk)
            tmp.replace(dest)
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
    return "ok"


def _empty_table_stats(spec: TableSpec) -> dict:
    return {
        "key": spec.key,
        "url": spec.url,
        "expected_count": spec.expected_count,
        "found_count": 0,
        "ok": 0,
        "skip": 0,
        "fail": 0,
        "failed_names": [],
        "gifs": [],
    }


def download_table(
    session: requests.Session,
    spec: TableSpec,
    out_root: Path,
    *,
    force: bool = False,
    delay_s: float = DEFAULT_DELAY_S,
    html: str | None = None,
) -> dict:
    """Download one table's GIFs. Pass html= to skip the network fetch (tests)."""
    stats = _empty_table_stats(spec)
    try:
        page_html = html if html is not None else fetch_text(session, spec.url)
    except Exception as e:
        print(f"[WARN] Could not fetch {spec.url}: {e}")
        stats["fail"] += 1
        stats["failed_names"].append(f"<page:{spec.key}>")
        return stats

    urls = extract_gif_urls(page_html, spec.url, spec.name_re)
    stats["found_count"] = len(urls)
    stats["gifs"] = sorted(gif_basename(u) for u in urls)
    print(
        f"[TABLE] {spec.key}: found={len(urls)} expected={spec.expected_count} "
        f"from {spec.url}"
    )

    for file_url in urls:
        dest = dest_path(out_root, spec.key, file_url)
        name = gif_basename(file_url)
        try:
            print(f"[GET] {file_url} -> {dest}")
            status = download_file(session, file_url, dest, force=force)
            stats[status] = stats.get(status, 0) + 1
            if status == "skip":
                print("      (skip exists)")
        except Exception as e:
            print(f"[WARN] Could not download {file_url}: {e}")
            stats["fail"] += 1
            stats["failed_names"].append(name)
        if delay_s > 0:
            time.sleep(delay_s)

    return stats


def write_manifest(out_root: Path, table_stats: Iterable[dict]) -> Path:
    tables = list(table_stats)
    payload = {
        "schema": "SST-KATLAS-GIF-DOWNLOAD-MANIFEST-1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "out_root": str(out_root.resolve()),
        "tables": tables,
        "totals": {
            "found": sum(t["found_count"] for t in tables),
            "ok": sum(t["ok"] for t in tables),
            "skip": sum(t["skip"] for t in tables),
            "fail": sum(t["fail"] for t in tables),
        },
    }
    out_root.mkdir(parents=True, exist_ok=True)
    path = out_root / MANIFEST_NAME
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def crawl(
    out_root: str | Path = "gifs",
    *,
    tables: Iterable[str] = TABLE_KEYS,
    force: bool = False,
    delay_s: float = DEFAULT_DELAY_S,
    session: requests.Session | None = None,
) -> dict:
    """Download selected Katlas table GIFs into out_root/<table>/."""
    out = Path(out_root)
    keys = list(tables)
    for key in keys:
        if key not in TABLES:
            raise ValueError(f"Unknown table key: {key!r} (choose from {TABLE_KEYS})")

    own_session = session is None
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": USER_AGENT})

    all_stats: list[dict] = []
    try:
        for key in keys:
            all_stats.append(
                download_table(
                    session,
                    TABLES[key],
                    out,
                    force=force,
                    delay_s=delay_s,
                )
            )
    finally:
        if own_session:
            session.close()

    manifest_path = write_manifest(out, all_stats)
    totals = {
        "found": sum(t["found_count"] for t in all_stats),
        "ok": sum(t["ok"] for t in all_stats),
        "skip": sum(t["skip"] for t in all_stats),
        "fail": sum(t["fail"] for t in all_stats),
    }
    print(
        f"[DONE] found={totals['found']} ok={totals['ok']} "
        f"skip={totals['skip']} fail={totals['fail']} manifest={manifest_path}"
    )
    return {"tables": all_stats, "totals": totals, "manifest": str(manifest_path)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent / "gifs"),
        help="Output root (default: ./gifs next to this script)",
    )
    p.add_argument(
        "--table",
        choices=[*TABLE_KEYS, "all"],
        default="all",
        help="Which table to download (default: all)",
    )
    p.add_argument("--force", action="store_true", help="Re-download even if file exists")
    p.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_S,
        help="Delay between GIF requests (s)",
    )
    args = p.parse_args(argv)
    keys = list(TABLE_KEYS) if args.table == "all" else [args.table]
    crawl(args.out, tables=keys, force=args.force, delay_s=args.delay)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
