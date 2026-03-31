"""
PalletCommands.py
-----------------
FreeCAD command objects registered with the Gui.

Commands:
  Pallet_CreatePallet  — create a new Pallet object and open Task Panel
  Pallet_ExportBOM     — export BOM CSV for the selected Pallet
  Pallet_ExportDrawing — insert a TechDraw page with pallet views
"""

from __future__ import annotations

import os

import FreeCAD as App  # type: ignore
import FreeCADGui as Gui  # type: ignore

from .PalletLogging import get_logger

log = get_logger(__name__)

_ICONS_DIR    = os.path.join(os.path.dirname(__file__), "resources", "icons")
_ICON         = os.path.join(_ICONS_DIR, "PalletTool.svg")
_ICON_BOM     = os.path.join(_ICONS_DIR, "PalletBOM.svg")
_ICON_DRAW    = os.path.join(_ICONS_DIR, "PalletDrawing.svg")
_ICON_PDF     = os.path.join(_ICONS_DIR, "PalletPDF.svg")
_ICON_IMPORT  = os.path.join(_ICONS_DIR, "PalletImport.svg")
_ICON_VERBOSE      = os.path.join(_ICONS_DIR, "PalletVerbose.svg")
_ICON_STEP         = os.path.join(_ICONS_DIR, "PalletSTEP.svg")
_ICON_STEP_ALL     = os.path.join(_ICONS_DIR, "PalletSTEPAll.svg")
_ICON_DRAW_ALL     = os.path.join(_ICONS_DIR, "PalletDrawingAll.svg")
_ICON_PDF_ALL      = os.path.join(_ICONS_DIR, "PalletPDFAll.svg")

# ---------------------------------------------------------------------------
# Persistent preference helpers  (last-used folder for import dialog)
# ---------------------------------------------------------------------------

_PREF_PATH = "User parameter:BaseApp/Preferences/PalletTool"


def _get_last_folder() -> str:
    try:
        return App.ParamGet(_PREF_PATH).GetString("LastImportFolder", "")
    except Exception:  # noqa: BLE001
        return ""


def _set_last_folder(path: str) -> None:
    try:
        App.ParamGet(_PREF_PATH).SetString("LastImportFolder", path)
    except Exception:  # noqa: BLE001
        pass


def _get_last_pdf_folder(obj=None) -> str:
    """Return best default folder for PDF export.

    Priority: 1) saved preference  2) document file folder  3) last import folder
    """
    try:
        saved = App.ParamGet(_PREF_PATH).GetString("LastPDFFolder", "")
        if saved and os.path.isdir(saved):
            return saved
    except Exception:  # noqa: BLE001
        pass
    # Fall back to document folder
    try:
        if obj and obj.Document and obj.Document.FileName:
            folder = os.path.dirname(obj.Document.FileName)
            if os.path.isdir(folder):
                return folder
    except Exception:  # noqa: BLE001
        pass
    return _get_last_folder()


def _set_last_pdf_folder(path: str) -> None:
    try:
        App.ParamGet(_PREF_PATH).SetString("LastPDFFolder", path)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Verbose logging preference helpers
# ---------------------------------------------------------------------------

def _get_verbose_logging() -> bool:
    """Return True (default) when verbose debug logging is enabled."""
    try:
        return App.ParamGet(_PREF_PATH).GetBool("VerboseLogging", True)
    except Exception:  # noqa: BLE001
        return True


def _set_verbose_logging(val: bool) -> None:
    try:
        App.ParamGet(_PREF_PATH).SetBool("VerboseLogging", val)
    except Exception:  # noqa: BLE001
        pass


def _apply_verbose_logging() -> None:
    """Push the current preference into the logging system."""
    import logging as _logging  # noqa: PLC0415
    from .PalletLogging import set_console_level  # noqa: PLC0415
    level = _logging.DEBUG if _get_verbose_logging() else _logging.INFO
    set_console_level(level)


# Default quick-size values (mm)
_DEFAULT_W = 2000.0
_DEFAULT_L = 2200.0
_DEFAULT_H = 1800.0


# ---------------------------------------------------------------------------
# Quick size dialog  (shown before pallet creation)
# ---------------------------------------------------------------------------

class _QuickSizeDialog:
    """
    Simple W × L × H input dialog shown before creating a new pallet.
    Provides OK, Default (reset to defaults), and Cancel.
    """

    def __init__(self):
        try:
            from PySide6 import QtWidgets  # type: ignore
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore

        self._dlg = QtWidgets.QDialog()
        self._dlg.setWindowTitle("New Pallet — Quick Size")
        self._dlg.setMinimumWidth(320)

        layout = QtWidgets.QFormLayout(self._dlg)
        layout.setContentsMargins(16, 16, 16, 8)
        layout.setSpacing(8)

        def spin(val):
            w = QtWidgets.QDoubleSpinBox()
            w.setRange(1.0, 99999.0)
            w.setDecimals(0)
            w.setSuffix(" mm")
            w.setValue(val)
            return w

        self._w = spin(_DEFAULT_W)
        self._l = spin(_DEFAULT_L)
        self._h = spin(_DEFAULT_H)
        layout.addRow("Internal Width  (X):", self._w)
        layout.addRow("Internal Length (Y):", self._l)
        layout.addRow("Internal Height (Z):", self._h)

        btn_box = QtWidgets.QDialogButtonBox()
        ok_btn      = btn_box.addButton("OK",      QtWidgets.QDialogButtonBox.AcceptRole)
        default_btn = btn_box.addButton("Default", QtWidgets.QDialogButtonBox.ResetRole)
        cancel_btn  = btn_box.addButton("Cancel",  QtWidgets.QDialogButtonBox.RejectRole)  # noqa: F841

        ok_btn.clicked.connect(self._dlg.accept)
        default_btn.clicked.connect(self._reset)
        btn_box.rejected.connect(self._dlg.reject)
        layout.addRow(btn_box)

    def _reset(self):
        self._w.setValue(_DEFAULT_W)
        self._l.setValue(_DEFAULT_L)
        self._h.setValue(_DEFAULT_H)

    def exec(self):
        """Show dialog. Returns (accepted, width, length, height)."""
        accepted = self._dlg.exec_() == self._dlg.Accepted if hasattr(self._dlg, 'exec_') else self._dlg.exec() == 1
        return accepted, self._w.value(), self._l.value(), self._h.value()


# ---------------------------------------------------------------------------
# Create Pallet command
# ---------------------------------------------------------------------------

class CreatePalletCommand:
    """Create a new parametric Pallet object."""

    def GetResources(self) -> dict:
        return {
            "Pixmap": _ICON,
            "MenuText": "Create Pallet",
            "ToolTip": "Create a new parametric wooden pallet / crate",
        }

    def IsActive(self) -> bool:
        return True  # always available

    def Activated(self) -> None:
        log.info("CreatePalletCommand activated")
        from .PalletFeature import make_pallet  # noqa: PLC0415
        from .PalletTaskPanel import PalletTaskPanel  # noqa: PLC0415

        # Show quick W×L×H dialog first
        dlg = _QuickSizeDialog()
        accepted, w, l, h = dlg.exec()
        if not accepted:
            return  # user cancelled — don't create anything

        obj = make_pallet()
        obj.InternalWidth  = w
        obj.InternalLength = l
        obj.InternalHeight = h
        obj.Document.recompute()

        # Open full task panel for remaining parameters
        panel = PalletTaskPanel(obj)
        Gui.Control.showDialog(panel)


# ---------------------------------------------------------------------------
# Export BOM command
# ---------------------------------------------------------------------------

def _is_pallet(obj) -> bool:
    """
    Robust pallet check that survives FreeCAD restarts and module re-imports.
    Checks for characteristic properties rather than proxy class identity,
    which can differ between module incarnations after a crash/restart.
    """
    return (
        getattr(obj, "TypeId", "") == "Part::FeaturePython"
        and hasattr(obj, "InternalWidth")
        and hasattr(obj, "EnableSideWalls")
    )


class ExportBOMCommand:
    """Export a Bill-of-Materials CSV for the selected Pallet object."""

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_BOM,
            "MenuText": "Export BOM",
            "ToolTip":  "Export cut-list Bill of Materials as CSV",
        }

    def IsActive(self) -> bool:
        sel = Gui.Selection.getSelection()
        return len(sel) == 1 and _is_pallet(sel[0])

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415
        from .PalletBOM import export_bom  # noqa: PLC0415

        sel = Gui.Selection.getSelection()
        if not sel or not _is_pallet(sel[0]):
            App.Console.PrintWarning("PalletTool: Please select a Pallet object.\n")
            return
        obj = sel[0]

        default_name = f"{obj.Document.Name}_{obj.Name}_Pallet_BOM.csv"
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            None, "Save BOM CSV", default_name, "CSV Files (*.csv)"
        )
        if not path:
            return
        export_bom(obj, path)
        log.info("BOM exported to %s", path)
        App.Console.PrintMessage(f"PalletTool: BOM saved to {path}\n")


# ---------------------------------------------------------------------------
# Export Drawing command
# ---------------------------------------------------------------------------

class ExportDrawingCommand:
    """Insert a TechDraw page with top, front, and side views of the pallet."""

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_DRAW,
            "MenuText": "Create 2D Drawing from Part",
            "ToolTip":  "Add a TechDraw page with pallet orthographic views to the document",
        }

    def IsActive(self) -> bool:
        sel = Gui.Selection.getSelection()
        return len(sel) == 1 and _is_pallet(sel[0])

    def Activated(self) -> None:
        from .PalletDrawing import add_techdraw_page  # noqa: PLC0415

        sel = Gui.Selection.getSelection()
        if not sel or not _is_pallet(sel[0]):
            App.Console.PrintWarning("PalletTool: Please select a Pallet object.\n")
            return

        obj = sel[0]
        add_techdraw_page(obj)
        log.info("TechDraw page added for %s", obj.Name)


# ---------------------------------------------------------------------------
# Create drawings for ALL selected pallets
# ---------------------------------------------------------------------------

class CreateAllDrawingsCommand:
    """Create TechDraw pages for every selected Pallet object."""

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_DRAW_ALL,
            "MenuText": "Create Drawings for All Selected",
            "ToolTip":  "Add a TechDraw drawing page for each selected pallet object",
        }

    def IsActive(self) -> bool:
        sel = Gui.Selection.getSelection()
        return any(_is_pallet(o) for o in sel)

    def Activated(self) -> None:
        from .PalletDrawing import add_techdraw_page  # noqa: PLC0415

        pallets = [o for o in Gui.Selection.getSelection() if _is_pallet(o)]
        if not pallets:
            App.Console.PrintWarning("PalletTool: No pallet objects selected.\n")
            return

        done, skipped = 0, 0
        for obj in pallets:
            try:
                add_techdraw_page(obj)
                done += 1
                log.info("TechDraw page added for %s", obj.Name)
            except Exception as exc:  # noqa: BLE001
                log.warning("Failed to create drawing for %s: %s", obj.Name, exc)
                App.Console.PrintWarning(
                    f"PalletTool: Could not create drawing for '{obj.Name}': {exc}\n"
                )
                skipped += 1

        App.Console.PrintMessage(
            f"PalletTool: Created {done} drawing(s)"
            + (f", {skipped} failed." if skipped else ".") + "\n"
        )


# ---------------------------------------------------------------------------
# Export drawings of ALL selected pallets to individual PDFs
# ---------------------------------------------------------------------------

class ExportAllDrawingsPDFCommand:
    """Export TechDraw pages for every selected pallet to individual PDF files."""

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_PDF_ALL,
            "MenuText": "Export All Selected Drawings as PDF…",
            "ToolTip":  "Export each selected pallet's drawing page to a separate PDF file",
        }

    def IsActive(self) -> bool:
        sel = Gui.Selection.getSelection()
        return any(_is_pallet(o) for o in sel)

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415
        try:
            import TechDrawGui  # type: ignore  # noqa: PLC0415
        except ImportError:
            QtWidgets.QMessageBox.critical(
                None, "Export PDF", "TechDrawGui not available."
            )
            return

        pallets = [o for o in Gui.Selection.getSelection() if _is_pallet(o)]
        if not pallets:
            App.Console.PrintWarning("PalletTool: No pallet objects selected.\n")
            return

        # Check that all have a drawing page already
        missing = [o.Name for o in pallets
                   if o.Document.getObject(f"{o.Name}_Drawing") is None]
        if missing:
            answer = QtWidgets.QMessageBox.question(
                None,
                "Missing Drawings",
                f"The following pallets have no drawing yet:\n  " +
                "\n  ".join(missing) +
                "\n\nCreate missing drawings first, then export?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            )
            if answer == QtWidgets.QMessageBox.Yes:
                from .PalletDrawing import add_techdraw_page  # noqa: PLC0415
                for obj in pallets:
                    if obj.Document.getObject(f"{obj.Name}_Drawing") is None:
                        try:
                            add_techdraw_page(obj)
                        except Exception as exc:  # noqa: BLE001
                            App.Console.PrintWarning(
                                f"PalletTool: Could not create drawing for '{obj.Name}': {exc}\n"
                            )
            else:
                # Proceed with only those that have drawings
                pallets = [o for o in pallets
                           if o.Document.getObject(f"{o.Name}_Drawing") is not None]
                if not pallets:
                    return

        # Choose output folder
        last_folder = _get_last_pdf_folder(pallets[0])
        out_dir = QtWidgets.QFileDialog.getExistingDirectory(
            None, "Select Output Folder for PDF Files", last_folder
        )
        if not out_dir:
            return
        _set_last_pdf_folder(out_dir)

        done, skipped = 0, 0
        for obj in pallets:
            page = obj.Document.getObject(f"{obj.Name}_Drawing")
            if page is None:
                skipped += 1
                continue
            out_path = os.path.join(
                out_dir, f"{obj.Document.Name}_{obj.Name}.pdf"
            )
            try:
                TechDrawGui.exportPageAsPdf(page, out_path)
                App.Console.PrintMessage(f"PalletTool: PDF → {out_path}\n")
                log.info("PDF exported: %s", out_path)
                done += 1
            except Exception as exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    f"PalletTool: Export failed for '{obj.Name}': {exc}\n"
                )
                log.warning("PDF export failed for %s: %s", obj.Name, exc)
                skipped += 1

        msg = f"PalletTool: Exported {done} PDF(s) to {out_dir}"
        if skipped:
            msg += f", {skipped} failed."
        App.Console.PrintMessage(msg + "\n")
        QtWidgets.QMessageBox.information(
            None, "Export Complete",
            f"Exported {done} PDF file(s) to:\n{out_dir}"
            + (f"\n\n{skipped} export(s) failed — see Report View for details." if skipped else "")
        )


# ---------------------------------------------------------------------------
# Import pallet list command
# ---------------------------------------------------------------------------

class ImportPalletListCommand:
    """
    Batch-import pallets from a tab-separated text file.
    Creates one FCStd file per project, with each pallet offset along X.
    """

    def GetResources(self) -> dict:
        return {
            "Pixmap": _ICON_IMPORT,
            "MenuText": "Import Pallet List…",
            "ToolTip": (
                "Read a tab-separated list (Project, Part, W, L, H) and "
                "create one FCStd file per project with all pallets laid out in a row."
            ),
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415
        from .PalletImport import parse_import_file, create_pallets_from_rows  # noqa: PLC0415

        # --- choose the import file (remember last folder) ---
        start_folder = _get_last_folder()
        import_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            None,
            "Select Pallet Import List",
            start_folder,
            "Text files (*.txt *.tsv *.csv);;All files (*)",
        )
        if not import_path:
            return
        _set_last_folder(os.path.dirname(import_path))

        # --- choose the output directory ---
        output_dir = QtWidgets.QFileDialog.getExistingDirectory(
            None,
            "Select Output Folder for FCStd Files",
            os.path.dirname(import_path),
        )
        if not output_dir:
            return

        # --- parse ---
        rows, errors = parse_import_file(import_path)

        if errors and not rows:
            QtWidgets.QMessageBox.critical(
                None,
                "Import Failed",
                "No valid rows found.\n\n" + "\n".join(errors),
            )
            return

        # --- create documents ---
        try:
            saved = create_pallets_from_rows(rows, output_dir)
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.critical(
                None, "Import Error", f"Error during import:\n{exc}"
            )
            log.exception("ImportPalletListCommand error")
            return

        # --- result report ---
        msg_lines = [f"Created {len(saved)} file(s):"]
        for path in saved:
            msg_lines.append(f"  • {path}")
        if errors:
            msg_lines.append("")
            msg_lines.append(f"{len(errors)} warning(s):")
            msg_lines.extend(f"  ! {e}" for e in errors)

        result_msg = "\n".join(msg_lines)
        App.Console.PrintMessage("PalletTool Import:\n" + result_msg + "\n")

        box = QtWidgets.QMessageBox(None)
        box.setWindowTitle("Pallet Import Complete")
        box.setText(f"Imported {len(rows)} pallet(s) into {len(saved)} file(s).\n\nOpen the created files now?")
        box.setDetailedText(result_msg)
        box.setStandardButtons(
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
        )
        box.setDefaultButton(QtWidgets.QMessageBox.Yes)
        answer = box.exec_() if hasattr(box, "exec_") else box.exec()

        if answer == QtWidgets.QMessageBox.Yes:
            for path in saved:
                try:
                    App.openDocument(path)
                    log.info("Opened: %s", path)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(f"PalletTool: Could not open {path}: {exc}\n")


# ---------------------------------------------------------------------------
# Help command
# ---------------------------------------------------------------------------

_HELP_TEXT = """\
PALLET TOOL — Quick Reference
══════════════════════════════════════════════════════════════

CREATING A PALLET
  1. Switch to the "Pallet Tool" workbench.
  2. Click  Create Pallet  (toolbar or menu).
  3. Enter Internal Width × Length × Height → OK.
  4. Adjust all parameters in the Task Panel on the right.
  5. Click  Refresh  to preview changes without closing.
  6. Click  OK  to confirm and close the panel.

EDITING AN EXISTING PALLET
  • Double-click the pallet object in the Model tree
    to re-open the Task Panel.
  • Or: select the pallet → Data tab (bottom panel) →
    click any value, change it, press Enter.
    FreeCAD regenerates the shape automatically.
  • To force regeneration: right-click the object in the
    Model tree → Mark to recompute → press  Ctrl+Space
    (or menu  Edit → Refresh).

WALL / COVER OPTIONS  (in Task Panel — "Walls" section)
  ☑ Enable Side Walls   — left and right faces
  ☑ Enable End Walls    — front and back faces
  ☑ Enable Cover        — top lid (frame + panel)

EXPORT BILL OF MATERIALS (BOM)
  1. Click on a pallet in the 3D view or the Model tree
     to select it (it highlights).
  2. Menu  Pallet Tool → Export BOM
     or click the BOM toolbar button.
  3. Choose a save location → CSV file is written with
     a cut-list of every timber piece (runners, planks,
     wall members, panels).

EXPORT 2D DRAWING
  1. Select a pallet (same as above).
  2. Menu  Pallet Tool → Export 2D Drawing.
  3. A TechDraw page is added to the document with:
       • Top view (plan)
       • Front elevation
       • Side elevation
       • Dimension annotation block
  4. Switch to the TechDraw workbench to print or
     export the page as PDF / SVG.
  Note: the drawing uses a simplified bounding-box shape
  to keep FreeCAD stable on complex crates.

BATCH IMPORT FROM FILE
  1. Prepare a text file (semicolon-separated):
       # Project;Part;Width;Length;Height
       Yushima;Housing_Runner;1920;2864;2050
       Yushima;EUR_Pallet;800;1200;500
  2. Click  Import Pallet List…  in the menu.
  3. Select your .txt file, then choose an output folder.
  4. One  .FCStd  file is created per project name.
     Pallets are spaced 100 mm apart along the X axis.
  5. Choose  Yes  to open the files immediately.

FILE FORMAT EXAMPLE
  File:  Palete_NotranjeDimenzije.txt
  ─────────────────────────────────────
  # Project;Part;Width;Length;Height
  Yushima;Housing_Runner;1920;2864;2050
  Yushima;Nozzle1_Assembly;864;2148;510
  Yushima;Nozzle2_Assembly;1043;2041;510
  Yushima;Biforcation;1375;2194;575
  Yushima;EUR_Pallet;800;1200;500

  Delimiter: semicolon  ;  (auto-detected: also tab or comma)
  Decimal separator: comma or dot both accepted.
  Lines starting with # are ignored (comments).

══════════════════════════════════════════════════════════════
"""


class HelpCommand:
    """Show the Pallet Tool quick-reference help dialog."""

    def GetResources(self) -> dict:
        return {
            "MenuText": "Pallet Tool Help…",
            "ToolTip": "Show usage instructions for the Pallet Tool",
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415

        dlg = QtWidgets.QDialog()
        dlg.setWindowTitle("Pallet Tool — Help")
        dlg.setMinimumWidth(600)
        dlg.setMinimumHeight(520)

        layout = QtWidgets.QVBoxLayout(dlg)
        te = QtWidgets.QPlainTextEdit()
        te.setReadOnly(True)
        te.setPlainText(_HELP_TEXT)
        te.setFont(_monospace_font())
        layout.addWidget(te)

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(dlg.accept)
        layout.addWidget(close_btn)

        dlg.exec_() if hasattr(dlg, "exec_") else dlg.exec()


def _monospace_font():
    try:
        from PySide6.QtGui import QFont  # type: ignore  # noqa: PLC0415
    except ImportError:
        from PySide2.QtGui import QFont  # type: ignore  # noqa: PLC0415
    f = QFont("Consolas")
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(9)
    return f


# ---------------------------------------------------------------------------
# Export PDF command
# ---------------------------------------------------------------------------

def _is_drawing_page(obj) -> bool:
    """Return True if obj is a TechDraw DrawPage (e.g. a *_Drawing page)."""
    return getattr(obj, "TypeId", "") == "TechDraw::DrawPage"


# Map option key → view object names shown on the page
_PDF_VIEW_OBJECTS: dict[str, list[str]] = {
    "front": ["FrontView", "Dim_front"],
    "side":  ["SideView",  "Dim_side"],
    "top":   ["TopView",   "Dim_top"],
    "iso":   ["IsoView",   "Dim_iso"],
}

_PDF_OPTIONS = [
    ("full",  "Full Page  (all views + annotation)"),
    ("front", "Front View  — elevation  (W × H)"),
    ("side",  "Side View  — end elevation  (L × H)"),
    ("top",   "Top View  — plan  (W × L)"),
    ("iso",   "Isometric View"),
]


class _PDFExportDialog:
    """Checkbox dialog for choosing which views to include in the exported PDF.

    "Full Page" (pre-checked) exports the complete drawing as-is.
    Uncheck it to enable individual view checkboxes — any combination can be
    selected and all chosen views will appear on one page (others hidden).
    """

    def __init__(self, page):
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415

        present = {v.Name for v in page.Views}

        self._dlg = QtWidgets.QDialog()
        self._dlg.setWindowTitle("Export Drawing as PDF")
        self._dlg.setMinimumWidth(340)

        layout = QtWidgets.QVBoxLayout(self._dlg)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(5)

        # --- "Full Page" toggle ---
        self._full_cb = QtWidgets.QCheckBox("Full Page  (all views + annotation)")
        self._full_cb.setChecked(True)
        layout.addWidget(self._full_cb)

        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setFrameShadow(QtWidgets.QFrame.Sunken)
        layout.addWidget(sep)

        layout.addWidget(QtWidgets.QLabel("  — or select individual views:"))

        # --- Per-view checkboxes ---
        self._view_cbs: list = []
        for key, label in _PDF_OPTIONS:
            if key == "full":
                continue
            needed = _PDF_VIEW_OBJECTS.get(key, [])
            if not any(n in present for n in needed):
                continue   # view not on this page
            cb = QtWidgets.QCheckBox(f"    {label}")
            cb.setProperty("view_key", key)
            cb.setChecked(True)
            cb.setEnabled(False)   # disabled while "Full Page" is ticked
            layout.addWidget(cb)
            self._view_cbs.append(cb)

        # Enable/disable individual checkboxes when "Full Page" changes
        def _on_full_toggled(checked: bool) -> None:
            for cb in self._view_cbs:
                cb.setEnabled(not checked)
        self._full_cb.toggled.connect(_on_full_toggled)

        btn_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        btn_box.accepted.connect(self._dlg.accept)
        btn_box.rejected.connect(self._dlg.reject)
        layout.addWidget(btn_box)

    def exec(self) -> tuple[bool, list]:
        """Return (accepted, list_of_view_keys).

        Returns ``["full"]`` when Full Page is checked, or a list of selected
        keys such as ``["front", "iso"]`` for individual views.
        """
        accepted = (
            self._dlg.exec_() == 1
            if hasattr(self._dlg, "exec_")
            else self._dlg.exec() == 1
        )
        if not accepted:
            return False, ["full"]
        if self._full_cb.isChecked():
            return True, ["full"]
        selected = [cb.property("view_key") for cb in self._view_cbs if cb.isChecked()]
        return True, selected if selected else ["full"]   # fallback if nothing ticked


def _export_selected_views_pdf(page, view_keys: list, output_path: str) -> None:
    """Export only the specified views by temporarily hiding everything else.

    view_keys: list of keys from _PDF_VIEW_OBJECTS, e.g. ["front", "iso"].
    The DimAnnotation block is always kept visible.
    The page is restored to its original state after export.
    """
    import TechDrawGui  # noqa: PLC0415

    keep: set[str] = set()
    for k in view_keys:
        keep.update(_PDF_VIEW_OBJECTS.get(k, []))
    keep.add("DimAnnotation")

    hidden = []
    for v in page.Views:
        if v.Name not in keep:
            try:
                if getattr(v, "Visibility", True):
                    v.Visibility = False
                    hidden.append(v)
            except Exception:  # noqa: BLE001
                pass

    log.debug("PDF export views=%s: keeping %s, hiding %d objects",
              view_keys, sorted(keep), len(hidden))
    try:
        TechDrawGui.exportPageAsPdf(page, output_path)
    finally:
        for v in hidden:
            try:
                v.Visibility = True
            except Exception:  # noqa: BLE001
                pass


class ExportPDFCommand:
    """Export the selected pallet's drawing page to a PDF file.

    Active when either:
    • a Pallet object is selected (the command looks up its _Drawing page), or
    • a TechDraw DrawPage is selected directly.
    """

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_PDF,
            "MenuText": "Export PDF…",
            "ToolTip":  "Export the pallet TechDraw drawing to a PDF file",
        }

    def IsActive(self) -> bool:
        sel = Gui.Selection.getSelection()
        if len(sel) != 1:
            return False
        return _is_pallet(sel[0]) or _is_drawing_page(sel[0])

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415
        try:
            import TechDrawGui  # type: ignore  # noqa: PLC0415
        except ImportError:
            QtWidgets.QMessageBox.critical(
                None, "Export PDF", "TechDrawGui not available."
            )
            return

        sel = Gui.Selection.getSelection()
        if not sel:
            return
        selected = sel[0]

        # Resolve the DrawPage from either the pallet or a direct page selection
        if _is_drawing_page(selected):
            page = selected
            doc  = page.Document
        elif _is_pallet(selected):
            obj  = selected
            doc  = obj.Document
            page_name = f"{obj.Name}_Drawing"
            page = doc.getObject(page_name)
            if page is None:
                answer = QtWidgets.QMessageBox.question(
                    None,
                    "Missing Drawing",
                    f"No drawing found for '{obj.Name}'.\n\nCreate it now and then export?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                )
                if answer != QtWidgets.QMessageBox.Yes:
                    return
                from .PalletDrawing import add_techdraw_page  # noqa: PLC0415
                try:
                    add_techdraw_page(obj)
                except Exception as exc:  # noqa: BLE001
                    QtWidgets.QMessageBox.critical(
                        None, "Export PDF",
                        f"Could not create drawing for '{obj.Name}':\n{exc}"
                    )
                    return
                page = doc.getObject(page_name)
                if page is None:
                    return
        else:
            return

        # --- View selection ---
        view_dlg = _PDFExportDialog(page)
        ok, view_keys = view_dlg.exec()
        if not ok:
            return

        # --- File path ---
        last_folder = _get_last_pdf_folder(page)
        base_name   = page.Name.replace("_Drawing", "")
        if view_keys == ["full"]:
            view_suffix = ""
        else:
            view_suffix = "_" + "+".join(view_keys)
        default_path = os.path.join(
            last_folder, f"{doc.Name}_{base_name}{view_suffix}.pdf"
        )

        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            None, "Save PDF", default_path, "PDF Files (*.pdf)"
        )
        if not path:
            return
        _set_last_pdf_folder(os.path.dirname(path))

        try:
            if view_keys == ["full"]:
                TechDrawGui.exportPageAsPdf(page, path)
            else:
                _export_selected_views_pdf(page, view_keys, path)
            App.Console.PrintMessage(f"PalletTool: PDF saved → {path}\n")
            log.info("PDF exported (%s): %s", view_keys, path)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(
                None, "Export PDF — Error", f"Export failed:\n{exc}"
            )
            log.exception("ExportPDFCommand failed")


# ---------------------------------------------------------------------------
# STEP export helpers
# ---------------------------------------------------------------------------

def _get_last_step_folder(obj=None) -> str:
    try:
        saved = App.ParamGet(_PREF_PATH).GetString("LastSTEPFolder", "")
        if saved and os.path.isdir(saved):
            return saved
    except Exception:  # noqa: BLE001
        pass
    try:
        if obj and obj.Document and obj.Document.FileName:
            folder = os.path.dirname(obj.Document.FileName)
            if os.path.isdir(folder):
                return folder
    except Exception:  # noqa: BLE001
        pass
    return _get_last_folder()


def _set_last_step_folder(path: str) -> None:
    try:
        App.ParamGet(_PREF_PATH).SetString("LastSTEPFolder", path)
    except Exception:  # noqa: BLE001
        pass


def _export_step(obj, out_path: str) -> None:
    """Export *obj* shape to a STEP file at *out_path*.

    Uses Part.export() which works headlessly and supports AP214 STEP.
    """
    import Part  # noqa: PLC0415
    if not getattr(obj, "Shape", None) or not obj.Shape.isValid():
        raise ValueError(f"'{obj.Name}' has no valid shape to export.")
    Part.export([obj], out_path)
    log.info("STEP exported: %s", out_path)


# ---------------------------------------------------------------------------
# Export STEP commands
# ---------------------------------------------------------------------------

class ExportSTEPCommand:
    """Export the selected pallet shape to a single STEP file."""

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_STEP,
            "MenuText": "Export Selected as STEP…",
            "ToolTip":  "Export the selected pallet shape to a STEP (.step) file",
        }

    def IsActive(self) -> bool:
        sel = Gui.Selection.getSelection()
        return len(sel) == 1 and _is_pallet(sel[0])

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415

        sel = Gui.Selection.getSelection()
        if not sel or not _is_pallet(sel[0]):
            App.Console.PrintWarning("PalletTool: Please select a Pallet object.\n")
            return
        obj = sel[0]

        last_folder = _get_last_step_folder(obj)
        default_path = os.path.join(
            last_folder, f"{obj.Document.Name}_{obj.Name}.step"
        )
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            None, "Export STEP", default_path,
            "STEP Files (*.step *.stp);;All Files (*)"
        )
        if not path:
            return
        if not path.lower().endswith((".step", ".stp")):
            path += ".step"
        _set_last_step_folder(os.path.dirname(path))

        try:
            _export_step(obj, path)
            App.Console.PrintMessage(f"PalletTool: STEP saved → {path}\n")
        except Exception as exc:  # noqa: BLE001
            QtWidgets.QMessageBox.critical(
                None, "Export STEP — Error", f"Export failed:\n{exc}"
            )
            log.exception("ExportSTEPCommand failed")


class ExportAllSTEPCommand:
    """Export all selected pallets (or all in document) to individual STEP files."""

    def GetResources(self) -> dict:
        return {
            "Pixmap":   _ICON_STEP_ALL,
            "MenuText": "Export All as STEP…",
            "ToolTip":  "Export every pallet in the document to its own STEP file",
        }

    def IsActive(self) -> bool:
        doc = App.ActiveDocument
        if doc is None:
            return False
        return any(_is_pallet(o) for o in doc.Objects)

    def Activated(self) -> None:
        try:
            from PySide6 import QtWidgets  # type: ignore  # noqa: PLC0415
        except ImportError:
            from PySide2 import QtWidgets  # type: ignore  # noqa: PLC0415

        doc = App.ActiveDocument
        if doc is None:
            return

        # Use selected pallets if any, otherwise all pallets in the document
        sel_pallets = [o for o in Gui.Selection.getSelection() if _is_pallet(o)]
        all_pallets = [o for o in doc.Objects if _is_pallet(o)]
        pallets = sel_pallets if sel_pallets else all_pallets

        if not pallets:
            App.Console.PrintWarning("PalletTool: No pallet objects found.\n")
            return

        last_folder = _get_last_step_folder(pallets[0])
        out_dir = QtWidgets.QFileDialog.getExistingDirectory(
            None, "Select Output Folder for STEP Files", last_folder
        )
        if not out_dir:
            return
        _set_last_step_folder(out_dir)

        done, skipped = 0, 0
        for obj in pallets:
            out_path = os.path.join(
                out_dir, f"{doc.Name}_{obj.Name}.step"
            )
            try:
                _export_step(obj, out_path)
                App.Console.PrintMessage(f"PalletTool: STEP → {out_path}\n")
                done += 1
            except Exception as exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    f"PalletTool: Export failed for '{obj.Name}': {exc}\n"
                )
                log.warning("STEP export failed for %s: %s", obj.Name, exc)
                skipped += 1

        msg = f"PalletTool: Exported {done} STEP file(s) to {out_dir}"
        if skipped:
            msg += f", {skipped} failed."
        App.Console.PrintMessage(msg + "\n")
        QtWidgets.QMessageBox.information(
            None, "Export Complete",
            f"Exported {done} STEP file(s) to:\n{out_dir}"
            + (f"\n\n{skipped} export(s) failed — see Report View for details." if skipped else "")
        )


# ---------------------------------------------------------------------------
# Verbose logging toggle command
# ---------------------------------------------------------------------------

class ToggleVerboseLoggingCommand:
    """Toolbar toggle: show detailed scale/layout debug messages in Report View."""

    def GetResources(self) -> dict:
        # "Checkable": True  → toggle button; starts checked (verbose ON by default)
        return {
            "Pixmap":    _ICON_VERBOSE,
            "MenuText":  "Verbose Logging",
            "ToolTip":   (
                "Toggle verbose debug logging.\n"
                "When ON: scale calculations, bounding-box values, and view\n"
                "placement details appear in the Report View.\n"
                "When OFF: only important messages are shown."
            ),
            "Checkable": True,
        }

    def IsActive(self) -> bool:
        return True

    def Activated(self) -> None:
        new_val = not _get_verbose_logging()
        _set_verbose_logging(new_val)
        _apply_verbose_logging()
        state = "ON  (DEBUG level)" if new_val else "OFF (INFO level)"
        App.Console.PrintMessage(f"PalletTool: Verbose logging {state}\n")
        log.debug("Verbose logging toggled → %s", new_val)


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register_commands() -> None:
    # Apply saved verbose-logging preference before any drawing commands run.
    _apply_verbose_logging()

    Gui.addCommand("Pallet_ImportList",         ImportPalletListCommand())
    Gui.addCommand("Pallet_CreatePallet",       CreatePalletCommand())
    Gui.addCommand("Pallet_ExportDrawing",      ExportDrawingCommand())
    Gui.addCommand("Pallet_CreateAllDrawings",  CreateAllDrawingsCommand())
    Gui.addCommand("Pallet_ExportBOM",          ExportBOMCommand())
    Gui.addCommand("Pallet_ExportPDF",          ExportPDFCommand())
    Gui.addCommand("Pallet_ExportAllPDF",       ExportAllDrawingsPDFCommand())
    Gui.addCommand("Pallet_ExportSTEP",         ExportSTEPCommand())
    Gui.addCommand("Pallet_ExportAllSTEP",      ExportAllSTEPCommand())
    Gui.addCommand("Pallet_ToggleVerbose",      ToggleVerboseLoggingCommand())
    Gui.addCommand("Pallet_Help",               HelpCommand())
    log.debug("PalletTool commands registered")
