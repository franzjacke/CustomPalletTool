"""
InitGui.py
----------
FreeCAD executes this file after the GUI (FreeCADGui) is fully initialised.
This is the correct place to register workbenches in all FreeCAD versions.
"""

import os
import FreeCAD
import FreeCADGui as Gui

class PalletToolWorkbench(Gui.Workbench):
    """Main workbench class for the Pallet Tool."""

    MenuText = "Pallet Tool"
    ToolTip  = "Parametric wooden pallet and crate generator"
    # Compute icon path inline — module-level variables are not accessible
    # inside class bodies when FreeCAD runs this file via exec().
    Icon = os.path.join(
        FreeCAD.getUserAppDataDir(), "Mod", "PalletTool", "resources", "icons", "PalletTool.svg"
    )

    def Initialize(self) -> None:
        import sys
        mod_dir = os.path.join(FreeCAD.getUserAppDataDir(), "Mod")
        if mod_dir not in sys.path:
            sys.path.insert(0, mod_dir)
        from PalletTool.PalletCommands import register_commands
        register_commands()
        self.list = [
            "Pallet_ImportList",
            "Pallet_CreatePallet",
            "Separator",
            "Pallet_ExportDrawing",
            "Pallet_CreateAllDrawings",
            "Pallet_ExportBOM",
            "Pallet_ExportPDF",
            "Pallet_ExportAllPDF",
            "Pallet_ExportSTEP",
            "Pallet_ExportAllSTEP",
            "Separator",
            "Pallet_ToggleVerbose",
        ]
        self.appendToolbar("Pallet Tool", self.list)
        self.appendMenu("Pallet Tool", self.list + ["Pallet_Help"])

    def Activated(self) -> None:
        import FreeCAD as App
        App.Console.PrintMessage("PalletTool workbench activated.\n")

    def Deactivated(self) -> None:
        pass

    def GetClassName(self) -> str:
        return "Gui::PythonWorkbench"


Gui.addWorkbench(PalletToolWorkbench())
