# -*- coding: utf-8 -*-
__title__   = "Hide/Unhide\n Annotations"
__doc__     = """Version = 1.9
Date       = 11/06/2026
________________________________________________________________
Description:
Toggle ON/OFF all annotation categories in the active view,
with an option to EXCLUDE selected annotation categories from hiding.

________________________________________________________________
How-To:
1. Click once        -> Hides all annotations (except saved exclusions)
2. Click again       -> Unhides all
3. SHIFT + Click     -> Open exclusion editor, save and immediately run toggle

**NOTE:** Does not work if the view has an active View Template.
         Remove the View Template and try again.
________________________________________________________________
Author: Made by Shiva
"""

import clr, os, json
clr.AddReference("RevitAPI")
clr.AddReference("RevitAPIUI")
clr.AddReference("System.Windows.Forms")
clr.AddReference("System.Drawing")

from Autodesk.Revit.DB import CategoryType, Transaction
from Autodesk.Revit.UI import TaskDialog, TaskDialogCommonButtons, TaskDialogResult
from System.Windows.Forms import (
    Form, CheckedListBox, Button, DialogResult, DockStyle,
    Padding, FormStartPosition, FormBorderStyle, TextBox, Label, Panel,
    Control, Keys
)
from System.Drawing import Point


# ============================================================
# Revit Context
# ============================================================
uidoc = __revit__.ActiveUIDocument
if uidoc is None:
    raise Exception("No active Revit document found.")

doc  = uidoc.Document
view = uidoc.ActiveView
if view is None:
    raise Exception("No active view found.")


# ============================================================
# Settings Storage
# ============================================================
script_dir    = os.path.dirname(__file__)
settings_path = os.path.join(script_dir, "excluded_annotations.json")

def load_previous_exclusions():
    if os.path.exists(settings_path):
        try:
            with open(settings_path, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_exclusions(excluded_list):
    try:
        with open(settings_path, "w") as f:
            json.dump(excluded_list, f)
    except:
        pass


# ============================================================
# Category Selection UI
# ============================================================
class CategorySelector(Form):

    def __init__(self, categories, previously_excluded):
        self.Text            = "Exclude Annotation Categories"
        self.Width           = 400
        self.Height          = 550
        self.StartPosition   = FormStartPosition.CenterScreen
        self.FormBorderStyle = FormBorderStyle.FixedDialog
        self.MaximizeBox     = False
        self.MinimizeBox     = False

        self.sorted_cats     = sorted(categories, key=lambda c: c.Name.lower())
        # live_checked tracks ALL checked names across search filter changes
        self.live_checked    = list(previously_excluded)

        # Search panel
        self.search_panel         = Panel()
        self.search_panel.Dock    = DockStyle.Top
        self.search_panel.Height  = 55
        self.search_panel.Padding = Padding(8)

        self.search_label        = Label()
        self.search_label.Text   = "Search..."
        self.search_label.Dock   = DockStyle.Top
        self.search_label.Height = 18

        self.search_box              = TextBox()
        self.search_box.Dock         = DockStyle.Top
        self.search_box.Height       = 25
        self.search_box.TextChanged += self.filter_list

        self.search_panel.Controls.Add(self.search_box)
        self.search_panel.Controls.Add(self.search_label)

        # Checked list
        self.checked_list              = CheckedListBox()
        self.checked_list.Dock         = DockStyle.Fill
        self.checked_list.Padding      = Padding(10)
        self.checked_list.ItemCheck   += self.item_check_changed
        self.populate_list(self.sorted_cats)

        # OK button
        self.ok_button              = Button()
        self.ok_button.Text         = "OK"
        self.ok_button.Width        = 100
        self.ok_button.Height       = 32
        self.ok_button.Dock         = DockStyle.Bottom
        self.ok_button.DialogResult = DialogResult.OK

        self.Controls.Add(self.checked_list)
        self.Controls.Add(self.search_panel)
        self.Controls.Add(self.ok_button)

        self.AcceptButton = self.ok_button
        self.CancelButton = self.ok_button

    def populate_list(self, categories):
        # Temporarily detach event to avoid firing during rebuild
        self.checked_list.ItemCheck -= self.item_check_changed
        self.checked_list.Items.Clear()
        for cat in categories:
            is_checked = cat.Name in self.live_checked
            self.checked_list.Items.Add(cat.Name, is_checked)
        self.checked_list.ItemCheck += self.item_check_changed

    def item_check_changed(self, sender, event):
        # Update live_checked immediately when user checks/unchecks
        item_name = str(self.checked_list.Items[event.Index])
        # event.NewValue reflects the state AFTER the click
        from System.Windows.Forms import CheckState
        if event.NewValue == CheckState.Checked:
            if item_name not in self.live_checked:
                self.live_checked.append(item_name)
        else:
            if item_name in self.live_checked:
                self.live_checked.remove(item_name)

    def filter_list(self, sender, event):
        # No need to snapshot — live_checked already up to date via item_check_changed
        text     = self.search_box.Text.lower()
        filtered = [c for c in self.sorted_cats if text in c.Name.lower()]
        self.populate_list(filtered)

    def get_excluded(self):
        return list(self.live_checked)


# ============================================================
# Toggle Logic
# ============================================================
def run_toggle(view, excluded_names):
    cats = [c for c in list(doc.Settings.Categories)
            if c.CategoryType == CategoryType.Annotation]

    current_state = None
    for cat in cats:
        if view.CanCategoryBeHidden(cat.Id):
            current_state = view.GetCategoryHidden(cat.Id)
            break

    if current_state is None:
        TaskDialog.Show("Toggle Annotations",
                        u"\u26a0\ufe0f No hideable annotation categories found in this view.")
        return

    new_state = not current_state

    t = Transaction(doc, "Toggle Annotation Categories")
    t.Start()
    for cat in cats:
        try:
            if view.CanCategoryBeHidden(cat.Id):
                if new_state and cat.Name in excluded_names:
                    continue
                view.SetCategoryHidden(cat.Id, new_state)
        except:
            pass
    t.Commit()

    if new_state:
        kept = "\n".join(excluded_names) if excluded_names else "None"
        msg  = u"🧙‍♂️ I have Hidden all annotation categories under the carpet.\n\nKept visible only:\n" + kept
    else:
        msg  = u"\U0001f441\ufe0f All annotation categories are now visible."

    TaskDialog.Show("Toggle Annotations", msg)


def toggle_annotation_categories(view):
    # Block if View Template active
    if view.ViewTemplateId and view.ViewTemplateId.IntegerValue != -1:
        TaskDialog.Show(
            "Toggle Annotations",
            u"\u26d4 Ohooo \n\n This view has an active View Template applied.\n\n"
            "This is Blocking me\n\n"
            "Remove it and try again."
        )
        return

    excluded_names = load_previous_exclusions()
    run_toggle(view, excluded_names)


def open_exclusion_editor(view):
    # Block if View Template active
    if view.ViewTemplateId and view.ViewTemplateId.IntegerValue != -1:
        TaskDialog.Show(
            "Toggle Annotations",
            u"\u26d4 This view has an active View Template.\n\n"
            "Remove or detach the View Template and try again."
        )
        return

    cats           = [c for c in list(doc.Settings.Categories)
                      if c.CategoryType == CategoryType.Annotation]
    excluded_names = load_previous_exclusions()

    form = CategorySelector(cats, excluded_names)
    if form.ShowDialog() == DialogResult.OK:
        excluded_names = form.get_excluded()
        save_exclusions(excluded_names)
        # Run toggle immediately after saving exclusions
        run_toggle(view, excluded_names)


# ============================================================
# Entry Point
# ============================================================
shift_held = (int(Control.ModifierKeys) & int(Keys.Shift)) != 0

if shift_held:
    open_exclusion_editor(view)
else:
    toggle_annotation_categories(view)