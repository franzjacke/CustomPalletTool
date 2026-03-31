# Architecture Notes

## Add-on Type: Workbench (recommended over Macro or bare Add-on)

| Option | Pros | Cons |
|---|---|---|
| **Macro** | Single file, trivial to share | No persistent object, no recompute, no Task Panel integration |
| **Bare Addon** | Flexible | Must register commands manually, no menu/toolbar auto-management |
| **Workbench ✅** | Full menu/toolbar, proper FeaturePython lifecycle, Addon Manager support | Slightly more boilerplate |

A **Workbench** is the right choice because:
- It integrates natively with FreeCAD's Addon Manager for distribution.
- `FeaturePython` objects persist in `.FCStd` files with full recompute support.
- The `Workbench` class auto-manages toolbar and menu registration.

---

## Coordinate System

```
X → InternalWidth  (left → right)
Y → InternalLength (front → back)
Z → Height         (up)

Origin (0, 0, 0):
  = bottom-left-front corner of the INTERNAL CAVITY
  = top face of deck planks at that corner
```

- All geometry below Z = 0 is the pallet base (runners + deck planks).
- All geometry at Z ≥ 0 is the side/end walls (if enabled).
- "Internal dimensions" are the usable cargo space above the deck.
- Runners extend in Y across the full pallet length (including end-wall footprint if walls enabled).

---

## Dimension Flow

```
InternalWidth  ─┬─ RunnerCount, RunnerWidth  → runner X positions
                └─ DeckPlankWidth, Gap       → plank X positions + count
                └─ FrameMemberWidth + SidePanelThickness → overall width

InternalLength ─┬─ runner dy (length)
                └─ deck plank dy (length)
                └─ wall rail dy (length)
                └─ reinforcement post Y positions

InternalHeight  → wall rail Z, post Z, panel dz

RunnerHeight + DeckPlankThickness → Z origin of the internal cavity floor
```

---

## Object Model

```
Document
└── Pallet  (Part::FeaturePython)
      Proxy: PalletObject
        .execute()
          → PalletParams (plain Python dataclass)
          → compute_layout(params) → PalletLayout (list of box dicts)
          → _layout_to_shapes()    → [Part.Solid, ...]
          → Part.makeCompound()
          → obj.Shape = compound
```

**No child objects** are created in the document tree. All geometry lives inside a single compound `Shape`. This avoids accumulation on recompute and keeps the tree clean.

---

## Recompute Behaviour

1. User edits a property (via Task Panel or Property Editor).
2. FreeCAD marks the object as "touched".
3. `doc.recompute()` calls `PalletObject.execute(obj)`.
4. `execute()` rebuilds the compound from scratch. No state is preserved between recomputes.
5. FreeCAD updates the 3D view.

No "Regenerate" button is needed because `execute()` is idempotent.

---

## Geometry Computation Layer

`PalletGeometry.py` is **import-free from FreeCAD**. It contains only:
- `PalletParams` dataclass (plain Python)
- Layout functions returning `list[dict]` of bounding boxes
- `compute_layout()` master function

This separation makes the geometry logic 100% unit-testable without FreeCAD installed.

---

## Logging Architecture

```
PalletLogging.get_logger(name)
  └── logging.Logger  (child of "PalletTool")
        ├── RotatingFileHandler  → ~/.freecad/Logs/PalletTool/pallet_tool.log
        └── _FreeCADConsoleHandler → FreeCAD Report View
```

Log levels:
- `DEBUG`: per-box creation, property changes
- `INFO`: recompute start/end, file events
- `WARNING`: clamped values, fallback behaviour
- `ERROR`: exceptions (always include `exc_info=True`)
