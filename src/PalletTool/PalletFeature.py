"""
PalletFeature.py
----------------
FeaturePython object that represents a parametric wooden pallet/crate.

The object stores all parameters as FreeCAD properties.
execute() translates PalletParams → PalletLayout → Part shapes → fused compound.

Dependency graph is flat:
    PalletObject.Shape  ←  execute()  ←  all App::Property* inputs

No child objects are created in the model tree (avoids accumulation).
All geometry lives inside the single compound Shape.
"""

from __future__ import annotations

import os
import traceback

import FreeCAD as App  # type: ignore
import Part            # type: ignore

from .PalletGeometry import PalletParams, PalletLayout, compute_layout
from .PalletLogging import get_logger

log = get_logger(__name__)

_ICON = os.path.join(os.path.dirname(__file__), "resources", "icons", "PalletTool.svg")


# ---------------------------------------------------------------------------
# Helper: box dict → Part.Solid
# ---------------------------------------------------------------------------

def _box_to_solid(b: dict) -> Part.Solid:
    """Create a Part box (solid) from a layout bounding-box dict."""
    dx, dy, dz = b["dx"], b["dy"], b["dz"]
    # Ensure positive dimensions (layout should guarantee this, but be safe)
    dx, dy, dz = abs(dx), abs(dy), abs(dz)
    if dx < 0.001 or dy < 0.001 or dz < 0.001:
        raise ValueError(f"Degenerate box {b['label']}: dx={dx} dy={dy} dz={dz}")
    solid = Part.makeBox(dx, dy, dz, App.Vector(b["x"], b["y"], b["z"]))
    return solid


def _layout_to_shapes(layout: PalletLayout) -> list[Part.Solid]:
    """Convert every box in a PalletLayout to a Part solid."""
    shapes = []
    for box in layout.all_boxes:
        try:
            shapes.append(_box_to_solid(box))
            log.debug("Created solid: %s", box["label"])
        except Exception as exc:
            log.error("Failed to create solid %s: %s", box.get("label", "?"), exc)
    return shapes


# ---------------------------------------------------------------------------
# FeaturePython proxy class
# ---------------------------------------------------------------------------

class PalletObject:
    """
    Proxy class for the FeaturePython pallet object.

    Properties map 1-to-1 with PalletParams fields.
    execute() rebuilds the compound shape on every recompute.
    """

    # Property group names
    GRP_INTERNAL = "1 - Internal Dimensions"
    GRP_RUNNERS  = "2 - Runners"
    GRP_DECK     = "3 - Deck Planks"
    GRP_WALLS    = "4 - Walls"
    GRP_FRAME    = "5 - Frame Members"

    def __init__(self, obj: App.DocumentObject) -> None:
        obj.Proxy = self
        self._add_properties(obj)
        log.info("PalletObject initialised for %s", obj.Name)

    # ------------------------------------------------------------------
    # Property definitions
    # ------------------------------------------------------------------

    def _add_properties(self, obj: App.DocumentObject) -> None:
        def add(group: str, name: str, ptype: str, default, tooltip: str) -> None:
            if not hasattr(obj, name):
                obj.addProperty(ptype, name, group, tooltip)
            setattr(obj, name, default)

        # Internal dimensions
        add(self.GRP_INTERNAL, "InternalWidth",  "App::PropertyLength", 2000.0,
            "Clear internal width (X direction) in mm")
        add(self.GRP_INTERNAL, "InternalLength", "App::PropertyLength", 2200.0,
            "Clear internal length (Y direction) in mm")
        add(self.GRP_INTERNAL, "InternalHeight", "App::PropertyLength", 4150.0,
            "Clear internal height above deck (Z direction) in mm")

        # Runners
        add(self.GRP_RUNNERS, "RunnerWidth",  "App::PropertyLength", 50.0,
            "Runner cross-section width (X) in mm")
        add(self.GRP_RUNNERS, "RunnerHeight", "App::PropertyLength", 100.0,
            "Runner cross-section height (Z) in mm")
        add(self.GRP_RUNNERS, "RunnerCount",  "App::PropertyInteger", 3,
            "Number of runners distributed across width")

        # Deck planks
        add(self.GRP_DECK, "DeckPlankWidth",     "App::PropertyLength", 100.0,
            "Deck plank width (X) in mm")
        add(self.GRP_DECK, "DeckPlankThickness", "App::PropertyLength", 50.0,
            "Deck plank thickness (Z) in mm")
        add(self.GRP_DECK, "DeckPlankGap",       "App::PropertyLength", 8.0,
            "Gap between deck planks in mm")
        add(self.GRP_DECK, "DeckFullCoverage",   "App::PropertyBool", True,
            "Auto-fill planks across width; uncheck to specify count")
        add(self.GRP_DECK, "DeckPlankCount",     "App::PropertyInteger", 0,
            "Plank count when DeckFullCoverage is off (0 = auto)")

        # Walls
        add(self.GRP_WALLS, "EnableSideWalls", "App::PropertyBool", True,
            "Enable left/right side walls")
        add(self.GRP_WALLS, "EnableEndWalls",  "App::PropertyBool", True,
            "Enable front/back end walls")
        add(self.GRP_WALLS, "EnableCover",     "App::PropertyBool", True,
            "Enable top cover (lid) panel and frame")

        # Frame members
        add(self.GRP_FRAME, "FrameMemberWidth",       "App::PropertyLength", 50.0,
            "Frame timber cross-section width (wall-thickness dir) in mm")
        add(self.GRP_FRAME, "FrameMemberHeight",      "App::PropertyLength", 50.0,
            "Frame timber cross-section height (Z) in mm")
        add(self.GRP_FRAME, "ReinforcementSpacing",   "App::PropertyLength", 1200.0,
            "Max centre-to-centre spacing of vertical reinforcement posts in mm")
        add(self.GRP_FRAME, "SidePanelThickness",     "App::PropertyLength", 15.0,
            "Outer skin panel thickness in mm")

    # ------------------------------------------------------------------
    # Serialisation helpers (required for FeaturePython)
    # ------------------------------------------------------------------

    def onDocumentRestored(self, obj: App.DocumentObject) -> None:
        """Re-attach proxy after file load."""
        obj.Proxy = self
        log.info("PalletObject restored: %s", obj.Name)

    def dumps(self) -> dict:
        return {}

    def loads(self, state: dict) -> None:
        pass

    # ------------------------------------------------------------------
    # Recompute
    # ------------------------------------------------------------------

    def execute(self, obj: App.DocumentObject) -> None:
        log.info("Recompute START — %s", obj.Name)
        try:
            params = self._read_params(obj)
            layout = compute_layout(params)

            log.debug(
                "Layout: %d runners, %d planks, %d wall members, %d panels",
                len(layout.runners),
                len(layout.deck_planks),
                len(layout.side_wall_members) + len(layout.end_wall_members),
                len(layout.side_wall_panels) + len(layout.end_wall_panels),
            )

            solids = _layout_to_shapes(layout)

            if not solids:
                log.warning("No solids generated — check parameters")
                obj.Shape = Part.Shape()
                return

            if len(solids) == 1:
                compound = solids[0]
            else:
                compound = Part.makeCompound(solids)

            obj.Shape = compound
            log.info(
                "Recompute END — %s (%d solids, bb %s)",
                obj.Name,
                len(solids),
                compound.BoundBox,
            )

        except Exception:  # noqa: BLE001
            log.error("Recompute FAILED for %s:\n%s", obj.Name, traceback.format_exc())
            raise

    def _read_params(self, obj: App.DocumentObject) -> PalletParams:
        """Read all FreeCAD properties into a plain PalletParams dataclass."""
        return PalletParams(
            internal_width=float(obj.InternalWidth),
            internal_length=float(obj.InternalLength),
            internal_height=float(obj.InternalHeight),
            runner_width=float(obj.RunnerWidth),
            runner_height=float(obj.RunnerHeight),
            runner_count=int(obj.RunnerCount),
            deck_plank_width=float(obj.DeckPlankWidth),
            deck_plank_thickness=float(obj.DeckPlankThickness),
            deck_plank_gap=float(obj.DeckPlankGap),
            deck_full_coverage=bool(obj.DeckFullCoverage),
            deck_plank_count=int(obj.DeckPlankCount),
            enable_side_walls=bool(obj.EnableSideWalls),
            enable_end_walls=bool(obj.EnableEndWalls),
            enable_cover=bool(obj.EnableCover),
            frame_member_width=float(obj.FrameMemberWidth),
            frame_member_height=float(obj.FrameMemberHeight),
            reinforcement_spacing=float(obj.ReinforcementSpacing),
            side_panel_thickness=float(obj.SidePanelThickness),
        )

    def onChanged(self, obj: App.DocumentObject, prop: str) -> None:
        log.debug("Property changed: %s.%s", obj.Name, prop)


# ---------------------------------------------------------------------------
# ViewProvider proxy class
# ---------------------------------------------------------------------------

class PalletViewProvider:
    """
    ViewProvider proxy for the Pallet FeaturePython object.
    Provides a custom icon and double-click to edit task panel.
    """

    def __init__(self, vobj) -> None:
        vobj.Proxy = self

    def attach(self, vobj) -> None:
        self.vobj = vobj

    def getIcon(self) -> str:
        return _ICON if os.path.exists(_ICON) else ""

    def setEdit(self, vobj, mode: int = 0) -> bool:
        """Open the task panel when the user double-clicks the object."""
        if mode == 0:
            from .PalletTaskPanel import PalletTaskPanel  # noqa: PLC0415
            import FreeCADGui as Gui  # noqa: PLC0415
            panel = PalletTaskPanel(vobj.Object)
            Gui.Control.showDialog(panel)
            return True
        return False

    def unsetEdit(self, vobj, mode: int = 0) -> bool:
        import FreeCADGui as Gui  # noqa: PLC0415
        Gui.Control.closeDialog()
        return False

    def dumps(self) -> dict:
        return {}

    def loads(self, state: dict) -> None:
        pass

    def onDocumentRestored(self, vobj) -> None:
        vobj.Proxy = self


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def make_pallet(doc: App.Document | None = None) -> App.DocumentObject:
    """Create and return a new Pallet FeaturePython object in *doc*."""
    if doc is None:
        doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument("Pallet")

    obj = doc.addObject("Part::FeaturePython", "Pallet")
    PalletObject(obj)

    try:
        import FreeCADGui as Gui  # noqa: PLC0415
        PalletViewProvider(obj.ViewObject)
    except Exception:
        pass  # headless / no GUI

    doc.recompute()
    log.info("Created new Pallet object: %s in document %s", obj.Name, doc.Name)
    return obj
