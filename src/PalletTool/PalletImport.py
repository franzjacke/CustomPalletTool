"""
PalletImport.py
---------------
Batch-import pallets from a tab-separated text file.

File format (UTF-8 or Windows-1250, delimiter auto-detected: ; then TAB then ,):
    # Lines starting with # are comments / headers — ignored
    Project;Part;Width;Length;Height
    ProjectA;Shelf_01;800;1200;600
    ProjectA;Shelf_02;1000;2200;4150
    ProjectB;Crate_01;2000;2200;4150

    Decimal separator: both '.' and ',' are accepted.
    Delimiter priority: semicolon > tab > comma.

Behaviour:
  - Rows are grouped by the Project column (column 0).
  - For each unique project a new FreeCAD document is created and saved as
    <output_dir>/<ProjectName>.FCStd
  - Each row within a project creates one Pallet object named from the Part
    column (column 1), with InternalWidth/Length/Height from columns 2/3/4.
  - All other pallet parameters use the current defaults from PalletFeature.
"""

from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass

from .PalletLogging import get_logger

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class ImportRow:
    project: str
    part: str
    width: float
    length: float
    height: float
    line_no: int  # for error reporting


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

def parse_import_file(path: str) -> tuple[list[ImportRow], list[str]]:
    """
    Parse a tab-separated pallet import file.

    Returns:
        rows   — list of valid ImportRow objects
        errors — list of human-readable error strings (may be empty)
    """
    rows: list[ImportRow] = []
    errors: list[str] = []

    try:
        with open(path, encoding="utf-8-sig") as fh:  # utf-8-sig strips Excel/UTF-8 BOM
            lines = fh.readlines()
    except UnicodeDecodeError:
        try:
            with open(path, encoding="cp1250") as fh:  # Windows Central-European fallback
                lines = fh.readlines()
        except OSError as exc:
            return [], [f"Cannot open file: {exc}"]
    except OSError as exc:
        return [], [f"Cannot open file: {exc}"]

    # Auto-detect delimiter from the first non-comment data line
    delimiter = _detect_delimiter(lines)
    log.debug("Import file '%s': delimiter=%r", path, delimiter)

    for line_no, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue  # skip blank lines and comments

        parts = line.split(delimiter)
        if len(parts) < 5:
            errors.append(
                f"Line {line_no}: expected 5 columns "
                f"(Project, Part, Width, Length, Height), got {len(parts)} — skipped"
            )
            continue

        project = parts[0].strip()
        part    = parts[1].strip()

        try:
            w = float(parts[2].replace(",", "."))
            l = float(parts[3].replace(",", "."))
            h = float(parts[4].replace(",", "."))
        except ValueError as exc:
            errors.append(f"Line {line_no}: invalid number — {exc} — skipped")
            continue

        if not project:
            errors.append(f"Line {line_no}: Project column is empty — skipped")
            continue
        if not part:
            errors.append(f"Line {line_no}: Part column is empty — skipped")
            continue
        if w <= 0 or l <= 0 or h <= 0:
            errors.append(f"Line {line_no}: Width/Length/Height must be > 0 — skipped")
            continue

        rows.append(ImportRow(project=project, part=part,
                               width=w, length=l, height=h, line_no=line_no))

    return rows, errors


# ---------------------------------------------------------------------------
# FreeCAD document builder
# ---------------------------------------------------------------------------

def create_pallets_from_rows(rows: list[ImportRow], output_dir: str) -> list[str]:
    """
    Group rows by project, create one FCStd file per project containing
    one Pallet object per row.

    Returns a list of paths to the saved files.
    """
    import FreeCAD as App  # noqa: PLC0415
    from .PalletFeature import PalletObject  # noqa: PLC0415

    # Group by project
    projects: dict[str, list[ImportRow]] = defaultdict(list)
    for row in rows:
        projects[row.project].append(row)

    saved_files: list[str] = []

    for project_name, project_rows in projects.items():
        safe_name = _safe_filename(project_name)
        doc_path  = os.path.join(output_dir, f"{safe_name}.FCStd")

        doc = App.newDocument(safe_name)
        log.info("Creating document '%s' with %d pallets", safe_name, len(project_rows))

        x_offset = 0.0  # accumulated X placement offset (mm)

        for row in project_rows:
            part_name = _safe_obj_name(row.part)
            obj = doc.addObject("Part::FeaturePython", part_name)
            PalletObject(obj)
            obj.InternalWidth  = row.width
            obj.InternalLength = row.length
            obj.InternalHeight = row.height

            # Place pallet shifted along X from the previous one
            obj.Placement = App.Placement(
                App.Vector(x_offset, 0.0, 0.0),
                App.Rotation(),
            )

            # Advance offset: overall X extent of this pallet + 100 mm gap
            x_offset += _overall_width(row) + 100.0

            log.debug(
                "  Added pallet '%s': %.0f × %.0f × %.0f mm  x=%.0f",
                part_name, row.width, row.length, row.height, x_offset,
            )

        doc.recompute()
        doc.saveAs(doc_path)
        App.closeDocument(doc.Name)
        saved_files.append(doc_path)
        log.info("Saved: %s", doc_path)

    return saved_files


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _detect_delimiter(lines: list[str]) -> str:
    """
    Inspect the first non-comment, non-empty data line and return the
    delimiter that produces the most columns (≥5 preferred).
    Priority order: semicolon, tab, comma.
    """
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        for sep in (";", "\t", ","):
            if len(line.split(sep)) >= 5:
                return sep
        # Fall back to whichever gives the most splits
        return max((";", "\t", ","), key=lambda s: len(line.split(s)))
    return ";"  # default if file is all comments / empty


def _overall_width(row: ImportRow) -> float:
    """
    Compute the overall X footprint (mm) of a pallet created from *row*,
    using default frame/wall settings from PalletGeometry.PalletParams.
    This is used to calculate the X offset between pallets in the same project.
    """
    from .PalletGeometry import PalletParams, overall_width  # noqa: PLC0415
    p = PalletParams(internal_width=row.width, internal_length=row.length,
                     internal_height=row.height)
    return overall_width(p)


def _safe_filename(name: str) -> str:
    """Strip characters that are invalid in file names."""
    keep = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _-.()")
    return "".join(c if c in keep else "_" for c in name).strip("_ ") or "Project"


def _safe_obj_name(name: str) -> str:
    """FreeCAD object names: alphanumeric + underscore only, must start with letter."""
    import re  # noqa: PLC0415
    safe = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if safe and safe[0].isdigit():
        safe = "P_" + safe
    return safe or "Pallet"
