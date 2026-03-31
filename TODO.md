# TODO — FreeCAD Pallet Tool

GitHub-issue-style checklist, broken into milestones.
Each item maps to one or more commits / PRs.

---

## Milestone 1 — Parametric Pallet Base (Runners + Deck Planks)

### M1.1 — Project Scaffold
- [x] Create repository with `src/PalletTool/`, `tests/`, `docs/`, `resources/`
- [x] Add `pyproject.toml` with project metadata and `[tool.ruff]` config
- [x] Add `LICENSE` (MIT)
- [x] Add `README.md` with install + usage instructions
- [x] Add `.github/workflows/ci.yml` (lint + test + release draft)

### M1.2 — Logging
- [x] Implement `PalletLogging.py` with `get_logger()` helper
- [x] `RotatingFileHandler` writing to FreeCAD user data dir
- [x] `_FreeCADConsoleHandler` forwarding to FreeCAD Report View
- [ ] Test log file creation on Windows + Linux + macOS

### M1.3 — Geometry Layer
- [x] Define `PalletParams` dataclass with all parameters + defaults
- [x] Implement `compute_runner_boxes()` with even distribution across width
- [x] Implement `compute_deck_plank_boxes()` with auto fill + manual count
- [x] Implement `overall_width()`, `overall_length()`, `deck_z_bottom()`, `runner_z_bottom()`
- [ ] Validate edge cases: single runner, zero gap, very small internal width

### M1.4 — FeaturePython Object
- [x] `PalletObject.__init__()` registers all `App::Property*` in correct groups
- [x] `PalletObject.execute()` builds compound and assigns to `obj.Shape`
- [x] `PalletObject.onChanged()` logs property changes
- [x] `dumps()` / `loads()` for document serialisation
- [x] `onDocumentRestored()` re-attaches proxy after file load
- [ ] Test recompute with invalid/extreme values (should not crash, log error)

### M1.5 — ViewProvider
- [x] `PalletViewProvider.getIcon()` returns SVG path
- [x] `PalletViewProvider.setEdit()` opens Task Panel on double-click
- [ ] Add custom display mode (coloured by component type)

### M1.6 — Unit Tests (no FreeCAD required)
- [x] `test_geometry.py` covers runners, deck planks, z-levels, overall dims
- [x] `test_bom.py` covers layout counting
- [ ] Achieve ≥ 80% line coverage on `PalletGeometry.py`
- [ ] Add parametrised tests with edge-case inputs (using `@pytest.mark.parametrize`)

---

## Milestone 2 — Side Frame + Reinforcement Posts + Outer Panel

### M2.1 — Side Wall Geometry
- [x] Implement `compute_side_wall_members()` (bottom rail, top rail, vertical posts)
- [x] Implement `compute_side_wall_panel()` (outer skin, single rectangle)
- [x] Implement `compute_end_wall_members()` and `compute_end_wall_panel()`
- [x] Post spacing logic `_wall_post_x_positions()` respects `ReinforcementSpacing`
- [ ] Verify posts don't duplicate at corners when rails + posts overlap

### M2.2 — Enable/Disable Toggles
- [x] `EnableSideWalls` property skips wall computation when False
- [x] `EnableEndWalls` property skips end wall computation when False
- [ ] Ensure overall_width/length correctly accounts for toggled walls

### M2.3 — Outer Panel Positioning
- [x] Panel placed outside frame members (`x = InternalWidth + FrameMemberWidth` for right wall)
- [ ] Verify no gap or overlap between panel and frame in 3D view
- [ ] Add option: inner panel (inside frame) vs outer panel (outside frame)

### M2.4 — Unit Tests
- [ ] Test side wall member count for various wall lengths
- [ ] Test post count increases proportionally with wall length / ReinforcementSpacing
- [ ] Test panel position relative to internal cavity

---

## Milestone 3 — UI, Packaging, Presets, BOM, Drawing

### M3.1 — Task Panel
- [x] `PalletTaskPanel` built in pure Python (no `.ui` file required)
- [x] All properties have corresponding widgets
- [x] `DeckPlankCount` spin box disabled when `DeckFullCoverage` is checked
- [x] `accept()` writes all values back and triggers `doc.recompute()`
- [x] `reject()` closes without changes
- [ ] Add live preview (recompute on slider change) — optional / performance concern
- [ ] Add validation: show red border if InternalWidth < 2 × RunnerWidth

### M3.2 — Presets
- [x] `PalletPresets.py` with `EURO_PALLET` and `CRATE_1000x1200` dicts
- [x] Task Panel "Apply Euro Pallet Preset" button
- [ ] Dropdown to select from `ALL_PRESETS` dict
- [ ] Allow saving custom preset to user config file (JSON)

### M3.3 — BOM Export
- [x] `PalletBOM.py` with `generate_bom()` returning `list[BOMLine]`
- [x] `export_bom()` writes CSV with description, dimensions, count, total length, volume
- [x] `ExportBOMCommand` opens QFileDialog for save path
- [ ] Add summary row (total timber volume, total panel area)
- [ ] Export to XLSX (optional, requires openpyxl)

### M3.3b — STEP Export Validation
- [ ] **Test STEP import in target software** (e.g. Fusion 360, SolidWorks, CAM tool) to verify geometry integrity
- [ ] **Determine if rotation/positioning is needed**: check whether the default FreeCAD orientation (Length=Y, Width=X, Height=Z) is acceptable or if a transform is required before/during export
- [ ] If transform is needed: add radio-button dialog to choose reference corner (default: bottom-left-front) and apply rotation so Length=X, Width=Y, Height=Z before calling `Part.export()`

### M3.4 — TechDraw 2D Drawing
- [x] `PalletDrawing.py` with `add_techdraw_page()` creating Top/Front/Side views
- [ ] Automatic dimension lines for InternalWidth, InternalLength, InternalHeight
- [ ] Title block population (object name, date, author)
- [ ] Export drawing to SVG/PDF via TechDraw's built-in export

### M3.5 — Icons and Resources
- [ ] Design `PalletTool.svg` workbench icon (256×256, clean line art of a pallet)
- [ ] Add toolbar icons for Create/BOM/Drawing commands
- [ ] Verify icon loads correctly in FreeCAD toolbar

### M3.6 — Packaging
- [x] `pyproject.toml` with correct metadata
- [ ] Add `package_data` to include `resources/` directory
- [ ] Verify manual installation via Mod/ directory
- [ ] Submit to FreeCAD Addon Manager metadata list (separate PR to FreeCAD-addons repo)
- [ ] **Build installable `.exe` for Windows** — NSIS or Inno Setup script that copies `src/PalletTool/` into the FreeCAD `Mod/` directory and registers the workbench; test on a clean PC without dev tools installed

---

## Milestone 4 — Tests, CI, Release

### M4.1 — Test Coverage
- [x] `tests/test_geometry.py` (pure Python, 20+ test functions)
- [x] `tests/test_bom.py` (pure Python)
- [x] `tests/generate_sample.py` (headless FCStd generation)
- [ ] Add `tests/test_presets.py` (validate all preset dicts have required keys)
- [ ] Integration test: run `generate_sample.py` in CI with FreeCAD AppImage

### M4.2 — CI / GitHub Actions
- [x] `ci.yml` with lint (ruff) + test (pytest + coverage) + release draft jobs
- [ ] Add FreeCAD AppImage download step for integration tests
- [ ] Add `codecov` badge to README
- [ ] Add ruff badge to README

### M4.3 — Release Tagging
- [x] CI auto-creates draft GitHub Release on push to `main`
- [ ] Write `CHANGELOG.md` (keep-a-changelog format)
- [ ] Tag `v0.1.0` after M1–M3 complete
- [ ] Publish release with source zip + sample FCStd attached

### M4.4 — Documentation
- [x] `README.md` with install + quick start + parameter table
- [x] `docs/architecture.md` with coordinate system, object model, logging
- [ ] Add `docs/user_guide.md` with step-by-step screenshots
- [ ] Add `docs/developer_guide.md` with how to add new member types

---

## Backlog / Nice-to-Have

- [ ] **Bonus**: Euro pallet bottom-board notches (fork entry cutouts) — requires boolean subtraction
- [ ] **Bonus**: Chamfered/rounded timber edges for realistic appearance
- [ ] **Bonus**: Material colour assignments per component type in ViewProvider
- [ ] **Bonus**: Export complete cut-list sorted by timber cross-section
- [ ] **Bonus**: Import parameters from JSON / CSV
- [ ] **Bonus**: Snap to standard timber sizes (verify dimensions match stock sizes)
- [ ] **Bonus**: FreeCAD Spreadsheet-driven parameters (link properties to cells)
