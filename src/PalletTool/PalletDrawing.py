"""
PalletDrawing.py
----------------
Creates a TechDraw page with four orthographic/isometric views of the pallet:
  - Front view  (elevation, looking along -Y)
  - Side view   (end elevation, looking along +X)
  - Top view    (plan, looking down -Z)
  - Isometric   (top-right-front corner, direction (1,-1,1))

The dimension annotation fills the right portion of the page with
large text (≥12 mm on paper) readable at 100 % zoom in the TechDraw viewer.

IMPORTANT — how to see the drawing
-----------------------------------
The TechDraw page lives inside the FCStd document.
Open it by double-clicking the "<Name>_Drawing" entry in the Model tree.
It opens in its own full-page viewer.  Do NOT try to judge text size from
the 3D viewport — the A4 page (297×210 mm) appears tiny next to a crate
that is thousands of mm tall.

Crash-avoidance strategy
------------------------
TechDraw's hidden-line removal can crash on complex compounds.
A bounding-box proxy solid is used as the view source.
"""

from __future__ import annotations

import datetime
import os

import FreeCAD as App  # type: ignore
import Part            # type: ignore

from .PalletLogging import get_logger

log = get_logger(__name__)

# A3 landscape page size (mm)
_PAGE_W = 420.0
_PAGE_H = 297.0
_MARGIN = 12.0
# TechDraw DrawViewAnnotation has a dead-space label handle below the text.
# Every annotation Y must be shifted up by this amount so text aligns visually.
_ANN_Y_OFFSET = 5.0
# Fraction of page width used for the 2×2 view grid
_VIEW_SPLIT = 0.64


def _page_size(tmpl_path: str) -> tuple[float, float]:
    """Return (width, height) in mm for a TechDraw template.

    Strategy:
    1. Parse the SVG file for width/height attributes.
    2. Fall back to guessing from the filename (A3/A4/A2…).
    3. Final default: A3 landscape (420 × 297 mm).
    """
    if tmpl_path and os.path.isfile(tmpl_path):
        try:
            import xml.etree.ElementTree as ET  # noqa: PLC0415
            tree = ET.parse(tmpl_path)
            root = tree.getroot()
            # SVG attributes may be "297mm", "297.0", "297" — strip unit suffix
            def _mm(val: str) -> float:
                val = val.strip().rstrip("m").rstrip("c").rstrip("p")  # mm/cm/pt/px
                return float(val)
            raw_w = root.get("width",  "")
            raw_h = root.get("height", "")
            if raw_w and raw_h:
                w, h = _mm(raw_w), _mm(raw_h)
                # SVG may be in px (90 dpi) — convert if values look like pixels
                if w > 1000 or h > 1000:
                    w, h = w / 3.7795275591, h / 3.7795275591  # px → mm
                log.debug("Template SVG size: %.1f × %.1f mm", w, h)
                if w > 50 and h > 50:
                    # Return landscape orientation (wider dimension first)
                    return (max(w, h), min(w, h))
        except Exception as exc:
            log.debug("SVG size parse failed (%s); using filename heuristic", exc)

    # Filename heuristic
    name = os.path.basename(tmpl_path or "").upper()
    for code, dims in (("A0", (1189, 841)), ("A1", (841, 594)),
                       ("A2", (594, 420)), ("A3", (420, 297)), ("A4", (297, 210))):
        if code in name:
            log.debug("Page size from filename '%s': %s → %d×%d mm",
                      name, code, dims[0], dims[1])
            return float(dims[0]), float(dims[1])

    log.debug("Could not determine page size; defaulting to A3 %.0f×%.0f mm",
              _PAGE_W, _PAGE_H)
    return _PAGE_W, _PAGE_H


def add_techdraw_page(obj: App.DocumentObject) -> None:
    """
    Add a TechDraw Page (Front / Side / Top / Isometric + annotation)
    to the active document.  Open it by double-clicking the drawing
    entry in the Model tree.
    """
    try:
        import TechDraw  # noqa: F401
    except ImportError:
        App.Console.PrintError(
            "PalletTool: TechDraw workbench not available.\n"
        )
        return

    doc = obj.Document

    page_name     = f"{obj.Name}_Drawing"
    template_name = f"{obj.Name}_Template"
    page     = doc.addObject("TechDraw::DrawPage",        page_name)
    template = doc.addObject("TechDraw::DrawSVGTemplate", template_name)

    tmpl_path = _find_template()
    if tmpl_path:
        template.Template = tmpl_path
    page.Template = template

    # Read actual page dimensions from the template so layout is always correct.
    pg_w, pg_h = _page_size(tmpl_path)
    log.info("Drawing page size: %.0f × %.0f mm  (template: %s)",
             pg_w, pg_h, os.path.basename(tmpl_path) if tmpl_path else "none")

    # Use the actual pallet shape so all planks and members are visible.
    # A bounding-box proxy is kept as fallback only if the shape is unavailable.
    view_src = obj
    if not getattr(obj, "Shape", None) or not obj.Shape.isValid():
        proxy_obj = _make_bbox_proxy(doc, obj)
        view_src  = proxy_obj if proxy_obj is not None else obj

    # Auto-scale and 2×2 grid positions
    bb = None
    try:
        bb     = obj.Shape.BoundBox
        scale, pos = _compute_layout(bb, pg_w, pg_h)
    except Exception as exc:
        log.warning("Layout calculation failed, using defaults: %s", exc)
        scale = 0.04
        half_w = pg_w * _VIEW_SPLIT / 2
        half_h = pg_h / 2
        pos   = {
            "front": (_MARGIN + half_w / 2,        _MARGIN + half_h / 2),
            "side":  (_MARGIN + half_w * 1.5 + 5,  _MARGIN + half_h / 2),
            "top":   (_MARGIN + half_w / 2,        _MARGIN + half_h * 1.5 + 5),
            "iso":   (_MARGIN + half_w * 1.5 + 5,  _MARGIN + half_h * 1.5 + 5),
        }

    # --- Four views ---
    front_view = _add_view(doc, page, view_src, name="FrontView",
                           direction=App.Vector(0, -1, 0),
                           x=pos["front"][0], y=pos["front"][1], scale=scale)

    side_view = _add_view(doc, page, view_src, name="SideView",
                          direction=App.Vector(1, 0, 0),
                          x=pos["side"][0], y=pos["side"][1], scale=scale)

    top_view = _add_view(doc, page, view_src, name="TopView",
                         direction=App.Vector(0, 0, -1),
                         x=pos["top"][0], y=pos["top"][1], scale=scale)

    # Isometric: looking from top-right-front corner toward origin
    # Direction (1, -1, 1) normalised ≈ standard ISO view
    iso_dir = App.Vector(1, -1, 1)
    iso_dir.normalize()
    iso_view = _add_view(doc, page, view_src, name="IsoView",
                         direction=iso_dir,
                         x=pos["iso"][0], y=pos["iso"][1], scale=scale)

    # --- Dimension labels on the views ---
    try:
        _add_view_dimension_labels(
            doc, page, obj,
            {"front": front_view, "side": side_view,
             "top": top_view, "iso": iso_view},
            bb, scale, pg_w, pg_h,
        )
    except Exception as exc:
        log.warning("Could not add view dimension labels: %s", exc)

    # --- Large annotation on the right ---
    _add_dimension_annotation(doc, page, obj, scale, pg_w, pg_h)

    # --- Title block ---
    _populate_title_block(page, obj, scale)

    # --- Project name label — bottom-left corner ---
    _add_project_label(doc, page, obj, pg_w, pg_h)

    doc.recompute()

    log.info("TechDraw page '%s' created, scale=1:%.0f", page_name, 1 / scale)
    App.Console.PrintMessage(
        f"PalletTool: Drawing '{page_name}' added "
        f"(scale 1:{1/scale:.0f}). "
        f"Double-click it in the Model tree to view.\n"
    )


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

def _compute_layout(bb, pg_w: float = _PAGE_W, pg_h: float = _PAGE_H) -> tuple[float, dict]:
    """
    Compute scale and 2×2 view centres for the full page.

    Layout rule (user-specified):
    • The page is divided into 4 equal quadrants — views use the FULL page.
    • View centres are at the quadrant centres:
        top-left    (1/4 · pg_w,  3/4 · pg_h)   TechDraw Y is from the bottom
        top-right   (3/4 · pg_w,  3/4 · pg_h)
        bottom-left (1/4 · pg_w,  1/4 · pg_h)
        bottom-right(3/4 · pg_w,  1/4 · pg_h)
    • Scale = (shorter_page_dim / 4) / max(W, L, H)
      → the largest object dimension maps to exactly ¼ of the shorter page edge,
        which is half the quadrant size, keeping views well within their cell.

    pg_w / pg_h are the ACTUAL page dimensions read from the loaded template.
    """
    # Explicit float() — bb.XLength etc. can be FreeCAD Quantity objects;
    # arithmetic on bare Quantity values is unpredictable.
    raw_x = float(bb.XLength)
    raw_y = float(bb.YLength)
    raw_z = float(bb.ZLength)
    obj_w = max(raw_x, 1.0)
    obj_l = max(raw_y, 1.0)
    obj_h = max(raw_z, 1.0)
    max_dim = max(obj_w, obj_l, obj_h)

    log.debug("BoundBox raw:  X=%.3f  Y=%.3f  Z=%.3f mm  (type=%s)",
              raw_x, raw_y, raw_z, type(bb.XLength).__name__)
    log.debug("Object dims:   W=%.1f  L=%.1f  H=%.1f mm  max=%.1f mm",
              obj_w, obj_l, obj_h, max_dim)
    log.debug("Page:          %.0f × %.0f mm  (shorter=%.0f mm)",
              pg_w, pg_h, min(pg_w, pg_h))

    # Scale: max obj dim → shorter_page_dim / 4  (fits neatly inside quadrant)
    pg_shorter = min(pg_w, pg_h)
    raw_scale  = (pg_shorter / 4.0) / max_dim
    scale      = max(0.001, min(raw_scale, 0.50))

    log.debug("Scale: pg_shorter/4 = %.2f mm  / max_dim %.1f mm"
              " = raw %.6f  clamped %.6f  (1:%.1f)",
              pg_shorter / 4.0, max_dim, raw_scale, scale, 1.0 / scale)
    log.info("Drawing scale: 1:%.1f  (W=%.0f L=%.0f H=%.0f mm  page %.0f×%.0f mm)",
             1.0 / scale, obj_w, obj_l, obj_h, pg_w, pg_h)

    # Quadrant centres — TechDraw Y measured from page bottom
    cx1 = pg_w / 4.0          # left column centre
    cx2 = pg_w * 3.0 / 4.0   # right column centre
    cy_top = pg_h * 3.0 / 4.0  # top row centre    (large Y = near top)
    cy_bot = pg_h / 4.0         # bottom row centre (small Y = near bottom)

    log.debug("Quadrant centres:  col1=%.1f  col2=%.1f  row_top=%.1f  row_bot=%.1f mm",
              cx1, cx2, cy_top, cy_bot)

    return scale, {
        "front": (cx1, cy_top),   # top-left:     front elevation
        "side":  (cx2, cy_top),   # top-right:    side elevation
        "top":   (cx1, cy_bot),   # bottom-left:  plan view
        "iso":   (cx2, cy_bot),   # bottom-right: isometric
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bbox_proxy(doc, obj) -> App.DocumentObject | None:
    try:
        bb = obj.Shape.BoundBox
        if not bb.isValid() or bb.XLength < 1 or bb.YLength < 1 or bb.ZLength < 1:
            return None
        box = Part.makeBox(bb.XLength, bb.YLength, bb.ZLength,
                           App.Vector(bb.XMin, bb.YMin, bb.ZMin))
        prx = doc.addObject("Part::Feature", "_PalletBBoxProxy")
        prx.Shape = box
        prx.Visibility = False
        return prx
    except Exception as exc:
        log.warning("Bounding-box proxy failed: %s", exc)
        return None


def _add_view(doc, page, source_obj, *, name, direction, x, y, scale):
    try:
        v = doc.addObject("TechDraw::DrawViewPart", name)
        v.Source    = [source_obj]
        v.Direction = direction

        # IMPORTANT: call addView() BEFORE setting X, Y, Scale, ScaleType.
        # addView() places the view at the page centre (pg_w/2, pg_h/2) and
        # resets ScaleType to "Page" (0).  Any values set before addView() are
        # silently overwritten — that is the root cause of all views ending up
        # at (210, 148.5) and scale staying at 1.
        page.addView(v)

        # Position — set AFTER addView so the page doesn't overwrite them.
        v.X = float(x)
        v.Y = float(y)

        # Scale must be a plain Python float (decimal).
        v.Scale = float(scale)

        # ScaleType = 2 ("Custom") tells TechDraw to use our Scale value.
        # Default ScaleType = 0 ("Page") ignores Scale entirely.
        scale_type_set = False
        try:
            v.ScaleType = 2  # integer enum: 0=Page  1=Automatic  2=Custom
            scale_type_set = True
        except Exception as exc1:
            log.debug("ScaleType=2 failed (%s), trying 'Custom' string", exc1)
            try:
                v.ScaleType = "Custom"
                scale_type_set = True
            except Exception as exc2:
                log.warning("Could not set ScaleType on '%s': %s | %s",
                            name, exc1, exc2)

        log.debug(
            "View '%s': pos=(%.1f, %.1f)  Scale=%.6f (1:%.1f)  "
            "ScaleType=%r (set_ok=%s)",
            name, float(v.X), float(v.Y),
            float(v.Scale), 1.0 / float(v.Scale),
            getattr(v, "ScaleType", "N/A"), scale_type_set,
        )
        return v
    except Exception as exc:
        log.warning("Could not add view '%s': %s", name, exc)
        return None


def _add_dimension_annotation(doc, page, obj, scale: float,
                              pg_w: float = _PAGE_W, pg_h: float = _PAGE_H) -> None:
    """
    Large annotation block placed in the right 36 % of the page.
    Minimum text size = 12 mm so it is always readable without zooming.
    """
    try:
        iw = float(obj.InternalWidth)
        il = float(obj.InternalLength)
        ih = float(obj.InternalHeight)
        rh = float(obj.RunnerHeight)
        dt = float(obj.DeckPlankThickness)
        total_h = ih + rh + dt

        # The views now use the full page (no separate right-side panel).
        # The annotation is placed just outside the bottom-right quadrant —
        # near the right edge, vertically centred — at a small text size
        # so it doesn't visually compete with the four views.
        # Exact size/position: text_size keeps it readable but compact.
        ann_area_h = pg_h - 2 * _MARGIN
        lines_n    = 11
        text_size  = max(5.0, min(ann_area_h * 0.15 / lines_n, 9.0))

        ann = doc.addObject("TechDraw::DrawViewAnnotation", "DimAnnotation")
        ann.Text = [
            "INTERNAL DIMENSIONS",
            "",
            f"W : {iw:.0f} mm",
            f"L : {il:.0f} mm",
            f"H : {ih:.0f} mm",
            "",
            f"Runner  : {rh:.0f} mm",
            f"Deck    : {dt:.0f} mm",
            "",
            f"Total H : {total_h:.0f} mm",
            f"Scale 1:{1/scale:.0f}",
        ]
        ann.TextSize = text_size

        # IMPORTANT: addView() may reset X/Y — set position AFTER addView().
        page.addView(ann)

        # Centred on the page; +_ANN_Y_OFFSET compensates for annotation dead-space
        ann.X = pg_w / 2.0
        ann.Y = pg_h / 2.0 + _ANN_Y_OFFSET

        log.debug("DimAnnotation TextSize=%.1f at (%.1f, %.1f)",
                  text_size, ann.X, ann.Y)
    except Exception as exc:
        log.warning("Could not add annotation: %s", exc)


def _add_view_dimension_labels(doc, page, obj, views: dict, bb, scale: float,
                               pg_w: float = _PAGE_W, pg_h: float = _PAGE_H) -> None:
    """
    Add small dimension text labels above each projected view.

    Each view gets one annotation placed above its upper edge, showing
    the two dimensions that are visible in that projection:
      FrontView (–Y)  → Width × Height
      SideView  (+X)  → Length × Height
      TopView   (–Z)  → Width × Length
      IsoView   (ISO) → all three on one horizontal line

    Label Y  =  view_centre_Y  +  projected_half_height
                +  5 mm (spacing)  +  5 mm (empty row)  +  5 mm (label)
    All offset values are scaled relative to A3 (shorter dim = 297 mm) so
    labels stay proportionate on A4 or other paper sizes.
    """
    iw = float(obj.InternalWidth)
    il = float(obj.InternalLength)
    ih = float(obj.InternalHeight)

    if bb is not None:
        ow = float(bb.XLength)
        ol = float(bb.YLength)
        oh = float(bb.ZLength)
    else:
        ow, ol, oh = iw, il, ih  # fallback: treat internal = overall

    # Scale text size and offsets relative to A3 (shorter dimension = 297 mm)
    page_scale = min(pg_w, pg_h) / 297.0          # 1.0 for A3, ~0.707 for A4
    lbl_size   = max(3.0, round(5.0 * page_scale, 1))  # 5 mm on A3
    gap_above  = 15.0 * page_scale                 # 5 spacing + 5 empty + 5 label

    log.debug("Label size: %.1f mm  gap_above: %.1f mm  (page_scale=%.3f)",
              lbl_size, gap_above, page_scale)

    def _lbl(name: str, cx: float, cy: float, ph: float,
             lines: list[str], extra: float = 0.0) -> None:
        """Place dimension label above the view.

        Y = cy + ph/2 + gap_above + extra
        Clamped to stay inside the page top margin.
        """
        v = views.get(name)
        if v is None:
            return
        ann = doc.addObject("TechDraw::DrawViewAnnotation", f"Dim_{name}")
        ann.Text     = lines
        ann.TextSize = lbl_size
        # IMPORTANT: addView() may reset X/Y — set position AFTER addView().
        page.addView(ann)
        ann.X = cx
        label_y = cy + ph / 2.0 + gap_above + extra + _ANN_Y_OFFSET
        ann.Y   = min(pg_h - _MARGIN, label_y)
        log.debug("Label 'Dim_%s' at (%.1f, %.1f)  view_centre=(%.1f, %.1f)  ph=%.1f  extra=%.1f",
                  name, ann.X, ann.Y, cx, cy, ph, extra)

    # FrontView: looks along –Y → projects X (width) × Z (height)
    if views.get("front"):
        cx, cy = float(views["front"].X), float(views["front"].Y)
        _lbl("front", cx, cy, oh * scale,
             [f"W = {iw:.0f}  H = {ih:.0f} mm"], extra=5.0)

    # SideView: looks along +X → projects Y (length) × Z (height)
    if views.get("side"):
        cx, cy = float(views["side"].X), float(views["side"].Y)
        _lbl("side", cx, cy, oh * scale,
             [f"L = {il:.0f}  H = {ih:.0f} mm"], extra=5.0)

    # TopView: looks along –Z → projects X (width) × Y (length)
    if views.get("top"):
        cx, cy = float(views["top"].X), float(views["top"].Y)
        _lbl("top", cx, cy, ol * scale,
             [f"W = {iw:.0f}  L = {il:.0f} mm"], extra=5.0)

    # IsoView: projected height ≈ 135 % of object height (measured empirically)
    if views.get("iso"):
        cx, cy = float(views["iso"].X), float(views["iso"].Y)
        iso_ph = oh * scale * 1.35
        _lbl("iso", cx, cy, iso_ph,
             [f"W = {iw:.0f}  L = {il:.0f}  H = {ih:.0f} mm"], extra=15.0)


def export_pallet_pdf_views(
    obj: App.DocumentObject,
    output_path: str,
    view_key: str,  # kept for API compat; ignored — the full drawing page is exported
) -> None:
    """
    Export the existing TechDraw drawing page for *obj* to a PDF file.

    The page must already exist in the document (created via
    add_techdraw_page / "Create 2D Drawing from Part").  The PDF is an
    exact copy of what is visible when you double-click the drawing entry
    in the Model tree — no re-rendering, no HLR race conditions.

    Raises RuntimeError if no drawing page is found for this pallet.
    """
    try:
        import TechDrawGui  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError("TechDrawGui not available — cannot export PDF") from exc

    page_name = f"{obj.Name}_Drawing"
    page = obj.Document.getObject(page_name)
    if page is None:
        raise RuntimeError(
            f"No drawing found for '{obj.Name}'.\n"
            f"Use 'Create 2D Drawing from Part' first, then export."
        )

    TechDrawGui.exportPageAsPdf(page, output_path)
    log.info("PDF exported from existing page '%s' → %s", page_name, output_path)


def _find_template() -> str:
    try:
        tmpl_dir = os.path.join(App.getResourceDir(), "Mod", "TechDraw", "Templates")
        # Prefer A3 landscape; fall back to A4 then any SVG
        for name in (
            "A3_Landscape.svg", "A3_LandscapeUS.svg", "A3_Landscape_blank.svg",
            "A4_LandscapeUS.svg", "A4_Landscape_blank.svg", "A4_Landscape.svg",
        ):
            p = os.path.join(tmpl_dir, name)
            if os.path.exists(p):
                return p
        if os.path.isdir(tmpl_dir):
            svgs = [f for f in os.listdir(tmpl_dir) if f.endswith(".svg")]
            if svgs:
                return os.path.join(tmpl_dir, svgs[0])
    except Exception as exc:
        log.warning("Template search failed: %s", exc)
    return ""


def _add_project_label(doc, page, obj, pg_w: float, pg_h: float) -> None:
    """Add a small project-name label in the bottom-left corner of the page.

    Position: (_MARGIN, _MARGIN) — TechDraw Y=0 is at the bottom, so small Y
    values are near the bottom edge.
    """
    try:
        project_name = obj.Document.Name
        ann = doc.addObject("TechDraw::DrawViewAnnotation", "ProjectLabel")
        ann.Text     = [project_name]
        ann.TextSize = 6.0   # 1 mm larger than the 5 mm view labels
        page.addView(ann)
        ann.X = pg_w / 2.0                        # horizontally centred
        ann.Y = pg_h - _MARGIN + _ANN_Y_OFFSET    # top of page
        log.debug("ProjectLabel '%s' at (%.1f, %.1f)", project_name, ann.X, ann.Y)
    except Exception as exc:
        log.warning("Could not add project label: %s", exc)


def _populate_title_block(page, obj, scale: float) -> None:
    try:
        tmpl     = page.Template
        editable = dict(tmpl.EditableTexts)
        today    = datetime.date.today().isoformat()
        iw = float(obj.InternalWidth)
        il = float(obj.InternalLength)
        ih = float(obj.InternalHeight)

        field_map = {
            "Title":       f"Pallet: {obj.Name}",
            "TITLE":       f"Pallet: {obj.Name}",
            "title":       f"Pallet: {obj.Name}",
            "Description": f"{iw:.0f}×{il:.0f}×{ih:.0f} mm (W×L×H)",
            "Date":  today, "DATE": today, "date": today,
            "Author": "PalletTool", "AUTHOR": "PalletTool",
            "Scale":  f"1:{1/scale:.0f}", "SCALE": f"1:{1/scale:.0f}",
            "Sheet":  "1/1",
        }

        changed = any(k in editable for k in field_map)
        for k, v in field_map.items():
            if k in editable:
                editable[k] = v
        if changed:
            tmpl.EditableTexts = editable
    except Exception as exc:
        log.warning("Title block failed: %s", exc)
