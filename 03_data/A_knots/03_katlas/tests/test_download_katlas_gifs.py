"""Offline unit tests for download_katlas_gifs (no network)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from download_katlas_gifs import (  # noqa: E402
    TABLES,
    dest_path,
    download_file,
    download_table,
    extract_gif_urls,
    gif_basename,
    write_manifest,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_gif_basename():
    assert gif_basename("https://katlas.org/images/c/cb/3_1.gif") == "3_1.gif"
    assert gif_basename("/images/2/2f/L2a1.gif") == "L2a1.gif"


def test_dest_path_layout():
    p = dest_path(Path("gifs"), "rolfsen", "https://katlas.org/images/c/cb/3_1.gif")
    assert p == Path("gifs") / "rolfsen" / "3_1.gif"


def test_extract_rolfsen_filters_chrome_and_bad_names():
    html = (FIXTURES / "rolfsen_sample.html").read_text(encoding="utf-8")
    urls = extract_gif_urls(html, TABLES["rolfsen"].url, TABLES["rolfsen"].name_re)
    names = [gif_basename(u) for u in urls]
    assert names == ["0_1.gif", "3_1.gif", "4_1.gif"]
    assert all(u.startswith("https://katlas.org/") for u in urls)


def test_extract_ht11_filters_k12_and_noise():
    html = (FIXTURES / "ht11_sample.html").read_text(encoding="utf-8")
    urls = extract_gif_urls(html, TABLES["ht11"].url, TABLES["ht11"].name_re)
    names = [gif_basename(u) for u in urls]
    assert names == ["K11a1.gif", "K11a2.gif", "K11n1.gif"]


def test_extract_links_dedupes_and_filters():
    html = (FIXTURES / "links_sample.html").read_text(encoding="utf-8")
    urls = extract_gif_urls(html, TABLES["links"].url, TABLES["links"].name_re)
    names = [gif_basename(u) for u in urls]
    assert names == ["L2a1.gif", "L4a1.gif", "L6n1.gif"]


def test_download_file_skip_existing(tmp_path: Path):
    dest = tmp_path / "rolfsen" / "3_1.gif"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"GIF89a-existing")
    session = requests.Session()
    try:
        status = download_file(
            session,
            "https://katlas.org/images/c/cb/3_1.gif",
            dest,
            force=False,
        )
    finally:
        session.close()
    assert status == "skip"
    assert dest.read_bytes() == b"GIF89a-existing"


def test_download_table_offline_writes_stats_without_fetching_gifs(tmp_path: Path):
    """With delay 0 and a broken session URL path, page html is injected; GIF GETs fail."""
    html = (FIXTURES / "rolfsen_sample.html").read_text(encoding="utf-8")
    session = requests.Session()
    # Point GIF hosts at an unused local port so downloads fail fast without DNS.
    session.mount("https://", _FailAdapter())
    try:
        stats = download_table(
            session,
            TABLES["rolfsen"],
            tmp_path,
            force=False,
            delay_s=0.0,
            html=html,
        )
    finally:
        session.close()
    assert stats["found_count"] == 3
    assert stats["gifs"] == ["0_1.gif", "3_1.gif", "4_1.gif"]
    assert stats["fail"] == 3
    assert stats["ok"] == 0
    assert set(stats["failed_names"]) == {"0_1.gif", "3_1.gif", "4_1.gif"}


def test_write_manifest(tmp_path: Path):
    tables = [
        {
            "key": "rolfsen",
            "url": TABLES["rolfsen"].url,
            "expected_count": 250,
            "found_count": 3,
            "ok": 1,
            "skip": 1,
            "fail": 1,
            "failed_names": ["4_1.gif"],
            "gifs": ["0_1.gif", "3_1.gif", "4_1.gif"],
        }
    ]
    path = write_manifest(tmp_path, tables)
    assert path.name == "DOWNLOAD_MANIFEST.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema"] == "SST-KATLAS-GIF-DOWNLOAD-MANIFEST-1.0"
    assert data["totals"] == {"found": 3, "ok": 1, "skip": 1, "fail": 1}
    assert data["tables"][0]["key"] == "rolfsen"


class _FailAdapter(requests.adapters.BaseAdapter):
    """Adapter that always fails; used to avoid real network in offline tests."""

    def send(self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):
        raise requests.exceptions.ConnectionError(f"offline test block: {request.url}")

    def close(self):
        return None
