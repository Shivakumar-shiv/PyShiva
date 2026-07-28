# -*- coding: utf-8 -*-
__title__   = "Unhide\nElements"
__doc__     = """Version = 1.1
Date    = 22.07.2026
________________________________________________________________
Description:

Unhides all manually hidden elements in the active view (one-way,
does not re-hide on a second click). Elements hidden by category,
filter, or workset are left untouched.

________________________________________________________________
How-To:

1. Open the view where you want to unhide elements
2. Click the button
3. Popup shows how many elements were unhidden

________________________________________________________________
Last Updates:
- [22/07/2026] v1.1  Fixed 0-count bug - collector was view-scoped, skipped hidden elements
- [22/07/2026] v1.0  First release

________________________________________________________________
Author: Shiva"""
__author__  = "Shiva"

from Autodesk.Revit.DB import Transaction

import clr
clr.AddReference('System')
from System.Collections.Generic import List
from Autodesk.Revit.DB import ElementId

from pyrevit import revit, forms

doc  = revit.doc
view = revit.active_view

if __name__ == "__main__":

    # --- COLLECT MANUALLY HIDDEN ELEMENTS ---

    from Autodesk.Revit.DB import FilteredElementCollector

    collector = FilteredElementCollector(doc).WhereElementIsNotElementType()

    hidden_ids = List[ElementId]()
    for el in collector:
        if el.CanBeHidden(view) and el.IsHidden(view):
            hidden_ids.Add(el.Id)

    count = hidden_ids.Count

    if count == 0:
        forms.alert("No manually hidden elements found in this view.")
    else:
        try:
            with Transaction(doc, __title__.replace("\n", " ")) as t:
                t.Start()
                view.UnhideElements(hidden_ids)
                t.Commit()

            forms.alert("Unhidden {} elements in the view.".format(count, view.Name))

        except Exception as e:
            forms.alert("Could not unhide elements:\n\n{}".format(e))