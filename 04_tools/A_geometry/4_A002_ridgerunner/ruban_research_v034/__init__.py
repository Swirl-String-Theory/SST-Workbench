"""Ruban R0154 Ridgerunner Research v0.3.4 — protocol completion."""

from __future__ import annotations

import sys
from pathlib import Path

__version__ = "0.3.4"

_VENDOR = Path(__file__).resolve().parent / "vendor"
if _VENDOR.is_dir() and str(_VENDOR) not in sys.path:
    # Prefer already-installed Workbench packages; vendor is the clean-room fallback.
    sys.path.append(str(_VENDOR))
