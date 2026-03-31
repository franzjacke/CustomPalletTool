"""
PalletTaskPanel.py
------------------
FreeCAD Task Panel (Qt-based) for editing all Pallet parameters.

Opened by double-clicking a Pallet object in the model tree,
or via the "Create Pallet" command when creating a new one.

No Qt Designer .ui file needed — the panel is built entirely in Python
to keep the add-on self-contained and avoid UI file path issues.
"""

from __future__ import annotations

import json
import os

import FreeCAD as App  # type: ignore
import FreeCADGui as Gui  # type: ignore
try:
    from PySide6 import QtCore, QtWidgets  # type: ignore  (FreeCAD 1.0+)
except ImportError:
    from PySide2 import QtCore, QtWidgets  # type: ignore  (FreeCAD 0.21)

from .PalletLogging import get_logger

log = get_logger(__name__)

# Path for persisting user-saved custom presets
_CUSTOM_PRESETS_PATH = os.path.join(
    App.getUserAppDataDir(), "Mod", "PalletTool", "custom_presets.json"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mm(val_freecad) -> float:
    """Convert a FreeCAD Length quantity to a plain float in mm."""
    return float(val_freecad)


class _LabelledRow:
    """A QLabel + QWidget pair in a QFormLayout."""

    def __init__(self, layout: QtWidgets.QFormLayout, label: str, widget: QtWidgets.QWidget):
        layout.addRow(label, widget)
        self.widget = widget


def _spin_mm(
    value: float,
    min_val: float = 0.1,
    max_val: float = 99_999.0,
    decimals: int = 1,
) -> QtWidgets.QDoubleSpinBox:
    w = QtWidgets.QDoubleSpinBox()
    w.setRange(min_val, max_val)
    w.setDecimals(decimals)
    w.setSuffix(" mm")
    w.setValue(value)
    return w


def _spin_int(value: int, min_val: int = 1, max_val: int = 999) -> QtWidgets.QSpinBox:
    w = QtWidgets.QSpinBox()
    w.setRange(min_val, max_val)
    w.setValue(value)
    return w


def _load_custom_presets() -> dict[str, dict]:
    """Load user-saved presets from disk. Returns {} if none exist."""
    try:
        if os.path.exists(_CUSTOM_PRESETS_PATH):
            with open(_CUSTOM_PRESETS_PATH, encoding="utf-8") as fh:
                return json.load(fh)
    except Exception as exc:
        log.warning("Could not load custom presets: %s", exc)
    return {}


def _save_custom_presets(presets: dict[str, dict]) -> None:
    """Persist user presets to disk."""
    try:
        os.makedirs(os.path.dirname(_CUSTOM_PRESETS_PATH), exist_ok=True)
        with open(_CUSTOM_PRESETS_PATH, "w", encoding="utf-8") as fh:
            json.dump(presets, fh, indent=2)
        log.info("Custom presets saved to %s", _CUSTOM_PRESETS_PATH)
    except Exception as exc:
        log.warning("Could not save custom presets: %s", exc)


# ---------------------------------------------------------------------------
# Task Panel
# ---------------------------------------------------------------------------

class PalletTaskPanel:
    """
    FreeCAD task panel for editing a Pallet FeaturePython object.

    FreeCAD calls:
      - getMainWidget()  → the top-level QWidget to embed
      - accept()         → OK button
      - reject()         → Cancel button
    """

    def __init__(self, obj: App.DocumentObject) -> None:
        self.obj = obj
        self.form = self._build_widget()  # FreeCAD 1.0 looks for 'form' attribute
        log.info("PalletTaskPanel opened for %s", obj.Name)

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_widget(self) -> QtWidgets.QWidget:
        obj = self.obj
        # Use a plain widget — FreeCAD's task panel already provides scrolling.
        # A nested QScrollArea collapses to zero height inside FreeCAD's panel.
        root = QtWidgets.QWidget()
        root.setWindowTitle("Pallet Parameters")
        form_layout = QtWidgets.QVBoxLayout(root)

        # --- Internal Dimensions ---
        form_layout.addWidget(self._section_label("Internal Dimensions"))
        fl = self._form()
        self.iw  = _spin_mm(_mm(obj.InternalWidth))
        self.il  = _spin_mm(_mm(obj.InternalLength))
        self.ih  = _spin_mm(_mm(obj.InternalHeight))
        fl.addRow("Internal Width (X):", self.iw)
        fl.addRow("Internal Length (Y):", self.il)
        fl.addRow("Internal Height (Z):", self.ih)
        form_layout.addLayout(fl)

        # --- Runners ---
        form_layout.addWidget(self._section_label("Runners (base)"))
        fl = self._form()
        self.rw  = _spin_mm(_mm(obj.RunnerWidth))
        self.rh  = _spin_mm(_mm(obj.RunnerHeight))
        self.rc  = _spin_int(int(obj.RunnerCount))
        fl.addRow("Runner Width (X):", self.rw)
        fl.addRow("Runner Height (Z):", self.rh)
        fl.addRow("Runner Count:", self.rc)
        form_layout.addLayout(fl)

        # --- Deck Planks ---
        form_layout.addWidget(self._section_label("Deck Planks"))
        fl = self._form()
        self.dpw  = _spin_mm(_mm(obj.DeckPlankWidth))
        self.dpt  = _spin_mm(_mm(obj.DeckPlankThickness))
        self.dpg  = _spin_mm(_mm(obj.DeckPlankGap), min_val=0.0)
        self.dfc  = QtWidgets.QCheckBox("Auto full coverage")
        self.dfc.setChecked(bool(obj.DeckFullCoverage))
        self.dpc  = _spin_int(int(obj.DeckPlankCount) or 1)
        self.dpc.setEnabled(not bool(obj.DeckFullCoverage))
        self.dfc.toggled.connect(lambda chk: self.dpc.setEnabled(not chk))
        fl.addRow("Plank Width (X):", self.dpw)
        fl.addRow("Plank Thickness (Z):", self.dpt)
        fl.addRow("Plank Gap:", self.dpg)
        fl.addRow("", self.dfc)
        fl.addRow("Plank Count (if manual):", self.dpc)
        form_layout.addLayout(fl)

        # --- Walls ---
        form_layout.addWidget(self._section_label("Walls"))
        fl = self._form()
        self.esw = QtWidgets.QCheckBox("Enable Side Walls (left/right)")
        self.esw.setChecked(bool(obj.EnableSideWalls))
        self.eew = QtWidgets.QCheckBox("Enable End Walls (front/back)")
        self.eew.setChecked(bool(obj.EnableEndWalls))
        self.ecov = QtWidgets.QCheckBox("Enable Cover (top lid)")
        self.ecov.setChecked(bool(obj.EnableCover))
        fl.addRow("", self.esw)
        fl.addRow("", self.eew)
        fl.addRow("", self.ecov)
        form_layout.addLayout(fl)

        # --- Frame Members ---
        form_layout.addWidget(self._section_label("Frame Members"))
        fl = self._form()
        self.fmw  = _spin_mm(_mm(obj.FrameMemberWidth))
        self.fmh  = _spin_mm(_mm(obj.FrameMemberHeight))
        self.rs   = _spin_mm(_mm(obj.ReinforcementSpacing))
        self.spt  = _spin_mm(_mm(obj.SidePanelThickness))
        fl.addRow("Member Width (wall-thickness dir):", self.fmw)
        fl.addRow("Member Height (Z):", self.fmh)
        fl.addRow("Reinforcement Spacing:", self.rs)
        fl.addRow("Panel Thickness:", self.spt)
        form_layout.addLayout(fl)

        # --- Presets ---
        form_layout.addWidget(self._section_label("Presets"))
        form_layout.addLayout(self._build_preset_section())

        # --- Refresh button ---
        form_layout.addWidget(self._section_label(""))
        refresh_btn = QtWidgets.QPushButton("Refresh / Apply")
        refresh_btn.setToolTip("Regenerate the 3D model with current values (keeps panel open)")
        refresh_btn.clicked.connect(self._refresh)
        form_layout.addWidget(refresh_btn)

        form_layout.addStretch()
        return root

    def _build_preset_section(self) -> QtWidgets.QVBoxLayout:
        """
        Build the preset selection/save UI:
          - QComboBox listing all built-in + custom presets
          - "Apply Selected Preset" button
          - "Save as Custom Preset" button (saves current widget values)
        """
        from .PalletPresets import ALL_PRESETS  # noqa: PLC0415

        vbox = QtWidgets.QVBoxLayout()

        # Combine built-in + user presets
        self._all_presets: dict[str, dict] = {**ALL_PRESETS, **_load_custom_presets()}

        self._preset_combo = QtWidgets.QComboBox()
        for name in self._all_presets:
            self._preset_combo.addItem(name)
        vbox.addWidget(self._preset_combo)

        apply_btn = QtWidgets.QPushButton("Apply Selected Preset")
        apply_btn.clicked.connect(self._apply_selected_preset)
        vbox.addWidget(apply_btn)

        save_btn = QtWidgets.QPushButton("Save Current as Custom Preset…")
        save_btn.clicked.connect(self._save_custom_preset)
        vbox.addWidget(save_btn)

        return vbox

    # ------------------------------------------------------------------
    # Preset actions
    # ------------------------------------------------------------------

    def _apply_selected_preset(self) -> None:
        name = self._preset_combo.currentText()
        p = self._all_presets.get(name)
        if not p:
            return
        self._apply_preset_dict(p)
        log.info("Preset applied: %s", name)

    def _apply_preset_dict(self, p: dict) -> None:
        """Write a preset dict into the widget fields."""
        if "InternalWidth"   in p: self.iw.setValue(p["InternalWidth"])
        if "InternalLength"  in p: self.il.setValue(p["InternalLength"])
        if "InternalHeight"  in p: self.ih.setValue(p["InternalHeight"])
        if "RunnerWidth"     in p: self.rw.setValue(p["RunnerWidth"])
        if "RunnerHeight"    in p: self.rh.setValue(p["RunnerHeight"])
        if "RunnerCount"     in p: self.rc.setValue(p["RunnerCount"])
        if "DeckPlankWidth"  in p: self.dpw.setValue(p["DeckPlankWidth"])
        if "DeckPlankThickness" in p: self.dpt.setValue(p["DeckPlankThickness"])
        if "DeckPlankGap"    in p: self.dpg.setValue(p["DeckPlankGap"])
        if "DeckFullCoverage" in p: self.dfc.setChecked(bool(p["DeckFullCoverage"]))
        if "DeckPlankCount"  in p: self.dpc.setValue(int(p["DeckPlankCount"]) or 1)
        if "EnableSideWalls" in p: self.esw.setChecked(bool(p["EnableSideWalls"]))
        if "EnableEndWalls"  in p: self.eew.setChecked(bool(p["EnableEndWalls"]))
        if "EnableCover"     in p: self.ecov.setChecked(bool(p["EnableCover"]))
        if "FrameMemberWidth"  in p: self.fmw.setValue(p["FrameMemberWidth"])
        if "FrameMemberHeight" in p: self.fmh.setValue(p["FrameMemberHeight"])
        if "ReinforcementSpacing" in p: self.rs.setValue(p["ReinforcementSpacing"])
        if "SidePanelThickness"   in p: self.spt.setValue(p["SidePanelThickness"])

    def _save_custom_preset(self) -> None:
        """Prompt for a name and save the current widget values as a custom preset."""
        name, ok = QtWidgets.QInputDialog.getText(
            self._widget,
            "Save Custom Preset",
            "Preset name:",
        )
        if not ok or not name.strip():
            return
        name = name.strip()

        preset = {
            "InternalWidth":       self.iw.value(),
            "InternalLength":      self.il.value(),
            "InternalHeight":      self.ih.value(),
            "RunnerWidth":         self.rw.value(),
            "RunnerHeight":        self.rh.value(),
            "RunnerCount":         self.rc.value(),
            "DeckPlankWidth":      self.dpw.value(),
            "DeckPlankThickness":  self.dpt.value(),
            "DeckPlankGap":        self.dpg.value(),
            "DeckFullCoverage":    self.dfc.isChecked(),
            "DeckPlankCount":      self.dpc.value(),
            "EnableSideWalls":     self.esw.isChecked(),
            "EnableEndWalls":      self.eew.isChecked(),
            "EnableCover":         self.ecov.isChecked(),
            "FrameMemberWidth":    self.fmw.value(),
            "FrameMemberHeight":   self.fmh.value(),
            "ReinforcementSpacing": self.rs.value(),
            "SidePanelThickness":  self.spt.value(),
        }

        # Persist to disk (custom presets only)
        custom = _load_custom_presets()
        custom[name] = preset
        _save_custom_presets(custom)

        # Add to combo if not already there
        self._all_presets[name] = preset
        if self._preset_combo.findText(name) == -1:
            self._preset_combo.addItem(name)
            self._preset_combo.setCurrentText(name)

        App.Console.PrintMessage(f"PalletTool: Custom preset '{name}' saved.\n")
        log.info("Custom preset saved: %s", name)

    # ------------------------------------------------------------------
    # UI utilities
    # ------------------------------------------------------------------

    @staticmethod
    def _section_label(text: str) -> QtWidgets.QLabel:
        lbl = QtWidgets.QLabel(f"<b>{text}</b>")
        lbl.setStyleSheet("margin-top: 8px; margin-bottom: 2px;")
        return lbl

    @staticmethod
    def _form() -> QtWidgets.QFormLayout:
        fl = QtWidgets.QFormLayout()
        fl.setContentsMargins(4, 0, 4, 4)
        return fl

    # ------------------------------------------------------------------
    # FreeCAD Task Panel interface
    # ------------------------------------------------------------------

    def getMainWidget(self) -> QtWidgets.QWidget:
        return self.form

    def _refresh(self) -> None:
        """Write current widget values to the object and recompute, keeping the panel open."""
        obj = self.obj
        log.info("Refresh triggered for %s", obj.Name)
        obj.InternalWidth  = self.iw.value()
        obj.InternalLength = self.il.value()
        obj.InternalHeight = self.ih.value()
        obj.RunnerWidth    = self.rw.value()
        obj.RunnerHeight   = self.rh.value()
        obj.RunnerCount    = self.rc.value()
        obj.DeckPlankWidth     = self.dpw.value()
        obj.DeckPlankThickness = self.dpt.value()
        obj.DeckPlankGap       = self.dpg.value()
        obj.DeckFullCoverage   = self.dfc.isChecked()
        obj.DeckPlankCount     = self.dpc.value()
        obj.EnableSideWalls    = self.esw.isChecked()
        obj.EnableEndWalls     = self.eew.isChecked()
        obj.EnableCover        = self.ecov.isChecked()
        obj.FrameMemberWidth      = self.fmw.value()
        obj.FrameMemberHeight     = self.fmh.value()
        obj.ReinforcementSpacing  = self.rs.value()
        obj.SidePanelThickness    = self.spt.value()
        obj.Document.recompute()

    def accept(self) -> bool:
        """Write widget values back to the FreeCAD object and recompute."""
        obj = self.obj
        log.info("TaskPanel accept — writing parameters to %s", obj.Name)

        obj.InternalWidth  = self.iw.value()
        obj.InternalLength = self.il.value()
        obj.InternalHeight = self.ih.value()

        obj.RunnerWidth  = self.rw.value()
        obj.RunnerHeight = self.rh.value()
        obj.RunnerCount  = self.rc.value()

        obj.DeckPlankWidth     = self.dpw.value()
        obj.DeckPlankThickness = self.dpt.value()
        obj.DeckPlankGap       = self.dpg.value()
        obj.DeckFullCoverage   = self.dfc.isChecked()
        obj.DeckPlankCount     = self.dpc.value()

        obj.EnableSideWalls = self.esw.isChecked()
        obj.EnableEndWalls  = self.eew.isChecked()
        obj.EnableCover     = self.ecov.isChecked()

        obj.FrameMemberWidth     = self.fmw.value()
        obj.FrameMemberHeight    = self.fmh.value()
        obj.ReinforcementSpacing = self.rs.value()
        obj.SidePanelThickness   = self.spt.value()

        obj.Document.recompute()
        Gui.Control.closeDialog()
        return True

    def reject(self) -> bool:
        log.info("TaskPanel cancelled for %s", self.obj.Name)
        Gui.Control.closeDialog()
        return True
