# PalletTool — Installation Guide

## Requirements
- Windows 10 / 11
- FreeCAD 1.0 (download from https://www.freecad.org)

---

## Option A — Installer EXE (recommended for new users)

1. Download and install **FreeCAD 1.0** from https://www.freecad.org
   Use the default installation path.

2. Run **`PalletTool_Setup.exe`**
   *(found in the `installer\Output\` folder, or provided as a release download)*

3. Click through the installer — no options to change.
   It copies the add-on into:
   `C:\Users\<YourName>\AppData\Roaming\FreeCAD\Mod\PalletTool\`

4. **Start FreeCAD.**
   In the workbench dropdown (top-left), select **Pallet Tool**.
   The toolbar appears automatically.

> **Building the installer yourself:**
> Install [Inno Setup 6](https://jrsoftware.org/isinfo.php), then right-click
> `installer\PalletTool_Setup.iss` → *Compile*.
> The output file is `installer\Output\PalletTool_Setup.exe`.

---

## Option B — Manual copy (developers / no installer)

1. Install FreeCAD 1.0.

2. Copy the `src\PalletTool` folder to:
   `%APPDATA%\FreeCAD\Mod\PalletTool\`
   *(paste `%APPDATA%\FreeCAD\Mod` into File Explorer's address bar to navigate there)*

   The result should look like:
   ```
   C:\Users\<YourName>\AppData\Roaming\FreeCAD\Mod\PalletTool\
       InitGui.py
       __init__.py
       PalletCommands.py
       PalletFeature.py
       PalletGeometry.py
       PalletTaskPanel.py
       PalletImport.py
       PalletBOM.py
       PalletDrawing.py
       PalletLogging.py
       PalletPresets.py
       resources\
           icons\
               PalletTool.svg
   ```

3. Start FreeCAD. Select **Pallet Tool** from the workbench dropdown.

---

## Option C — Developer symlink (live editing)

Run **Command Prompt as Administrator**:
```
mklink /D "%APPDATA%\FreeCAD\Mod\PalletTool" "D:\007_Repository\PalletsDrawer\src\PalletTool"
```
Changes to the source files are reflected immediately after restarting FreeCAD.

---

## First steps

### Create a pallet manually

1. Switch to **Pallet Tool** workbench.
2. Click **Create Pallet** in the toolbar.
3. Enter the internal dimensions (Width × Length × Height) → **OK**.
4. The Task Panel opens on the right — adjust walls, frame, cover etc.
5. Click **Refresh** to update the 3D view without closing.
6. Click **OK** when done.

### Import a list of pallets from a file

1. Prepare a semicolon-separated text file. Example (`Palete_NotranjeDimenzije.txt`):
   ```
   # Project;Part;Width;Length;Height
   Yushima;Housing_Runner;1920;2864;2050
   Yushima;Nozzle1_Assembly;864;2148;510
   Yushima;Nozzle2_Assembly;1043;2041;510
   Yushima;Biforcation;1375;2194;575
   Yushima;EUR_Pallet;800;1200;500
   ```
   - First column = **Project** → one `.FCStd` file per unique project name
   - Second column = **Part** → object name inside the file
   - Columns 3–5 = **Width ; Length ; Height** (internal dimensions, mm)
   - Lines starting with `#` are ignored
   - Decimal separator: `,` or `.` both work

2. In FreeCAD → menu **Pallet Tool → Import Pallet List…**
3. Select the `.txt` file.
4. Select the output folder where `.FCStd` files will be saved.
5. Click **Yes** to open the files in FreeCAD immediately.

Each pallet within a project is automatically placed 100 mm apart along the X axis.

A pre-made example output is included at `installer\examples\Yushima.FCStd`.

---

## Editing an existing pallet

| Action | How |
|--------|-----|
| Open parameters | Double-click the pallet in the Model tree |
| Change a single value | Select the pallet → Data tab (bottom panel) → click a value |
| Force regeneration | Right-click → **Mark to recompute** → press **Ctrl+Space** |
| Live preview | Task Panel → change values → click **Refresh** |

---

## In-app help

Menu **Pallet Tool → Pallet Tool Help…** shows this reference inside FreeCAD.

---

## Uninstall

**If installed with the EXE:** Windows Settings → Apps → *PalletTool* → Uninstall.

**If installed manually:** delete the folder
`%APPDATA%\FreeCAD\Mod\PalletTool\`
