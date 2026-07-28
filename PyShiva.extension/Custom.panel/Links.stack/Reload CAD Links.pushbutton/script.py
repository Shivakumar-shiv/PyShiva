# -*- coding: utf-8 -*-
__title__ = "Open/Reload\n CAD Files"
__author__ = "Shiva"
__doc__ = """Version: 4.0
Date: 19.12.2025
______________________________________________________________
Description:
Opens the folder location of LINKED CAD files (📁)
Identifies IMPORTED CAD files (📌)
Removes phantom CADs like "location «Not Shared»"
Sorts Linked first, Imported second.
NEW: Ability to reload CAD files from their location

______________________________________________________________
How-To:
1. Select a CAD file in Revit (optional)
2. Choose action: Open Folder or Reload File
3. Select CAD file from list
4. Linked → folder opens or file reloads
5. Imported → message shown
"""

from pyrevit import forms, revit, DB
from Autodesk.Revit.DB import ModelPathUtils
import subprocess
import os

# --------------------------------------------------------------
# Helper: Open folder
# --------------------------------------------------------------
def open_file_location(path):
    if not path or not os.path.exists(path):
        forms.alert("⚠️ File does not exist:\n{}".format(path))
        return
    subprocess.Popen(r'explorer /select,"{}"'.format(path))

# --------------------------------------------------------------
# Helper: CAD link path
# --------------------------------------------------------------
def get_link_path(link):
    try:
        xref = link.GetExternalFileReference()
        if xref:
            mp = xref.GetAbsolutePath()
            return ModelPathUtils.ConvertModelPathToUserVisiblePath(mp)
        return None
    except Exception:
        return None

# --------------------------------------------------------------
# Helper: Reload CAD file
# --------------------------------------------------------------
def reload_cad_file(doc, cad_link_type):
    """
    Reloads a CAD link from its current path.
    Returns (success: bool, message: str)
    """
    try:
        # Check if it's actually a CADLinkType
        if not isinstance(cad_link_type, DB.CADLinkType):
            return False, "❌ Cannot reload: This is an IMPORTED CAD file (not linked)."
        
        # Get the external file reference
        xref = cad_link_type.GetExternalFileReference()
        if not xref:
            return False, "❌ Cannot reload: No external file reference found."
        
        # Get the path
        path = get_link_path(cad_link_type)
        if not path:
            return False, "❌ Cannot reload: Could not retrieve file path."
        
        # Check if file exists
        if not os.path.exists(path):
            return False, "❌ Cannot reload: File does not exist at the specified location.\nPath: {}".format(path)
        
        # Check if it's a file (not a directory)
        if not os.path.isfile(path):
            return False, "❌ Cannot reload: Path exists but is not a file.\nPath: {}".format(path)
        
        # Perform the reload using LoadFrom method
        t = DB.Transaction(doc, "Reload CAD Link")
        t.Start()
        try:
            # Use LoadFrom with the file path directly
            result = cad_link_type.LoadFrom(path)
            
            t.Commit()
            
            if result:
                return True, "✅ Successfully reloaded!\n{}".format(path)
            else:
                return False, "❌ Reload completed but returned unsuccessful result.\nPath: {}".format(path)
                
        except Exception as e:
            t.RollBack()
            return False, "❌ Failed to reload: {}\nPath: {}".format(str(e), path)
            
    except Exception as e:
        return False, "❌ Error during reload: {}".format(str(e))

# --------------------------------------------------------------
# Safe method to get visible CAD name
# --------------------------------------------------------------
def get_visible_cad_name(el):
    """Gets the visible name shown in Revit UI for CAD files."""
    # Try SYMBOL_NAME_PARAM first (works for imports)
    p = el.get_Parameter(DB.BuiltInParameter.SYMBOL_NAME_PARAM)
    if p:
        val = p.AsString()
        if val:
            return val

    # Fallback: Type Name for CADLinkType
    p2 = el.get_Parameter(DB.BuiltInParameter.ALL_MODEL_TYPE_NAME)
    if p2:
        val2 = p2.AsString()
        if val2:
            return val2

    # Fallback: element name
    if hasattr(el, "Name"):
        return el.Name

    return None

# --------------------------------------------------------------
# Collect CAD files
# --------------------------------------------------------------
def get_all_cads(doc):
    cad_links = list(DB.FilteredElementCollector(doc).OfClass(DB.CADLinkType))
    cad_imports = list(DB.FilteredElementCollector(doc).OfClass(DB.ImportInstance))
    return cad_links, cad_imports

# --------------------------------------------------------------
# MAIN SCRIPT
# --------------------------------------------------------------
def main():
    doc = revit.doc
    uidoc = revit.uidoc

    # ===============================================================
    # 1. ASK USER: OPEN FOLDER OR RELOAD?
    # ===============================================================
    action_options = ["📁 Open Folder Location", "🔄 Reload CAD File"]
    selected_action = forms.CommandSwitchWindow.show(
        action_options,
        message="What would you like to do?"
    )
    
    if not selected_action:
        return  # User cancelled
    
    is_reload_mode = (selected_action == "🔄 Reload CAD File")

    # ===============================================================
    # 2. PRE-SELECTION
    # ===============================================================
    sel_ids = uidoc.Selection.GetElementIds()
    chosen_element = None

    if sel_ids:
        el = doc.GetElement(list(sel_ids)[0])
        if isinstance(el, DB.ImportInstance):
            chosen_element = doc.GetElement(el.GetTypeId())
        elif isinstance(el, DB.CADLinkType):
            chosen_element = el

    # ===============================================================
    # 3. SHOW LIST IF NOT PRESELECTED
    # ===============================================================
    if not chosen_element:
        cad_links, cad_imports = get_all_cads(doc)

        linked_list = []
        imported_list = []
        element_map = {}
        processed_type_ids = set()  # Track processed CADLinkType IDs

        # ----- Process CAD Links FIRST -----
        for link in cad_links:
            type_id = link.Id
            
            # Skip if already processed
            if type_id in processed_type_ids:
                continue
                
            name = get_visible_cad_name(link)
            if not name:
                continue

            # Skip phantoms
            if "Not Shared" in name or "«Not Shared»" in name:
                continue

            path = get_link_path(link)

            if path:
                label = "📁 {}\n   {}".format(name, path)
                linked_list.append(label)
                element_map[label] = link
                processed_type_ids.add(type_id)
            else:
                label = "📌 {} (Imported)".format(name)
                imported_list.append(label)
                element_map[label] = link
                processed_type_ids.add(type_id)

        # ----- Process Imported Instances (skip if type already processed) -----
        for inst in cad_imports:
            type_id = inst.GetTypeId()
            
            # Skip if we already processed this type
            if type_id in processed_type_ids:
                continue
                
            name = get_visible_cad_name(inst)
            if not name:
                continue

            # Skip phantoms
            if "Not Shared" in name or "«Not Shared»" in name:
                continue

            label = "📌 {} (Imported)".format(name)
            imported_list.append(label)
            element_map[label] = inst
            processed_type_ids.add(type_id)

        # Sort
        linked_list.sort(key=lambda x: x.lower())
        imported_list.sort(key=lambda x: x.lower())
        display_list = linked_list + imported_list

        if not display_list:
            forms.alert("⚠️ No CAD files found in model.")
            return

        chosen_label = forms.SelectFromList.show(display_list, title="Select CAD File")
        if not chosen_label:
            return

        chosen_element = element_map[chosen_label]

    # ===============================================================
    # 4. FINAL ACTION
    # ===============================================================
    if is_reload_mode:
        # RELOAD MODE
        if isinstance(chosen_element, DB.CADLinkType):
            success, message = reload_cad_file(doc, chosen_element)
            forms.alert(message)
        else:
            forms.alert("❌ Cannot reload: This is an IMPORTED CAD file (not linked).")
    else:
        # OPEN FOLDER MODE
        if isinstance(chosen_element, DB.CADLinkType):
            path = get_link_path(chosen_element)
            if path:
                # Check if file exists before trying to open
                if os.path.exists(path):
                    open_file_location(path)
                    forms.alert("🎉 Folder opened!\n{}".format(path))
                else:
                    forms.alert("⚠️ File path not found (file may have been moved or deleted):\n{}".format(path))
            else:
                forms.alert("📌 This CAD is IMPORTED (no folder exists).")
        else:
            forms.alert("📌 This CAD is IMPORTED (no file path exists).")

# Run
if __name__ == "__main__":
    main()