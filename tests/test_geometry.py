"""
tests/test_geometry.py
----------------------
Unit tests for PalletGeometry.py — no FreeCAD installation required.
"""

from __future__ import annotations

import sys
import os

# Allow importing from src/ without installing the package
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PalletTool.PalletGeometry import (
    PalletParams,
    compute_layout,
    compute_runner_boxes,
    compute_deck_plank_boxes,
    compute_side_wall_members,
    compute_side_wall_panel,
    overall_width,
    overall_length,
    deck_z_bottom,
    runner_z_bottom,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def default_params() -> PalletParams:
    return PalletParams()


@pytest.fixture
def walls_params() -> PalletParams:
    return PalletParams(
        internal_width=1000.0,
        internal_length=1200.0,
        internal_height=800.0,
        enable_side_walls=True,
        enable_end_walls=True,
    )


# ---------------------------------------------------------------------------
# Z-level helpers
# ---------------------------------------------------------------------------

def test_deck_z_bottom_is_negative(default_params):
    assert deck_z_bottom(default_params) < 0


def test_runner_z_bottom_is_below_deck(default_params):
    assert runner_z_bottom(default_params) < deck_z_bottom(default_params)


# ---------------------------------------------------------------------------
# Runners
# ---------------------------------------------------------------------------

def test_runner_count_matches_param(default_params):
    default_params.runner_count = 3
    boxes = compute_runner_boxes(default_params)
    assert len(boxes) == 3


def test_runner_count_minimum_is_2():
    p = PalletParams(runner_count=1)
    boxes = compute_runner_boxes(p)
    assert len(boxes) >= 2


def test_runners_positive_dimensions(default_params):
    for box in compute_runner_boxes(default_params):
        assert box["dx"] > 0
        assert box["dy"] > 0
        assert box["dz"] > 0


def test_runner_height_matches_param(default_params):
    p = PalletParams(runner_height=75.0)
    for box in compute_runner_boxes(p):
        assert box["dz"] == pytest.approx(75.0)


def test_runners_distributed_within_width(default_params):
    p = PalletParams(internal_width=1000.0, runner_width=100.0, runner_count=3)
    boxes = compute_runner_boxes(p)
    # Runners are evenly distributed; corner runners are centred on the edges,
    # so left edge can be at -runner_width/2 and right edge at internal_width+runner_width/2.
    half = p.runner_width / 2
    for box in boxes:
        assert box["x"] >= -half - 0.1
        assert box["x"] + box["dx"] <= p.internal_width + half + 0.1


# ---------------------------------------------------------------------------
# Deck planks
# ---------------------------------------------------------------------------

def test_deck_planks_cover_width(default_params):
    p = PalletParams(
        internal_width=1000.0,
        deck_plank_width=100.0,
        deck_plank_gap=8.0,
        deck_full_coverage=True,
    )
    boxes = compute_deck_plank_boxes(p)
    # At least 1 plank must be generated
    assert len(boxes) >= 1


def test_deck_planks_positive_dimensions(default_params):
    for box in compute_deck_plank_boxes(default_params):
        assert box["dx"] > 0
        assert box["dy"] > 0
        assert box["dz"] > 0


def test_deck_plank_length_equals_internal_length():
    p = PalletParams(internal_length=1500.0)
    boxes = compute_deck_plank_boxes(p)
    for box in boxes:
        assert box["dy"] == pytest.approx(1500.0)


def test_deck_plank_thickness():
    p = PalletParams(deck_plank_thickness=44.0)
    for box in compute_deck_plank_boxes(p):
        assert box["dz"] == pytest.approx(44.0)


def test_deck_planks_no_overlap():
    """Adjacent planks should not overlap in X."""
    p = PalletParams(internal_width=1000.0, deck_plank_width=100.0, deck_plank_gap=10.0)
    boxes = sorted(compute_deck_plank_boxes(p), key=lambda b: b["x"])
    for i in range(len(boxes) - 1):
        right_edge_of_current = boxes[i]["x"] + boxes[i]["dx"]
        left_edge_of_next = boxes[i + 1]["x"]
        assert left_edge_of_next >= right_edge_of_current - 1e-6


# ---------------------------------------------------------------------------
# Overall dimensions
# ---------------------------------------------------------------------------

def test_overall_width_no_walls():
    p = PalletParams(internal_width=1000.0, enable_side_walls=False)
    assert overall_width(p) == pytest.approx(1000.0)


def test_overall_width_with_walls():
    p = PalletParams(
        internal_width=1000.0,
        enable_side_walls=True,
        frame_member_width=50.0,
        side_panel_thickness=15.0,
    )
    expected = 1000.0 + 2 * (50.0 + 15.0)
    assert overall_width(p) == pytest.approx(expected)


def test_overall_length_no_walls():
    p = PalletParams(internal_length=1200.0, enable_end_walls=False)
    assert overall_length(p) == pytest.approx(1200.0)


# ---------------------------------------------------------------------------
# Side wall members
# ---------------------------------------------------------------------------

def test_side_wall_has_members():
    p = PalletParams(enable_side_walls=True)
    boxes = compute_side_wall_members(p, "left")
    assert len(boxes) > 0


def test_side_wall_labels_contain_side():
    p = PalletParams(enable_side_walls=True)
    for box in compute_side_wall_members(p, "right"):
        assert "right" in box["label"].lower() or "SideWall_right" in box["label"]


def test_side_wall_panel_positive_dimensions():
    p = PalletParams(enable_side_walls=True)
    panel = compute_side_wall_panel(p, "left")
    assert panel["dx"] > 0
    assert panel["dy"] > 0
    assert panel["dz"] > 0


def test_side_wall_panel_thickness():
    p = PalletParams(enable_side_walls=True, side_panel_thickness=18.0)
    panel = compute_side_wall_panel(p, "left")
    assert panel["dx"] == pytest.approx(18.0)


# ---------------------------------------------------------------------------
# Full layout
# ---------------------------------------------------------------------------

def test_layout_all_boxes_not_empty(default_params):
    layout = compute_layout(default_params)
    assert len(layout.all_boxes) > 0


def test_layout_no_walls_skips_wall_boxes():
    p = PalletParams(enable_side_walls=False, enable_end_walls=False)
    layout = compute_layout(p)
    assert layout.side_wall_members == []
    assert layout.side_wall_panels == []
    assert layout.end_wall_members == []
    assert layout.end_wall_panels == []


def test_layout_with_side_walls_has_panels():
    p = PalletParams(enable_side_walls=True)
    layout = compute_layout(p)
    assert len(layout.side_wall_panels) == 2   # left + right


def test_layout_with_end_walls_has_panels():
    p = PalletParams(enable_end_walls=True)
    layout = compute_layout(p)
    assert len(layout.end_wall_panels) == 2   # front + back


def test_layout_all_boxes_have_required_keys():
    p = PalletParams()
    layout = compute_layout(p)
    required = {"x", "y", "z", "dx", "dy", "dz", "label"}
    for box in layout.all_boxes:
        assert required.issubset(box.keys()), f"Missing keys in {box}"


def test_layout_all_boxes_positive_extents():
    p = PalletParams(enable_side_walls=True, enable_end_walls=True)
    layout = compute_layout(p)
    for box in layout.all_boxes:
        assert box["dx"] > 0, f"dx <= 0 in {box['label']}"
        assert box["dy"] > 0, f"dy <= 0 in {box['label']}"
        assert box["dz"] > 0, f"dz <= 0 in {box['label']}"
