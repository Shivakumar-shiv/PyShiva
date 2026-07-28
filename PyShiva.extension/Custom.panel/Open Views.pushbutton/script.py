# -*- coding: utf-8 -*-
__title__   = "Open\n Selected Views"
__doc__     = """Version = 1.0
Date    = 13.10.2025
________________________________________________________________
Description:

🧠 This script opens multiple Revit views at once.

HOW IT WORKS:
1. If the user has selected views in the Project Browser, those will be opened.
2. If no views are selected, a popup list will appear to choose views manually.
3. After opening, all views are automatically tiled in the Revit workspace.
________________________________________________________________
🧩 How-To:

- Select one or more views in the Project Browser.
- Click this button.
- If nothing is selected, a list of all views will appear to choose from.

________________________________________________________________
Last Updates:
- [13/10/2025] v1.0 First relese 
________________________________________________________________
Author: Shiva"""


from pyrevit import revit, forms, DB


def get_selected_views():
    """Return selected view elements from Project Browser, if any."""
    uidoc = __revit__.ActiveUIDocument
    doc = uidoc.Document

    selected_ids = uidoc.Selection.GetElementIds()
    if not selected_ids:
        return []

    selected_elements = [doc.GetElement(id) for id in selected_ids]
    # Filter to views only (and skip templates)
    selected_views = [
        v for v in selected_elements
        if isinstance(v, DB.View) and not v.IsTemplate
    ]
    return selected_views


def pick_views_popup():
    """Show popup to manually pick views if none are selected."""
    doc = revit.doc
    collector = DB.FilteredElementCollector(doc).OfClass(DB.View)
    views = [v for v in collector if not v.IsTemplate]
    name_to_view = {v.Name: v for v in views}

    selected_names = forms.SelectFromList.show(
        sorted(name_to_view.keys()),
        title="Select Views to Open",
        multiselect=True
    )

    if not selected_names:
        return []
    return [name_to_view[n] for n in selected_names]


def open_views(views):
    """Open (activate) each selected view."""
    uidoc = __revit__.ActiveUIDocument
    for v in views:
        try:
            uidoc.RequestViewChange(v)
        except Exception as e:
            forms.alert("Failed to open view {0}: {1}".format(v.Name, e))


def main():
    # Try to get views from current selection first
    views = get_selected_views()

    # If none selected, open the popup
    if not views:
        views = pick_views_popup()

    if not views:
        forms.alert("No views selected 🤷‍♂️.")
        return

    open_views(views)


if __name__ == "__main__":
    main()
