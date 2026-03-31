"""
PalletLogging.py
----------------
Structured logging helper for the FreeCAD Pallet Tool.

Sends log records to TWO sinks:
  1. A rotating file in the FreeCAD user-data directory.
  2. The FreeCAD Report View (via FreeCAD.Console.*).

Usage:
    from PalletTool.PalletLogging import get_logger
    log = get_logger(__name__)
    log.info("Recompute started")
    log.warning("Runner count clamped to 2")
    log.error("Shape fusion failed", exc_info=True)
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# FreeCAD Console handler
# ---------------------------------------------------------------------------

class _FreeCADConsoleHandler(logging.Handler):
    """Forwards log records to the FreeCAD Report View."""

    _PREFIX = "PalletTool"

    def emit(self, record: logging.LogRecord) -> None:
        try:
            import FreeCAD  # noqa: PLC0415 — optional at import time
            msg = self.format(record) + "\n"
            level = record.levelno
            if level >= logging.ERROR:
                FreeCAD.Console.PrintError(msg)
            elif level >= logging.WARNING:
                FreeCAD.Console.PrintWarning(msg)
            else:
                FreeCAD.Console.PrintMessage(msg)
        except Exception:  # noqa: BLE001
            self.handleError(record)


# ---------------------------------------------------------------------------
# Module-level setup (called once)
# ---------------------------------------------------------------------------

_INITIALIZED = False
_LOG_FILE: Path | None = None


def _get_log_dir() -> Path:
    """Return a writable directory for the log file."""
    # Try FreeCAD user data dir first
    try:
        import FreeCAD  # noqa: PLC0415
        user_dir = Path(FreeCAD.getUserAppDataDir())
    except Exception:  # noqa: BLE001
        user_dir = Path.home() / ".freecad"

    log_dir = user_dir / "Logs" / "PalletTool"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def _setup_logging() -> None:
    global _INITIALIZED, _LOG_FILE  # noqa: PLW0603

    if _INITIALIZED:
        return

    root = logging.getLogger("PalletTool")
    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)-8s] %(name)s — %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    # --- File handler (rotating, 1 MB, keep 3 backups) ---
    try:
        log_dir = _get_log_dir()
        log_path = log_dir / "pallet_tool.log"
        fh = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=1_048_576, backupCount=3, encoding="utf-8"
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        root.addHandler(fh)
        _LOG_FILE = log_path
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"PalletTool: could not open log file: {exc}\n")

    # --- FreeCAD console handler ---
    ch = _FreeCADConsoleHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    _INITIALIZED = True
    root.debug("PalletTool logging initialised. Log file: %s", _LOG_FILE)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'PalletTool' hierarchy."""
    _setup_logging()
    # Ensure the name is namespaced under PalletTool
    if not name.startswith("PalletTool"):
        name = f"PalletTool.{name}"
    return logging.getLogger(name)


def log_file_path() -> Path | None:
    """Return the path to the current log file, or None if not set."""
    _setup_logging()
    return _LOG_FILE


def set_console_level(level: int) -> None:
    """Change the minimum level forwarded to the FreeCAD Report View.

    Pass ``logging.DEBUG`` for verbose output or ``logging.INFO`` (default)
    for normal output.  The file handler always stays at DEBUG.
    """
    _setup_logging()
    root = logging.getLogger("PalletTool")
    for h in root.handlers:
        if isinstance(h, _FreeCADConsoleHandler):
            h.setLevel(level)
            return
