"""
PalletPresets.py
----------------
Named presets for common pallet standards.

Each preset is a plain dict mapping parameter names (matching FreeCAD
property names) to values in mm / bool / int.

The "InternalHeight" in pallet-only presets is set to 0 (no side walls).
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# EUR1 Euro Pallet (800 x 1200 mm nominal external)
# Internal dimensions leave room for 3x 100mm runners + 2x 22mm deck boards.
# We simplify to our parametric model here.
# ---------------------------------------------------------------------------

EURO_PALLET: dict = {
    "InternalWidth": 800.0,
    "InternalLength": 1200.0,
    "InternalHeight": 144.0,     # total base height (runner 100 + deck 44mm approx)
    # Runners
    "RunnerWidth": 100.0,
    "RunnerHeight": 78.0,
    "RunnerCount": 3,
    # Deck
    "DeckPlankWidth": 145.0,
    "DeckPlankThickness": 22.0,
    "DeckPlankGap": 9.0,
    "DeckFullCoverage": True,
    "DeckPlankCount": 0,
    # Walls — disabled for a bare pallet
    "EnableSideWalls": False,
    "EnableEndWalls": False,
    # Frame (irrelevant when walls disabled)
    "FrameMemberWidth": 50.0,
    "FrameMemberHeight": 50.0,
    "ReinforcementSpacing": 1200.0,
    "SidePanelThickness": 15.0,
}

# ---------------------------------------------------------------------------
# Generic 1000x1200 crate with side walls
# ---------------------------------------------------------------------------

CRATE_1000x1200: dict = {
    "InternalWidth": 1000.0,
    "InternalLength": 1200.0,
    "InternalHeight": 800.0,
    "RunnerWidth": 100.0,
    "RunnerHeight": 50.0,
    "RunnerCount": 3,
    "DeckPlankWidth": 100.0,
    "DeckPlankThickness": 50.0,
    "DeckPlankGap": 8.0,
    "DeckFullCoverage": True,
    "DeckPlankCount": 0,
    "EnableSideWalls": True,
    "EnableEndWalls": False,
    "FrameMemberWidth": 50.0,
    "FrameMemberHeight": 50.0,
    "ReinforcementSpacing": 1200.0,
    "SidePanelThickness": 15.0,
}

ALL_PRESETS: dict[str, dict] = {
    "Euro Pallet (EUR1)": EURO_PALLET,
    "Crate 1000×1200 with side walls": CRATE_1000x1200,
}
