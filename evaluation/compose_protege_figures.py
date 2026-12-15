"""Assemble the Protégé figures of the report from the raw screen captures.

    python evaluation/compose_protege_figures.py

The raw captures (docs/figures/protege/raw_*.jpg) are unedited screenshots of
parts of the Protégé 5.6.9 window, taken on the author's computer.  Most were
taken on 25 November 2026.  After the free-body diagrams and sketches were added
to the ontology, the file was opened and classified again on 29 November 2026,
and the views that the extension changes were captured again: the class tree
(raw_02_tree_*) and the new DL query for FrictionProblem
(raw_05_dlquery_friction).  On 8 December 2026, after a comment had been added
to every property that lacked one and a domain to hasDefinition, the file was
opened a third time: the metrics pane (raw_01) was captured again, and the
object and data property hierarchies were captured for the first time
(raw_12_*, raw_13_*).  The other captures show parts that neither change
affected.  The session logs are evaluation/results/protege_5.6.9_session_*.log.
On 14 December 2026 the file was opened once more to draw the class hierarchy
with the OWLViz view (5.0.3): raw_14_owlviz_export.png is the image OWLViz
exported itself ("Export Image", asserted hierarchy, scaled to 200%), and
raw_14_owlviz_view.png is the OWLViz view as it appeared in the Protégé window.

On 15 December 2026 the submitted file was opened again and four graphs were
drawn in OntoGraf, Protégé's graph view, each captured as it appeared on the
screen: the prerequisite links between the thirteen knowledge components
(raw_15), the object properties of the domain and learner models (raw_16), those
of the assessment items (raw_17) and the diagram model (raw_18).  The nodes were
placed by hand, and the Node Types and Arc Types filters restrict each graph to
the classes or individuals and the relations it is meant to show.  OntoGraf
names a relation only in its Arc Types panel, where each arc type is listed with
its colour and a tick if it is drawn; raw_16_*_arcs_* and raw_17_*_arcs_* are
that panel scrolled from top to bottom, and raw_18_*_key_* the same panel
filtered by name.  The key under each graph is made of the ticked rows of those
captures, cut out whole and in their listed order.  raw_18_desc_* are the
Description views of the two defined classes of the diagram model.

This script only crops, places panels side by side, adds a thin border and
panel letters; it never alters the content of a capture.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC = Path(__file__).resolve().parent.parent / "docs" / "figures" / "protege"
BORDER, GAP, PAD = "#c3c2b7", 28, 16
DP_TREE_BOTTOM_TRIM = 4  # rows below the last entry of raw_13_dp_tree_2.jpg: the pane's edge and a notification
FONT_PATHS = ["/usr/share/fonts/truetype/inter/Inter-SemiBold.ttf", "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    import matplotlib.font_manager as fm
    return ImageFont.truetype(fm.findfont("DejaVu Sans:bold"), size)


def load(name: str) -> Image.Image:
    return Image.open(SRC / name).convert("RGB")


def framed(im: Image.Image) -> Image.Image:
    out = Image.new("RGB", (im.width + 2, im.height + 2), BORDER)
    out.paste(im, (1, 1))
    return out


def crop_right(im: Image.Image, width: int) -> Image.Image:
    return im.crop((0, 0, min(width, im.width), im.height))


def canvas(width: int, height: int) -> Image.Image:
    return Image.new("RGB", (width, height), "white")


def label(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str) -> None:
    draw.text(xy, text, fill="#0b0b0b", font=font(26))


def stitch_tree(pattern: str = "raw_02_tree_[0-9].jpg", head: int = 52) -> Image.Image:
    """A tree that does not fit on one screen: captures of the same view, taken while scrolling
    down (raw_02_tree_1.jpg, raw_02_tree_2.jpg, ...), are joined where their rows coincide (found by
    minimising the pixel difference)."""
    parts = sorted(SRC.glob(pattern))
    out = load(parts[0].name)
    for part in parts[1:]:
        out = join(out, load(part.name), head)
    return out


def tree_and_entity(tree: Image.Image, annotations: str, description: str) -> Image.Image:
    """A property hierarchy (left) beside the annotations and the characteristics and description of
    the selected property (right, one above the other).  The empty right-hand part of each pane and
    the empty lower part of the annotation pane are cropped away."""
    tree = framed(tree)
    notes, desc = load(annotations), load(description)
    notes = framed(notes.crop((0, 0, 712, 176)))
    desc = framed(desc.crop((0, 0, 712, desc.height)))
    out = canvas(tree.width + GAP + notes.width, max(tree.height, notes.height + GAP + desc.height))
    out.paste(tree, (0, 0))
    out.paste(notes, (tree.width + GAP, 0))
    out.paste(desc, (tree.width + GAP, notes.height + GAP))
    return out


def join(top: Image.Image, bottom: Image.Image, head: int = 52) -> Image.Image:
    """Append to ``top`` the part of ``bottom`` that lies below the last rows they share."""
    a = np.asarray(top.convert("L"), dtype=float)
    b = np.asarray(bottom.convert("L"), dtype=float)
    h = b.shape[0]
    tail = a[-(h - head):]  # the last screen of the image built so far
    errors = {s: np.mean(np.abs(tail[s:] - b[head: h - s])) for s in range(10, h - head - 150)}
    shift = min(errors, key=errors.get)  # how far the view scrolled between the two captures
    out = canvas(top.width, top.height + shift)
    out.paste(top, (0, 0))
    out.paste(bottom.crop((0, h - shift - 8, top.width, h)), (0, top.height - 8))
    return out


def trim(im: Image.Image, margin: int = 14, threshold: int = 245) -> Image.Image:
    """Crop away the empty canvas around an OntoGraf export (nothing inside the graph changes)."""
    ink = np.asarray(im.convert("L")) < threshold
    ys, xs = np.nonzero(ink)
    return im.crop((max(int(xs.min()) - margin, 0), max(int(ys.min()) - margin, 0),
                    min(int(xs.max()) + margin + 1, im.width), min(int(ys.max()) + margin + 1, im.height)))


def from_view_header(im: Image.Image) -> Image.Image:
    """Cut a capture at the top of the yellow title bar of the Protégé view it shows."""
    a = np.asarray(im.convert("RGB"), dtype=int)
    yellow = (a[:, :, 0] > 180) & (a[:, :, 1] > 140) & (a[:, :, 2] < 90)
    top = int(np.argmax(yellow.mean(axis=1) > 0.8))
    return im.crop((0, top, im.width, im.height))


def trim_canvas_bottom(im: Image.Image, margin: int = 18, threshold: int = 245, right: int = 30) -> Image.Image:
    """Crop the empty canvas below the lowest node or arc of an OntoGraf view.  The view's edges and
    scroll bar are ignored when looking for the lowest mark: the outer columns at either side, and
    rows marked across nearly the whole width (the bottom edge of the canvas)."""
    dark = np.asarray(im.convert("L"))[:, right: im.width - right] < threshold
    share = dark.mean(axis=1)
    ink = (share > 0) & (share < 0.9)
    bottom = int(np.nonzero(ink)[0].max())
    return im.crop((0, 0, im.width, min(bottom + margin, im.height)))


def arc_type_rows(names: list[str]) -> list[Image.Image]:
    """The ticked rows of OntoGraf's Arc Types panel, in the order the panel lists them.

    Each capture shows the panel's list; a row is a bordered box 27 pixels high whose top and bottom
    edges are found as lines that cross the whole list.  Rows cut by the edge of a capture are skipped
    (they are complete in the next capture), rows seen in two overlapping captures are kept once, and
    a row is kept only if the box at its left holds a tick."""
    rows: list[Image.Image] = []
    for name in names:
        im = load(name)
        a = np.asarray(im.convert("L"), dtype=float)
        edge = (a[:, 10:370] < 215).mean(axis=1) > 0.85
        ys = [y for y in range(30, a.shape[0]) if edge[y] and not edge[y - 1]]
        for top in ys:
            if top + 27 >= a.shape[0] or not edge[top + 27]:
                continue
            box = a[top + 6: top + 22, 10:30]
            if (box < 90).sum() < 10:  # no tick: the arc type is hidden
                continue
            row = im.crop((4, top - 1, 378, top + 29))
            r = np.asarray(row.convert("L"), dtype=float)
            if any((np.abs(r - np.asarray(k.convert("L"), dtype=float)) > 40).sum() < 25 for k in rows):
                continue  # the same row, already taken from the previous capture
            rows.append(row)
    return rows


def key_grid(rows: list[Image.Image], columns: int, gap: int = 18) -> Image.Image:
    """Lay the key rows out in columns, read down each column."""
    per = -(-len(rows) // columns)
    w, h = rows[0].size
    out = canvas(columns * w + (columns - 1) * gap, per * (h + 2))
    for i, row in enumerate(rows):
        out.paste(row, ((i // per) * (w + gap), (i % per) * (h + 2)))
    return out


def view_and_key(view: Image.Image, key: Image.Image, *below: Image.Image) -> Image.Image:
    """An OntoGraf view (framed) above its key and any further panels, each left-aligned."""
    parts = [framed(view), key, *below]
    out = canvas(max(p.width for p in parts), sum(p.height for p in parts) + GAP * (len(parts) - 1))
    y = 0
    for part in parts:
        out.paste(part, (0, y))
        y += part.height + GAP
    return out


def save(im: Image.Image, name: str) -> None:
    im.save(SRC / name, optimize=True)
    print(f"  wrote {name} {im.size}")


def main() -> None:
    # 1 metrics pane: the counts and the class axioms (the object-property block below them runs
    #   past the bottom of the pane, so the capture is cut just above it) -------------------------
    pane = load("raw_01_metrics_pane.jpg")
    save(framed(pane.crop((0, 0, pane.width, 374))), "fig_protege_metrics.png")

    # 2 class hierarchy (stitched) + description of the selected defined class ---------------------
    tree = framed(stitch_tree())
    desc = framed(crop_right(load("raw_02_desc_energy.jpg"), 430))
    out = canvas(tree.width + GAP + desc.width, tree.height)
    out.paste(tree, (0, 0))
    out.paste(desc, (tree.width + GAP, 0))
    save(out, "fig_protege_classes.png")

    # 3 characteristics of the two prerequisite properties -----------------------------------------
    a, b = framed(load("raw_03_has_prereq_panel.jpg")), framed(load("raw_03_direct_prereq_panel.jpg"))
    left = 48
    out = canvas(left + max(a.width, b.width), a.height + GAP + b.height)
    draw = ImageDraw.Draw(out)
    out.paste(a, (left, 0))
    out.paste(b, (left, a.height + GAP))
    label(draw, (4, 4), "(a)")
    label(draw, (4, a.height + GAP + 4), "(b)")
    save(out, "fig_protege_properties.png")

    # 4 inferred members of EnergyQuantity ---------------------------------------------------------
    save(framed(crop_right(load("raw_04_energy_inferred.jpg"), 470)), "fig_protege_inferred.png")

    # 5 DL queries: instances of UnitConversionProblem and of FrictionProblem ------------------------
    save(framed(load("raw_05_dlquery_ucp.jpg")), "fig_protege_dlquery.png")
    if (SRC / "raw_05_dlquery_friction.jpg").exists():
        save(framed(load("raw_05_dlquery_friction.jpg")), "fig_protege_dlquery_friction.png")

    # 6 rule R1: the demonstration learner and two of its mastery states ----------------------------
    learner = framed(load("raw_06_demolearner_props.jpg"))
    rows = [(framed(load("raw_06_state_fc_types.jpg")), framed(load("raw_06_state_fc_props.jpg"))),
            (framed(load("raw_06_state_wbcf_types.jpg")), framed(load("raw_06_state_wbcf_props.jpg")))]
    left = 48
    col1 = max(t.width for t, _ in rows)
    width = left + col1 + GAP + max(max(p.width for _, p in rows), 0)
    height = learner.height + sum(max(t.height, p.height) for t, p in rows) + 2 * GAP
    out = canvas(width, height)
    draw = ImageDraw.Draw(out)
    y = 0
    out.paste(learner, (left, y))
    label(draw, (4, y + 4), "(a)")
    y += learner.height + GAP
    for letter, (types, props) in zip("bc", rows):
        out.paste(types, (left, y))
        out.paste(props, (left + col1 + GAP, y))
        label(draw, (4, y + 4), f"({letter})")
        y += max(types.height, props.height) + GAP
    save(out, "fig_protege_rule_r1.png")

    # 10 the two SWRL rules as the SWRLTab plug-in lists them (name and rule columns only) ------------
    rules = load("raw_09_swrltab_rules.jpg")
    save(framed(rules.crop((0, 0, 790, rules.height))), "fig_protege_swrl_rules.png")

    # 11 the object property hierarchy, fully expanded (View > Expand all), with canDiagnose selected.
    #    The tree fits on one screen; the right-hand part of its pane is empty and cropped away.
    tree = load("raw_12_op_tree.jpg")
    save(tree_and_entity(tree.crop((0, 0, 330, tree.height)), "raw_12_op_annotations.jpg",
                         "raw_12_op_desc.jpg"), "fig_protege_object_properties.png")

    # 12 the data property hierarchy with hasMasteryProbability selected.  The list is taller than the
    #    window, so it was captured in two parts and joined; the joined image ends with the last row,
    #    just above a notification of another application that covered the bottom edge of the pane.
    tree = stitch_tree("raw_13_dp_tree_[0-9].jpg", head=48)
    tree = tree.crop((0, 0, 330, tree.height - DP_TREE_BOTTOM_TRIM))
    save(tree_and_entity(tree, "raw_13_dp_annotations.jpg", "raw_13_dp_desc.jpg"),
         "fig_protege_data_properties.png")

    # 13 OWLViz's own drawing of the top of the asserted class hierarchy (owl:Thing selected, the
    #    selection tracked to a radius of two), as exported by OWLViz; only the empty margin is trimmed
    save(framed(trim(load("raw_14_owlviz_export.png"))), "fig_protege_owlviz.png")

    # 14 OntoGraf: the thirteen knowledge components (class nodes hidden) and their direct
    #    prerequisites; the strip of tab headers above the view is cut off ------------------------------
    view = trim_canvas_bottom(from_view_header(load("raw_15_ontograf_prerequisites_view.jpg")))
    save(framed(view), "fig_protege_ontograf_prerequisites.png")

    # 15 OntoGraf: the object properties of the domain and learner models, with their key -------------
    view = trim_canvas_bottom(load("raw_16_ontograf_domain_view.jpg"))
    rows = arc_type_rows(["raw_16_ontograf_domain_arcs_1.jpg", "raw_16_ontograf_domain_arcs_2.jpg"])
    save(view_and_key(view, key_grid(rows, 3)), "fig_protege_ontograf_domain.png")

    # 16 OntoGraf: the object properties of the assessment items, with their key ----------------------
    view = trim_canvas_bottom(load("raw_17_ontograf_pedagogy_view.jpg"))
    rows = arc_type_rows([f"raw_17_ontograf_pedagogy_arcs_{i}.jpg" for i in (1, 2, 3)])
    save(view_and_key(view, key_grid(rows, 3)), "fig_protege_ontograf_pedagogy.png")

    # 17 OntoGraf: the diagram model, its key, and the definitions of the two defined classes ---------
    view = trim_canvas_bottom(load("raw_18_ontograf_diagrams_view.jpg"))
    rows = arc_type_rows([f"raw_18_ontograf_diagrams_key_{i}.jpg" for i in (4, 1, 2, 3)])
    a = framed(load("raw_18_desc_friction_problem.jpg"))
    b = framed(load("raw_18_desc_inclined_plane_problem.jpg"))
    definitions = canvas(a.width + GAP + b.width, max(a.height, b.height))
    definitions.paste(a, (0, 0))
    definitions.paste(b, (a.width + GAP, 0))
    save(view_and_key(view, key_grid(rows, 3), definitions), "fig_protege_ontograf_diagrams.png")


if __name__ == "__main__":
    main()
