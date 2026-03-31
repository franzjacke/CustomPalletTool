"""
PalletGeometry.py
-----------------
Pure-Python geometry computation layer for the Pallet Tool.

This module contains ONLY math/layout logic — no FreeCAD imports.
This makes it fully unit-testable without a FreeCAD installation.

All values are in millimetres.
All returned dictionaries describe rectangular boxes as:
    {"x": float, "y": float, "z": float,   # origin corner (min point)
     "dx": float, "dy": float, "dz": float} # extents

Coordinate system
-----------------
  X → InternalWidth  direction (left → right)
  Y → InternalLength direction (front → back)
  Z → Height         direction (up)

  Origin (0, 0, 0) = bottom-left-front corner of the INTERNAL cavity
  (i.e., the top surface of the deck planks at that corner).

  The pallet base (runners + deck planks) occupies negative Z.
  Side-wall frames and panels occupy the full Z range [0, InternalHeight].
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal


# ---------------------------------------------------------------------------
# Parameter dataclass (mirrors FreeCAD properties, but plain Python)
# ---------------------------------------------------------------------------

@dataclass
class PalletParams:
    # Internal cavity
    internal_width: float = 2000.0   # X
    internal_length: float = 2200.0  # Y
    internal_height: float = 4150.0  # Z (wall height above deck)

    # Runners (bottom layer, below deck, run along Y)
    runner_width: float = 50.0     # X cross-section
    runner_height: float = 100.0   # Z cross-section
    runner_count: int = 3

    # Deck planks (run along Y, stacked in X, sit on top of runners)
    deck_plank_width: float = 100.0      # X
    deck_plank_thickness: float = 50.0   # Z
    deck_plank_gap: float = 8.0
    deck_full_coverage: bool = True      # False → use deck_plank_count
    deck_plank_count: int = 0            # used only when deck_full_coverage=False

    # Side walls (left/right — parallel to Y-Z plane)
    enable_side_walls: bool = True
    # End walls (front/back — parallel to X-Z plane)
    enable_end_walls: bool = False
    # Top cover (lid)
    enable_cover: bool = True

    # Frame timber (used for top/bottom rail + vertical posts)
    frame_member_width: float = 50.0    # cross-section in the wall-thickness dir
    frame_member_height: float = 50.0   # cross-section in Z (= member depth)

    # Reinforcement vertical posts spacing (c/c along wall length)
    reinforcement_spacing: float = 1200.0

    # Outer panel skin
    side_panel_thickness: float = 15.0


# ---------------------------------------------------------------------------
# Derived dimension helpers
# ---------------------------------------------------------------------------

def overall_width(p: PalletParams) -> float:
    """Total external width including side-wall frames + panels."""
    wall_thickness = (
        p.frame_member_width + p.side_panel_thickness
        if p.enable_side_walls else 0.0
    )
    return p.internal_width + 2 * wall_thickness


def overall_length(p: PalletParams) -> float:
    """Total external length including end-wall frames + panels."""
    wall_thickness = (
        p.frame_member_width + p.side_panel_thickness
        if p.enable_end_walls else 0.0
    )
    return p.internal_length + 2 * wall_thickness


def deck_z_bottom(p: PalletParams) -> float:
    """Z coordinate of the bottom face of the deck planks (= top of runners)."""
    return -p.deck_plank_thickness


def runner_z_bottom(p: PalletParams) -> float:
    """Z coordinate of the bottom face of the runners (= floor level)."""
    return -p.deck_plank_thickness - p.runner_height


# ---------------------------------------------------------------------------
# Runner layout
# ---------------------------------------------------------------------------

def compute_runner_boxes(p: PalletParams) -> list[dict]:
    """
    Return bounding boxes for all runners.

    Runners span the full external Y length (overall_length) and are
    distributed evenly across the internal width in X.
    """
    runner_y_start = -(p.frame_member_width + p.side_panel_thickness) if p.enable_end_walls else 0.0
    runner_length = overall_length(p)

    n = max(2, p.runner_count)
    if n == 1:
        x_positions = [p.internal_width / 2 - p.runner_width / 2]
    else:
        step = p.internal_width / (n - 1)
        x_positions = [i * step - p.runner_width / 2 for i in range(n)]

    z_bot = runner_z_bottom(p)
    boxes = []
    for xp in x_positions:
        boxes.append({
            "x": xp,
            "y": runner_y_start,
            "z": z_bot,
            "dx": p.runner_width,
            "dy": runner_length,
            "dz": p.runner_height,
            "label": "Runner",
        })
    return boxes


# ---------------------------------------------------------------------------
# Deck plank layout
# ---------------------------------------------------------------------------

def compute_deck_plank_boxes(p: PalletParams) -> list[dict]:
    """
    Return bounding boxes for deck planks.

    Planks run along Y (internal length), are spaced in X.
    Origin of plank 0 starts at X=0 (inner face of left wall / start of cavity).
    """
    available_x = p.internal_width

    if p.deck_full_coverage:
        # Fill the width: how many planks fit?
        unit = p.deck_plank_width + p.deck_plank_gap
        n = max(1, int(available_x / unit))
        # Re-centre: distribute evenly
        total_plank_span = n * p.deck_plank_width + (n - 1) * p.deck_plank_gap
        x_start_offset = (available_x - total_plank_span) / 2.0
    else:
        n = max(1, p.deck_plank_count)
        total_plank_span = n * p.deck_plank_width + (n - 1) * p.deck_plank_gap
        x_start_offset = (available_x - total_plank_span) / 2.0

    z_bot = deck_z_bottom(p)
    boxes = []
    for i in range(n):
        xp = x_start_offset + i * (p.deck_plank_width + p.deck_plank_gap)
        boxes.append({
            "x": xp,
            "y": 0.0,
            "z": z_bot,
            "dx": p.deck_plank_width,
            "dy": p.internal_length,
            "dz": p.deck_plank_thickness,
            "label": f"DeckPlank_{i}",
        })
    return boxes


# ---------------------------------------------------------------------------
# Side-wall frame layout  (Left wall at X = -wall_thick, Right at X = InternalWidth)
# ---------------------------------------------------------------------------

def _wall_post_positions(wall_length: float, p: PalletParams) -> list[float]:
    """
    Compute positions of vertical posts within a wall of given length.
    Posts are centred on their position.
    First and last positions are at 0 and wall_length (corners).
    Interior posts are at up to reinforcement_spacing c/c.
    """
    n_gaps = math.ceil(wall_length / p.reinforcement_spacing)
    n_interior = n_gaps - 1
    positions = [0.0]
    if n_interior > 0:
        step = wall_length / n_gaps
        for i in range(1, n_interior + 1):
            positions.append(i * step)
    positions.append(wall_length)
    return positions


def compute_side_wall_members(
    p: PalletParams,
    side: Literal["left", "right"],
) -> list[dict]:
    """
    Return all member boxes for one side wall (left or right).

    A side wall consists of:
      - Bottom horizontal rail (at Z = 0, running full internal_length in Y)
      - Top horizontal rail    (at Z = InternalHeight - FrameMemberHeight)
      - Vertical posts at reinforcement_spacing along Y

    Corner posts at Y=0 and Y=internal_length are skipped when end walls are
    enabled — the end wall corner posts cover those junctions, avoiding overlap.

    X origin of the wall frame:
      left:  X = -(frame_member_width + side_panel_thickness)
      right: X = InternalWidth + side_panel_thickness
    """
    fw = p.frame_member_width    # wall thickness in X
    fh = p.frame_member_height   # member height in Z
    wall_len = p.internal_length  # side walls span the internal length

    if side == "left":
        x0 = -(p.side_panel_thickness + fw)
    else:
        x0 = p.internal_width + p.side_panel_thickness

    # Frame starts at top of runners (bottom of deck planks), not at deck top.
    z_base = deck_z_bottom(p)      # = -deck_plank_thickness
    post_dz = p.internal_height - z_base  # full height from runner-top to wall top

    boxes = []

    # Bottom rail — sits at top of runners
    boxes.append({
        "x": x0, "y": 0.0, "z": z_base,
        "dx": fw, "dy": wall_len, "dz": fh,
        "label": f"SideWall_{side}_BottomRail",
    })

    # Top rail
    boxes.append({
        "x": x0, "y": 0.0, "z": p.internal_height - fh,
        "dx": fw, "dy": wall_len, "dz": fh,
        "label": f"SideWall_{side}_TopRail",
    })

    # Vertical posts along Y.
    # Skip corner posts (first and last) when end walls are present —
    # those corners are structurally covered by the end wall corner posts.
    post_y_positions = _wall_post_positions(wall_len, p)
    n_posts = len(post_y_positions)
    for i, yp in enumerate(post_y_positions):
        if p.enable_end_walls and (i == 0 or i == n_posts - 1):
            continue  # end wall provides the corner post here
        boxes.append({
            "x": x0,
            "y": yp - fw / 2,
            "z": z_base,
            "dx": fw,
            "dy": fw,
            "dz": post_dz,
            "label": f"SideWall_{side}_Post_{i}",
        })

    return boxes


def compute_side_wall_panel(
    p: PalletParams,
    side: Literal["left", "right"],
) -> dict:
    """
    Return the bounding box for the outer skin panel of a side wall.

    When end walls are also enabled the panel is extended in Y to cover the
    full overall_length, closing the corner gaps between the two wall systems.
    """
    pt = p.side_panel_thickness

    if side == "left":
        x0 = -(p.frame_member_width + pt)
    else:
        x0 = p.internal_width + p.frame_member_width

    # Panel Y extent: stretch to overall_length when end walls close the corners
    if p.enable_end_walls:
        y0 = -(p.frame_member_width + pt)
        panel_dy = overall_length(p)
    else:
        y0 = 0.0
        panel_dy = p.internal_length

    z_base = deck_z_bottom(p)
    return {
        "x": x0,
        "y": y0,
        "z": z_base,
        "dx": pt,
        "dy": panel_dy,
        "dz": p.internal_height - z_base,
        "label": f"SideWall_{side}_Panel",
    }


# ---------------------------------------------------------------------------
# End-wall frame layout  (Front at Y=0, Back at Y=InternalLength)
# ---------------------------------------------------------------------------

def compute_end_wall_members(
    p: PalletParams,
    end: Literal["front", "back"],
) -> list[dict]:
    """
    Return member boxes for a front or back end wall.

    When side walls are also enabled, the horizontal rails are extended in X
    to span overall_width, so end walls fully close the corners.
    Corner posts (at X=0 and X=internal_width) are skipped when side walls are
    present — the side wall corner posts cover those junctions.
    """
    fw = p.frame_member_width
    fh = p.frame_member_height

    if end == "front":
        y0 = -(p.side_panel_thickness + fw)
    else:
        y0 = p.internal_length + p.side_panel_thickness

    # Rail X extent: stretch to overall_width when side walls enclose the corners
    if p.enable_side_walls:
        x_start = -(p.side_panel_thickness + fw)
        rail_dx = overall_width(p)
    else:
        x_start = 0.0
        rail_dx = p.internal_width

    # Frame starts at top of runners (bottom of deck planks), not at deck top.
    z_base = deck_z_bottom(p)
    post_dz = p.internal_height - z_base

    boxes = []

    # Bottom rail — sits at top of runners
    boxes.append({
        "x": x_start, "y": y0, "z": z_base,
        "dx": rail_dx, "dy": fw, "dz": fh,
        "label": f"EndWall_{end}_BottomRail",
    })

    # Top rail
    boxes.append({
        "x": x_start, "y": y0, "z": p.internal_height - fh,
        "dx": rail_dx, "dy": fw, "dz": fh,
        "label": f"EndWall_{end}_TopRail",
    })

    # Vertical posts along X (based on internal_width span for post spacing).
    # Skip corner posts when side walls already occupy those corners.
    post_x_positions = _wall_post_positions(p.internal_width, p)
    n_posts = len(post_x_positions)
    for i, xp in enumerate(post_x_positions):
        if p.enable_side_walls and (i == 0 or i == n_posts - 1):
            continue  # side wall provides the corner post here
        boxes.append({
            "x": xp - fw / 2,
            "y": y0,
            "z": z_base,
            "dx": fw,
            "dy": fw,
            "dz": post_dz,
            "label": f"EndWall_{end}_Post_{i}",
        })

    return boxes


def compute_end_wall_panel(
    p: PalletParams,
    end: Literal["front", "back"],
) -> dict:
    """
    Return the bounding box for the outer skin panel of an end wall.

    When side walls are also enabled the panel is extended in X to span
    overall_width, closing the corner gaps.
    """
    pt = p.side_panel_thickness

    if end == "front":
        y0 = -(p.frame_member_width + pt)
    else:
        y0 = p.internal_length + p.frame_member_width

    # Panel X extent: stretch to overall_width when side walls close the corners
    if p.enable_side_walls:
        x0 = -(p.frame_member_width + pt)
        panel_dx = overall_width(p)
    else:
        x0 = 0.0
        panel_dx = p.internal_width

    z_base = deck_z_bottom(p)
    return {
        "x": x0,
        "y": y0,
        "z": z_base,
        "dx": panel_dx,
        "dy": pt,
        "dz": p.internal_height - z_base,
        "label": f"EndWall_{end}_Panel",
    }


# ---------------------------------------------------------------------------
# Cover (top lid) layout
# ---------------------------------------------------------------------------

def compute_cover_boxes(p: PalletParams) -> list[dict]:
    """
    Return boxes for the top cover (lid) of the crate.

    Frame structure (inside the cavity, flush with the wall top rails):
      Two full-length side beams running in Y (at X=0 and X=iw-fw).
      Cross-members running in X at reinforcement_spacing intervals in Y,
      including front and back edges — mirrors the wall rail+post pattern.

    Panel (outside, directly on top of the internal space):
      A flat skin panel at Z=internal_height extending to the external footprint.
    """
    fw = p.frame_member_width
    fh = p.frame_member_height
    pt = p.side_panel_thickness
    iw = p.internal_width
    iL = p.internal_length
    z_frame = p.internal_height - fh   # frame sits flush with wall top rails

    boxes: list[dict] = []

    # --- Frame: two side beams running full length in Y ---
    for xp in (0.0, iw - fw):
        boxes.append({
            "x": xp, "y": 0.0, "z": z_frame,
            "dx": fw, "dy": iL, "dz": fh,
            "label": f"Cover_SideBeam_X{int(xp)}",
        })

    # --- Frame: cross-members in X at reinforcement_spacing in Y ---
    cross_y = _wall_post_positions(iL, p)
    for i, yp in enumerate(cross_y):
        if i == 0:
            y0 = 0.0
        elif i == len(cross_y) - 1:
            y0 = iL - fw
        else:
            y0 = yp - fw / 2
        boxes.append({
            "x": fw, "y": y0, "z": z_frame,
            "dx": iw - 2 * fw, "dy": fw, "dz": fh,
            "label": f"Cover_CrossMember_{i}",
        })

    # --- Panel: flat skin on top ---
    px0 = -(fw + pt) if p.enable_side_walls else 0.0
    pdx = overall_width(p) if p.enable_side_walls else iw
    py0 = -(fw + pt) if p.enable_end_walls else 0.0
    pdy = overall_length(p) if p.enable_end_walls else iL

    boxes.append({
        "x": px0, "y": py0, "z": p.internal_height,
        "dx": pdx, "dy": pdy, "dz": pt,
        "label": "Cover_Panel",
    })

    return boxes


# ---------------------------------------------------------------------------
# Master layout builder
# ---------------------------------------------------------------------------

@dataclass
class PalletLayout:
    params: PalletParams
    runners: list[dict] = field(default_factory=list)
    deck_planks: list[dict] = field(default_factory=list)
    side_wall_members: list[dict] = field(default_factory=list)
    side_wall_panels: list[dict] = field(default_factory=list)
    end_wall_members: list[dict] = field(default_factory=list)
    end_wall_panels: list[dict] = field(default_factory=list)
    cover_boxes: list[dict] = field(default_factory=list)

    @property
    def all_boxes(self) -> list[dict]:
        return (
            self.runners
            + self.deck_planks
            + self.side_wall_members
            + self.side_wall_panels
            + self.end_wall_members
            + self.end_wall_panels
            + self.cover_boxes
        )


def compute_layout(p: PalletParams) -> PalletLayout:
    """Compute the full pallet layout from parameters."""
    layout = PalletLayout(params=p)

    layout.runners = compute_runner_boxes(p)
    layout.deck_planks = compute_deck_plank_boxes(p)

    if p.enable_side_walls:
        for side in ("left", "right"):
            layout.side_wall_members.extend(compute_side_wall_members(p, side))  # type: ignore[arg-type]
            layout.side_wall_panels.append(compute_side_wall_panel(p, side))    # type: ignore[arg-type]

    if p.enable_end_walls:
        for end in ("front", "back"):
            layout.end_wall_members.extend(compute_end_wall_members(p, end))   # type: ignore[arg-type]
            layout.end_wall_panels.append(compute_end_wall_panel(p, end))      # type: ignore[arg-type]

    if p.enable_cover:
        layout.cover_boxes = compute_cover_boxes(p)

    return layout
