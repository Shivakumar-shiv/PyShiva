# -*- coding: utf-8 -*-
__title__ = "Export Set Creator"
__author__ = "SHIVA"
__doc__ = """Version: 2.4
Date: 19.01.2026
______________________________________________________________
Description:
Create or update Revit Print / Export Sets.
Features:
- Create new export sets
- Add views to existing export sets
- Side-by-side diff preview
- Duplicate-safe updates
- Clean UX (minimal clicks)
______________________________________________________________
Author: SHIVA
"""

from pyrevit import revit, DB, forms, script

doc = revit.doc
uidoc = revit.uidoc
output = script.get_output()

# -------------------------------------------------------------
# HELPERS
# -------------------------------------------------------------

def is_printable(v):
    return isinstance(v, DB.View) and not v.IsTemplate and v.CanBePrinted


def display_name(v):
    if isinstance(v, DB.ViewSheet):
        return "{} - {}".format(v.SheetNumber, v.Name)
    return "{} [{}]".format(v.Name, v.ViewType)


def get_current_selection():
    return [
        doc.GetElement(eid)
        for eid in uidoc.Selection.GetElementIds()
        if is_printable(doc.GetElement(eid))
    ]


def get_all_views_and_sheets():
    views = DB.FilteredElementCollector(doc)\
        .OfClass(DB.View)\
        .WhereElementIsNotElementType()\
        .ToElements()

    sheets = DB.FilteredElementCollector(doc)\
        .OfClass(DB.ViewSheet)\
        .WhereElementIsNotElementType()\
        .ToElements()

    printable_views = [v for v in views if is_printable(v)]
    return printable_views, list(sheets)


def manual_selection():
    choice = forms.CommandSwitchWindow.show(
        ['📄 Views', '📋 Sheets'],
        message='Select items for export set'
    )
    if not choice:
        return None

    views, sheets = get_all_views_and_sheets()
    elements = views if 'Views' in choice else sheets

    mapping = {display_name(v): v for v in elements}

    selected = forms.SelectFromList.show(
        sorted(mapping.keys()),
        multiselect=True,
        title="Select Items",
        button_name="Continue"
    )

    if not selected:
        return None

    return [mapping[n] for n in selected]


def ask_create_or_add():
    return forms.CommandSwitchWindow.show(
        ['🆕 Create New Export Set', '➕ Add to Existing Export Set'],
        message='Choose action'
    )


def get_existing_export_sets():
    return {
        vss.Name: vss
        for vss in DB.FilteredElementCollector(doc).OfClass(DB.ViewSheetSet)
    }


def ask_existing_set(sets_dict):
    return forms.SelectFromList.show(
        sorted(sets_dict.keys()),
        title="Select Existing Export Set",
        multiselect=False
    )


# -------------------------------------------------------------
# NAME HANDLING (FRIENDLY)
# -------------------------------------------------------------

def ask_unique_set_name():
    """
    Keep asking until user provides a unique name or cancels.
    """
    existing_names = set(get_existing_export_sets().keys())

    while True:
        name = forms.ask_for_string(
            default="My Export Set",
            prompt="Enter export set name:",
            title="New Export Set"
        )

        if not name:
            return None

        if name in existing_names:
            forms.alert(
                "An export set with this name already exists.\n\nPlease choose another name.",
                title="Name Already Exists",
                warn_icon=True
            )
            continue

        return name


# -------------------------------------------------------------
# SIDE-BY-SIDE DIFF
# -------------------------------------------------------------

def show_side_by_side_diff(set_name, existing_views, selected_views):
    existing_set = set(existing_views)
    final_set = existing_set.union(set(selected_views))

    def make_list(views, highlight_new=False):
        html = "<ul>"
        for v in sorted(views, key=display_name):
            if highlight_new and v not in existing_set:
                html += "<li style='color:#28a745;'><b>+ {}</b></li>".format(display_name(v))
            else:
                html += "<li>{}</li>".format(display_name(v))
        html += "</ul>"
        return html

    html = """
    <h2>📋 Export Set Preview: {}</h2>
    <table style="width:100%; border-collapse:collapse;">
      <tr>
        <th style="border:1px solid #ccc; padding:8px;">Existing Set</th>
        <th style="border:1px solid #ccc; padding:8px;">Final Set</th>
      </tr>
      <tr>
        <td style="border:1px solid #ccc; vertical-align:top; padding:8px;">
          {}
        </td>
        <td style="border:1px solid #ccc; vertical-align:top; padding:8px;">
          {}
        </td>
      </tr>
    </table>
    <p style="color:#28a745;"><b>Green items will be added</b></p>
    """.format(
        set_name,
        make_list(existing_set),
        make_list(final_set, highlight_new=True)
    )

    output.print_html(html)

    return forms.alert(
        "Review the preview in the output window.\n\nProceed?",
        yes=True,
        no=True,
        title="Confirm Update"
    )


# -------------------------------------------------------------
# CREATE / UPDATE (SAFE)
# -------------------------------------------------------------

def create_new_set(name, views):
    t = DB.Transaction(doc, "Create Export Set")
    t.Start()
    try:
        pm = doc.PrintManager
        pm.PrintRange = DB.PrintRange.Select
        pm.Apply()

        vss = pm.ViewSheetSetting
        vs = DB.ViewSet()
        for v in views:
            vs.Insert(v)

        vss.CurrentViewSheetSet.Views = vs
        vss.SaveAs(name)

        t.Commit()
        return True
    except Exception as e:
        t.RollBack()
        forms.alert(str(e), title="Error")
        return False


def update_existing_set(name, new_views):
    # Transaction 1: delete old set safely
    t1 = DB.Transaction(doc, "Remove Export Set")
    t1.Start()
    try:
        existing = get_existing_export_sets()[name]
        merged = set(existing.Views)
        for v in new_views:
            merged.add(v)

        doc.Delete(existing.Id)
        t1.Commit()
    except Exception as e:
        t1.RollBack()
        forms.alert(str(e), title="Error")
        return False

    # Transaction 2: recreate
    t2 = DB.Transaction(doc, "Recreate Export Set")
    t2.Start()
    try:
        pm = doc.PrintManager
        pm.PrintRange = DB.PrintRange.Select
        pm.Apply()

        vss = pm.ViewSheetSetting
        vs = DB.ViewSet()
        for v in merged:
            vs.Insert(v)

        vss.CurrentViewSheetSet.Views = vs
        vss.SaveAs(name)

        t2.Commit()
        return True
    except Exception as e:
        t2.RollBack()
        forms.alert(str(e), title="Error")
        return False


# -------------------------------------------------------------
# MAIN
# -------------------------------------------------------------

def main():
    selected = get_current_selection()
    if not selected:
        selected = manual_selection()
        if not selected:
            return

    action = ask_create_or_add()
    if not action:
        return

    # CREATE NEW
    if "Create" in action:
        name = ask_unique_set_name()
        if name and create_new_set(name, selected):
            forms.alert("✅ Export set created successfully.", title="Success")

    # ADD TO EXISTING
    else:
        sets = get_existing_export_sets()
        if not sets:
            forms.alert("No export sets found.", title="Error")
            return

        name = ask_existing_set(sets)
        if not name:
            return

        existing_views = list(sets[name].Views)

        if not show_side_by_side_diff(name, existing_views, selected):
            return

        if update_existing_set(name, selected):
            forms.alert("➕ Export set updated successfully.", title="Success")


if __name__ == "__main__":
    main()
