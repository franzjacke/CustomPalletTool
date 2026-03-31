"""
tests/test_bom.py
-----------------
Unit tests for BOM generation logic that does NOT require FreeCAD.
We test the underlying geometry counting logic via PalletGeometry directly.
"""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PalletTool.PalletGeometry import PalletParams, compute_layout


def test_runner_count_in_layout():
    p = PalletParams(runner_count=3)
    layout = compute_layout(p)
    assert len(layout.runners) == 3


def test_plank_count_with_full_coverage():
    p = PalletParams(
        internal_width=1000.0,
        deck_plank_width=100.0,
        deck_plank_gap=8.0,
        deck_full_coverage=True,
    )
    layout = compute_layout(p)
    # 9 planks × 108mm each ≈ 972 mm — should fit 9 in 1000mm
    assert len(layout.deck_planks) >= 8


def test_side_wall_panel_count_two_sides():
    p = PalletParams(enable_side_walls=True, enable_end_walls=False)
    layout = compute_layout(p)
    assert len(layout.side_wall_panels) == 2


def test_end_wall_panel_count_two_ends():
    p = PalletParams(enable_side_walls=False, enable_end_walls=True)
    layout = compute_layout(p)
    assert len(layout.end_wall_panels) == 2


def test_reinforcement_post_count_increases_with_longer_wall():
    """A longer wall should produce more vertical posts."""
    p_short = PalletParams(
        internal_length=600.0, enable_side_walls=True,
        reinforcement_spacing=1200.0
    )
    p_long = PalletParams(
        internal_length=2500.0, enable_side_walls=True,
        reinforcement_spacing=1200.0
    )
    layout_short = compute_layout(p_short)
    layout_long = compute_layout(p_long)

    short_posts = sum(1 for b in layout_short.side_wall_members if "Post" in b["label"])
    long_posts  = sum(1 for b in layout_long.side_wall_members  if "Post" in b["label"])

    assert long_posts > short_posts
