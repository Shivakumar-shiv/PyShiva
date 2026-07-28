# -*- coding: utf-8 -*-
__title__   = "Match\nOverrides"
__doc__     = """Version = 1.0
Date    = 23.07.2026
________________________________________________________________
Description:

Copies manual graphic overrides (line color/weight/pattern, surface
and cut pattern fill + color, transparency, halftone) from one
element to any number of other elements in the active view.

________________________________________________________________
How-To:

1. Click the button
2. Pick the element that already has manual overrides (the "source").
   No override on that pick? You get a message and get asked to pick
   again - it keeps asking until you give it one, or hit Esc to quit.
3. Keep picking target elements - overrides apply instantly, one by one
4. Press Esc when done - tool closes quietly, no popup

________________________________________________________________
Last Updates:

- [23/07/2026] v1.0  First release

________________________________________________________________
Author: Shiva"""
__author__  = "Shiva"

from Autodesk.Revit.DB import Transaction, ElementId
from Autodesk.Revit.UI.Selection import ObjectType
from Autodesk.Revit.Exceptions import OperationCanceledException
from pyrevit import revit, forms
import sys

doc         = revit.doc
uidoc       = revit.uidoc
active_view = doc.ActiveView


# ╔═╗╦ ╦╔╗╔╔═╗╔╦╗╦╔═╗╔╗╔╔═╗
# ╠╣ ║ ║║║║║   ║ ║║ ║║║║╚═╗
# ╚  ╚═╝╝╚╝╚═╝ ╩ ╩╚═╝╝╚╝╚═╝ FUNCTIONS
#==================================================
# --- default-value checks: "did the source actually set this override?" ---
# OverrideGraphicSettings always returns a value for every getter, even on
# categories that don't logically have cut/surface (2D detail items etc).
# The trick is telling "real override" apart from "Revit's own default".

def _color_default(c):
    try:
        return not c.IsValid
    except Exception:
        return True

def _id_default(i):
    try:
        return i is None or i == ElementId.InvalidElementId
    except Exception:
        return True

def _weight_default(w):
    return w is None or w == -1

def _visible_default(b):
    return b is True          # pattern shown = not overridden

def _halftone_default(b):
    return b is False

def _transparency_default(v):
    return v is None or v == 0


# (READ-ONLY PROPERTY name - no parens, NOT a method - , setter METHOD name, default-check fn)
# NOTE: OverrideGraphicSettings has no Get*() methods. Reading is via plain
# .NET properties (ogs.ProjectionLineColor), writing is via Set*() methods.
PROP_DEFS = [
    ('ProjectionLineColor',            'SetProjectionLineColor',            _color_default),
    ('ProjectionLineWeight',           'SetProjectionLineWeight',           _weight_default),
    ('ProjectionLinePatternId',        'SetProjectionLinePatternId',        _id_default),
    ('CutLineColor',                   'SetCutLineColor',                   _color_default),
    ('CutLineWeight',                  'SetCutLineWeight',                  _weight_default),
    ('CutLinePatternId',               'SetCutLinePatternId',               _id_default),
    ('SurfaceForegroundPatternColor',  'SetSurfaceForegroundPatternColor',  _color_default),
    ('SurfaceForegroundPatternId',     'SetSurfaceForegroundPatternId',     _id_default),
    ('IsSurfaceForegroundPatternVisible', 'SetSurfaceForegroundPatternVisible', _visible_default),
    ('SurfaceBackgroundPatternColor',  'SetSurfaceBackgroundPatternColor',  _color_default),
    ('SurfaceBackgroundPatternId',     'SetSurfaceBackgroundPatternId',     _id_default),
    ('IsSurfaceBackgroundPatternVisible', 'SetSurfaceBackgroundPatternVisible', _visible_default),
    ('CutForegroundPatternColor',      'SetCutForegroundPatternColor',      _color_default),
    ('CutForegroundPatternId',         'SetCutForegroundPatternId',         _id_default),
    ('IsCutForegroundPatternVisible',  'SetCutForegroundPatternVisible',    _visible_default),
    ('CutBackgroundPatternColor',      'SetCutBackgroundPatternColor',      _color_default),
    ('CutBackgroundPatternId',         'SetCutBackgroundPatternId',         _id_default),
    ('IsCutBackgroundPatternVisible',  'SetCutBackgroundPatternVisible',    _visible_default),
    ('Transparency',                   'SetSurfaceTransparency',            _transparency_default),
    ('Halftone',                       'SetHalftone',                       _halftone_default),
]


def has_any_override(ogs):
    """True if at least one prop differs from Revit's default (=was manually set)."""
    for prop_name, _set_name, is_default in PROP_DEFS:
        try:
            val = getattr(ogs, prop_name)          # property - NO parens
        except Exception:
            continue
        if not is_default(val):
            return True
    return False


def apply_matched_overrides(source_ogs, target_ogs):
    """Copy only the props source_ogs actually set, onto target_ogs.
    Everything else on target_ogs is left untouched - this is the
    'only transfer what they have' rule. It's also what keeps this safe
    on categories without cut/surface (2D detail items etc): those props
    stay at default on the source and get skipped here instead of throwing
    when an invalid Color gets handed to a Set*Color method."""
    for prop_name, set_name, is_default in PROP_DEFS:
        try:
            val = getattr(source_ogs, prop_name)   # property - NO parens
        except Exception:
            continue
        if is_default(val):
            continue
        try:
            getattr(target_ogs, set_name)(val)     # method - WITH parens
        except Exception:
            continue  # category / Revit-version doesn't support this prop - skip, don't crash
    return target_ogs


# ╔╦╗╔═╗╦╔╗╔
# ║║║╠═╣║║║║
# ╩ ╩╩ ╩╩╝╚╝ MAIN
#==================================================
if __name__ == '__main__':

    # --- PICK SOURCE (keeps asking until it gets an overridden element, Esc quits any time) ---
    source_id  = None
    source_ogs = None
    while source_id is None:
        try:
            src_ref = uidoc.Selection.PickObject(ObjectType.Element, "Pick element WITH the override")
        except OperationCanceledException:
            sys.exit()  # Esc pressed - close quietly

        candidate_id  = src_ref.ElementId
        candidate_ogs = active_view.GetElementOverrides(candidate_id)

        if has_any_override(candidate_ogs):
            source_id  = candidate_id
            source_ogs = candidate_ogs
        else:
            forms.alert("Nope, that one's plain as toast - no override on it.\n"
                        "Pick the element you actually painted (color / pattern / line / transparency).")

    # --- LOOP TARGETS UNTIL ESC ---
    while True:
        try:
            tgt_ref = uidoc.Selection.PickObject(ObjectType.Element, "Pick element to receive override (Esc = done)")
        except OperationCanceledException:
            break  # Esc pressed - close quietly, no popup

        target_id = tgt_ref.ElementId
        if target_id == source_id:
            continue  # ignore re-picking the source itself

        target_ogs  = active_view.GetElementOverrides(target_id)
        matched_ogs = apply_matched_overrides(source_ogs, target_ogs)

        t = Transaction(doc, "Match Overrides")
        t.Start()
        try:
            active_view.SetElementOverrides(target_id, matched_ogs)
            t.Commit()
        except Exception:
            t.RollBack()