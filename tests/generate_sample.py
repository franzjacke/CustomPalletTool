"""
tests/generate_sample.py
------------------------
Headless script to create a sample Pallet FCStd file.
Run via FreeCAD's headless mode:

    FreeCAD --headless tests/generate_sample.py

This generates `tests/sample_pallet.FCStd`.
"""

from __future__ import annotations

import os
import sys

# Ensure src/ is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import FreeCAD as App  # type: ignore

from PalletTool.PalletFeature import make_pallet

OUT = os.path.join(os.path.dirname(__file__), "sample_pallet.FCStd")


def main() -> None:
    doc = App.newDocument("SamplePallet")

    obj = make_pallet(doc)

    # Apply a larger crate configuration
    obj.InternalWidth  = 1200.0
    obj.InternalLength = 1600.0
    obj.InternalHeight = 900.0
    obj.RunnerCount    = 3
    obj.EnableSideWalls = True
    obj.EnableEndWalls  = False
    obj.ReinforcementSpacing = 800.0

    doc.recompute()
    doc.saveAs(OUT)
    print(f"Sample saved to: {OUT}")


if __name__ == "__main__":
    main()
