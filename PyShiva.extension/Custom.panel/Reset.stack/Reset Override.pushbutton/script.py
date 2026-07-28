# -*- coding: utf-8 -*-
__title__   = "Reset\nOverrides"
__doc__     = """Version = 1.3
Date    = 22.07.2026
________________________________________________________________
Description:

Finds elements with a manual graphic override (color, transparency,
halftone, line weight, patterns...) and resets them back to default.
Useful when overrides were applied manually over time and are hard
to track down one by one.

________________________________________________________________
How-To:

1. Open the view you want to clean up
2. Click the button
3. Choose: Entire View, or Elements
4. If Elements: click as many as you want, one at a time - then
   click the Finish button on the ribbon (or press ESC to cancel)
5. Overrides are reset - only truly overridden elements are counted

________________________________________________________________
Last Updates:
- [22/07/2026] v1.3  Removed extra popup and drag-only mode - single
                      Elements option now uses native Finish/Cancel
                      buttons plus ESC, click one or many freely
- [22/07/2026] v1.2  Swapped menu order (Entire View first), added
                      drag-select multi-pick mode, clearer prompts
- [22/07/2026] v1.1  Added pick-one-by-one mode, fixed count to only
                      include elements that actually had an override
- [22/07/2026] v1.0  First release

________________________________________________________________
Author: Shiva"""
__author__  = "Shiva"

from Autodesk.Revit.DB import *
from Autodesk.Revit.UI.Selection import ObjectType
from Autodesk.Revit.Exceptions import OperationCanceledException
from pyrevit import revit, forms, script

doc   = revit.doc
uidoc = revit.uidoc
view  = revit.active_view
out   = script.get_output()


def is_overridden(ogs):
    # type: (OverrideGraphicSettings) -> bool
    """Check a handful of key properties to detect a manual override.
    Not exhaustive but covers the overrides people apply manually."""
    try:
        if ogs.Transparency != 0:
            return True
        if ogs.Halftone:
            return True
        if ogs.ProjectionLineColor.IsValid:
            return True
        if ogs.CutLineColor.IsValid:
            return True
        if ogs.ProjectionLineWeight != -1:
            return True
        if ogs.CutLineWeight != -1:
            return True
        if ogs.SurfaceForegroundPatternColor.IsValid:
            return True
        if ogs.SurfaceBackgroundPatternColor.IsValid:
            return True
        if ogs.CutForegroundPatternColor.IsValid:
            return True
        if ogs.CutBackgroundPatternColor.IsValid:
            return True
        if ogs.SurfaceForegroundPatternId != ElementId.InvalidElementId:
            return True
        if ogs.SurfaceBackgroundPatternId != ElementId.InvalidElementId:
            return True
        if ogs.CutForegroundPatternId != ElementId.InvalidElementId:
            return True
        if ogs.CutBackgroundPatternId != ElementId.InvalidElementId:
            return True
    except:
        # Some properties can raise on certain Revit versions/elements - ignore and move on.
        pass
    return False


def reset_entire_view():
    el_ids = FilteredElementCollector(doc, view.Id) \
        .WhereElementIsNotElementType() \
        .ToElementIds()

    default_ogs = OverrideGraphicSettings()

    overridden_ids = []
    for el_id in el_ids:
        try:
            current_ogs = view.GetElementOverrides(el_id)
        except:
            continue
        if is_overridden(current_ogs):
            overridden_ids.append(el_id)

    if not overridden_ids:
        forms.alert("No manual overrides found in view: {}".format(view.Name))
        script.exit()

    with revit.Transaction("Reset Graphic Overrides"):
        for el_id in overridden_ids:
            view.SetElementOverrides(el_id, default_ogs)

    forms.alert(
        "Done. Reset overrides on {} element(s) in view: {}".format(
            len(overridden_ids), view.Name
        )
    )


def reset_ids(target_ids):
    """Shared reset logic - only counts/resets ids that actually had an override."""
    default_ogs   = OverrideGraphicSettings()
    cleared_count = 0
    skipped_count = 0

    for target_id in target_ids:
        try:
            current_ogs = view.GetElementOverrides(target_id)
        except:
            continue

        if not is_overridden(current_ogs):
            skipped_count += 1
            continue

        with revit.Transaction("Reset Graphic Overrides"):
            view.SetElementOverrides(target_id, default_ogs)
        cleared_count += 1

    return cleared_count, skipped_count


def reset_ids(target_ids):
    """Shared reset logic - only counts/resets ids that actually had an override."""
    default_ogs   = OverrideGraphicSettings()
    cleared_count = 0
    skipped_count = 0

    for target_id in target_ids:
        try:
            current_ogs = view.GetElementOverrides(target_id)
        except:
            continue

        if not is_overridden(current_ogs):
            skipped_count += 1
            continue

        with revit.Transaction("Reset Graphic Overrides"):
            view.SetElementOverrides(target_id, default_ogs)
        cleared_count += 1

    return cleared_count, skipped_count


def reset_pick_elements():
    # PickObjects gives native Finish / Cancel buttons on the ribbon,
    # plus ESC to cancel - no extra popup needed. Click elements one
    # at a time (or as many as you want), then hit Finish.
    try:
        tgt_refs = uidoc.Selection.PickObjects(
            ObjectType.Element,
            "Click elements to reset (one or many). Finish button or ESC when done."
        )
    except OperationCanceledException:
        script.exit()  # cancelled - close quietly, no popup

    target_ids = [ref.ElementId for ref in tgt_refs]
    cleared_count, skipped_count = reset_ids(target_ids)

    forms.alert(
        "Done. Reset {} overridden element(s). Skipped {} that had no override.".format(
            cleared_count, skipped_count
        )
    )


if __name__ == "__main__":

    if view is None:
        forms.alert("No active view found.", exitscript=True)

    mode = forms.CommandSwitchWindow.show(
        ["Entire View", "Elements"],
        message="How do you want to reset overrides?"
    )

    if mode == "Entire View":
        reset_entire_view()
    elif mode == "Elements":
        reset_pick_elements()
    # else: user closed the switch window - do nothing