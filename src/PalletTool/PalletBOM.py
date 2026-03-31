"""
PalletBOM.py
------------
Bill of Materials (BOM) generation and CSV export.

The BOM lists each distinct timber size + cut length, tallied by count.
This is the "cut list" a carpenter would use at the timber yard.

Groups:
  - Runners:             RunnerWidth × RunnerHeight × overall_length
  - Deck planks:         DeckPlankWidth × DeckPlankThickness × InternalLength
  - Frame rails:         FrameMemberWidth × FrameMemberHeight × wall_run_length
  - Vertical posts:      FrameMemberWidth × FrameMemberHeight × InternalHeight
  - Outer skin panels:   SidePanelThickness × InternalHeight × InternalLength (per side)
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import FreeCAD as App  # type: ignore

from .PalletGeometry import PalletParams, PalletLayout, compute_layout, overall_length
from .PalletLogging import get_logger

log = get_logger(__name__)


@dataclass(frozen=True)
class BOMLine:
    description: str
    width_mm: float
    height_mm: float
    length_mm: float
    count: int
    material: str = "Timber"

    @property
    def total_length_m(self) -> float:
        return round(self.length_mm * self.count / 1000, 3)

    @property
    def volume_m3(self) -> float:
        return round(
            self.width_mm / 1000 * self.height_mm / 1000 * self.length_mm / 1000 * self.count, 4
        )


def generate_bom(obj: App.DocumentObject) -> list[BOMLine]:
    """Generate BOM lines from a Pallet FeaturePython object."""
    from .PalletFeature import PalletObject  # noqa: PLC0415

    proxy: PalletObject = obj.Proxy
    p: PalletParams = proxy._read_params(obj)
    layout: PalletLayout = compute_layout(p)

    lines: list[BOMLine] = []

    # ---- Runners ----
    if layout.runners:
        runner_len = layout.runners[0]["dy"]
        lines.append(BOMLine(
            description="Pallet Runner",
            width_mm=p.runner_width,
            height_mm=p.runner_height,
            length_mm=round(runner_len, 1),
            count=len(layout.runners),
            material="Timber",
        ))

    # ---- Deck planks ----
    if layout.deck_planks:
        plank_len = layout.deck_planks[0]["dy"]
        lines.append(BOMLine(
            description="Deck Plank",
            width_mm=p.deck_plank_width,
            height_mm=p.deck_plank_thickness,
            length_mm=round(plank_len, 1),
            count=len(layout.deck_planks),
            material="Timber",
        ))

    # ---- Side wall members (rails + posts) ----
    if p.enable_side_walls:
        # Rails run along Y (length=InternalLength), posts run in Z (InternalHeight)
        # Group by label prefix
        rail_count = sum(
            1 for b in layout.side_wall_members if "Rail" in b["label"]
        )
        post_count = sum(
            1 for b in layout.side_wall_members if "Post" in b["label"]
        )
        if rail_count:
            lines.append(BOMLine(
                description="Side Wall Horizontal Rail",
                width_mm=p.frame_member_width,
                height_mm=p.frame_member_height,
                length_mm=round(p.internal_length, 1),
                count=rail_count,
                material="Timber",
            ))
        if post_count:
            lines.append(BOMLine(
                description="Side Wall Vertical Post",
                width_mm=p.frame_member_width,
                height_mm=p.frame_member_width,
                length_mm=round(p.internal_height, 1),
                count=post_count,
                material="Timber",
            ))
        # Side skin panels
        if layout.side_wall_panels:
            lines.append(BOMLine(
                description="Side Skin Panel",
                width_mm=p.internal_height,
                height_mm=p.side_panel_thickness,
                length_mm=round(p.internal_length, 1),
                count=len(layout.side_wall_panels),
                material="Plywood/OSB",
            ))

    # ---- End wall members ----
    if p.enable_end_walls:
        rail_count = sum(
            1 for b in layout.end_wall_members if "Rail" in b["label"]
        )
        post_count = sum(
            1 for b in layout.end_wall_members if "Post" in b["label"]
        )
        if rail_count:
            lines.append(BOMLine(
                description="End Wall Horizontal Rail",
                width_mm=p.frame_member_width,
                height_mm=p.frame_member_height,
                length_mm=round(p.internal_width, 1),
                count=rail_count,
                material="Timber",
            ))
        if post_count:
            lines.append(BOMLine(
                description="End Wall Vertical Post",
                width_mm=p.frame_member_width,
                height_mm=p.frame_member_width,
                length_mm=round(p.internal_height, 1),
                count=post_count,
                material="Timber",
            ))
        if layout.end_wall_panels:
            lines.append(BOMLine(
                description="End Skin Panel",
                width_mm=p.internal_height,
                height_mm=p.side_panel_thickness,
                length_mm=round(p.internal_width, 1),
                count=len(layout.end_wall_panels),
                material="Plywood/OSB",
            ))

    log.info("BOM generated: %d line(s)", len(lines))
    return lines


def export_bom(obj: App.DocumentObject, path: str | Path) -> None:
    """Write BOM to a CSV file."""
    lines = generate_bom(obj)
    path = Path(path)

    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "Description", "Material",
            "Width (mm)", "Height (mm)", "Length (mm)",
            "Count", "Total Length (m)", "Volume (m³)",
        ])
        for ln in lines:
            writer.writerow([
                ln.description, ln.material,
                ln.width_mm, ln.height_mm, ln.length_mm,
                ln.count, ln.total_length_m, ln.volume_m3,
            ])

    log.info("BOM written to %s", path)
    return lines
