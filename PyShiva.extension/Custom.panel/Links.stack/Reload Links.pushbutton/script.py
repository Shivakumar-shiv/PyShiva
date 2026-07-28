# -*- coding: utf-8 -*-
__title__   = "Reload\nLinks 🔄"
__doc__     = """Version = 4.0
Date    = 27.05.2025
________________________________________________________________
Description:
🔗 Reload any linked file in your Revit project in one click!
Works with RVT 🏗  IFC 🧩  CAD 📐  linked Images 🖼
✅ FULL SUPPORT: Local files • Network drives • UNC paths • 
                 BIM360 • ACC • Cloud models

HOW IT WORKS:
- 🖱️  Pre-select a link on screen OR in the Project Browser
- 📋  Or run with nothing selected → pick from the full list
- 📌  Imported files are detected and skipped (cannot reload)
- 📊  Results shown instantly with Revit's own messages
________________________________________________________________
🧩 How-To:
1. (Optional) Select one or more links in the viewport
   OR select a link in the Project Browser
2. 🖲️  Click the Reload Links button
3. 📋  If nothing selected → choose from the full link list
4. ✅  Review the reload results in the summary dialog
________________________________________________________________
🆕 Last Updates:
- [27/05/2025] v3.1 🌐  Cloud / network / UNC path support
- [27/05/2025] v2.0 🖼️  Added linked image support
- [27/05/2025] v1.0 🌱  First release
________________________________________________________________
🦸 Author: Shiva"""

# ╦╔╦╗╔═╗╔═╗╦═╗╔╦╗╔═╗
# ║║║║╠═╝║ ║╠╦╝ ║ ╚═╗
# ╩╩ ╩╩  ╚═╝╩╚═ ╩ ╚═╝ IMPORTS
# ==================================================
import os
import sys

import clr
clr.AddReference('RevitAPI')
clr.AddReference('RevitAPIUI')

from Autodesk.Revit.DB import (
    FilteredElementCollector,
    RevitLinkType, RevitLinkInstance,
    CADLinkType,  ImportInstance,
    ImageType,
    ModelPathUtils, Element,
    LinkLoadResultType, Transaction,
)

from pyrevit import revit, forms

# ╦  ╦╔═╗╦═╗╦╔═╗╔╗ ╦  ╔═╗╔═╗
# ╚╗╔╝╠═╣╠╦╝║╠═╣╠╩╗║  ║╣ ╚═╗
#  ╚╝ ╩ ╩╩╚═╩╩ ╩╚═╝╩═╝╚═╝╚═╝ VARIABLES
# ==================================================
doc   = revit.doc
uidoc = revit.uidoc

# emoji icon per link kind
KIND_ICON = {
    "RVT": u"🏗",
    "IFC": u"🧩",
    "CAD": u"📐",
    "IMG": u"🖼",
}


# ╔═╗╦ ╦╔╗╔╔═╗╔╦╗╦╔═╗╔╗╔╔═╗
# ╠╣ ║ ║║║║║   ║ ║║ ║║║║╚═╗
# ╚  ╚═╝╝╚╝╚═╝ ╩ ╩╚═╝╝╚╝╚═╝ FUNCTIONS
# ==================================================

def get_link_path(link_type):
    """Get path string. Returns '' on any error (which is fine)."""
    try:
        ext_ref = link_type.GetExternalFileReference()
        if ext_ref is None:
            return ""
        return ModelPathUtils.ConvertModelPathToUserVisiblePath(
            ext_ref.GetAbsolutePath()
        )
    except Exception:
        return ""


def detect_kind(link_type, path):
    """Classify into RVT / IFC / CAD / IMG."""
    if isinstance(link_type, CADLinkType):
        return "CAD"
    if isinstance(link_type, ImageType):
        return "IMG"
    ext = os.path.splitext(path)[-1].lower() if path else ""
    return "IFC" if ext == ".ifc" else "RVT"


def sort_key(item):
    """Sort: reloadable first, imported last. Then A-Z."""
    group = 2 if item.is_imported else 0
    return (group, item.name.lower())


def format_results_table(results):
    """Monospaced table for forms.alert."""
    W   = 38
    SEP = u"\u2500" * (W + 18)
    lines = [
        u"{:<3} {:<{w}}  {}".format("", "Link Name", "Status", w=W),
        SEP,
    ]
    for kind, name, status, _detail in results:
        icon  = KIND_ICON.get(kind, kind)
        short = name if len(name) <= W else name[:W - 3] + u"..."
        lines.append(u"{:<3} {:<{w}}  {}".format(icon, short, status, w=W))
    lines.append(SEP)
    return u"\n".join(lines)


# ╔═╗╦  ╔═╗╔═╗╔═╗╔═╗╔═╗
# ║  ║  ╠═╣╚═╗╚═╗║╣ ╚═╗
# ╚═╝╩═╝╩ ╩╚═╝╚═╝╚═╝╚═╝ CLASSES
# ==================================================

class LinkItem(object):
    """
    Simple wrapper: just hold the link type and whether it's imported.
    No path validation — Revit's API handles everything.
    """

    def __init__(self, link_type, is_imported=False):
        self.link_type   = link_type
        self.is_imported = is_imported
        self.name        = Element.Name.GetValue(link_type)
        self.path        = get_link_path(link_type) if not is_imported else ""
        self.kind        = detect_kind(link_type, self.path)

    def __str__(self):
        icon = KIND_ICON.get(self.kind, self.kind)
        if self.is_imported:
            return u"{icon}  {name}    📌 IMPORTED".format(
                icon=icon, name=self.name)
        return u"{icon}  {name}".format(icon=icon, name=self.name)

    def reload(self):
        """
        Reload this link. Let Revit's API do all the work.
        
        Revit handles:
          • Cloud models (BIM360 / ACC)
          • Network drives / UNC paths
          • Local files
          • All path resolution internally
        
        We just call Reload() / LoadFrom() and catch any exception.
        """
        # Imported files truly cannot reload
        if self.is_imported:
            return (u"📌 IMPORTED", u"Use Link CAD (not Import) to enable reload.")

        # Try to reload — Revit knows how to handle all path types
        try:
            # CAD and Image: need explicit Transaction + LoadFrom
            if isinstance(self.link_type, CADLinkType):
                t = Transaction(doc, u"Reload CAD — {}".format(self.name))
                t.Start()
                try:
                    result = self.link_type.LoadFrom(self.path)
                    t.Commit()
                    return (u"✅ OK", u"Reloaded from Revit Manage Links.")
                except Exception as ex:
                    t.RollBack()
                    return (u"❌ ERROR", str(ex))

            if isinstance(self.link_type, ImageType):
                t = Transaction(doc, u"Reload Image — {}".format(self.name))
                t.Start()
                try:
                    result = self.link_type.LoadFrom(self.path)
                    t.Commit()
                    return (u"✅ OK", u"Reloaded from Revit Manage Links.")
                except Exception as ex:
                    t.RollBack()
                    return (u"❌ ERROR", str(ex))

            # RVT / IFC: Reload() handles own transaction
            result = self.link_type.Reload()
            if result is None:
                return (u"✅ OK", u"Reloaded from Revit Manage Links.")
            if result.LoadResult == LinkLoadResultType.LinkLoaded:
                return (u"✅ OK", u"Reloaded from Revit Manage Links.")
            return (u"❌ FAILED", str(result.LoadResult))

        except Exception as ex:
            return (u"❌ ERROR", str(ex))


# ╔═╗╔═╗╦  ╦  ╔═╗╔═╗╔╦╗╔═╗╦═╗
# ║  ║ ║║  ║  ║╣ ║   ║ ║ ║╠╦╝
# ╚═╝╚═╝╩═╝╩═╝╚═╝╚═╝ ╩ ╚═╝╩╚═ COLLECTOR
# ==================================================

def get_all_link_items():
    """
    Collect all links from the document.
    No filtering, no validation — just get the list.
    """
    items              = []
    processed_type_ids = set()

    # RVT + IFC
    for lt in FilteredElementCollector(doc).OfClass(RevitLinkType).ToElements():
        items.append(LinkItem(lt))
        processed_type_ids.add(lt.Id)

    # CAD
    for lt in FilteredElementCollector(doc).OfClass(CADLinkType).ToElements():
        name = Element.Name.GetValue(lt)
        if not name or "Not Shared" in name:
            processed_type_ids.add(lt.Id)
            continue
        path        = get_link_path(lt)
        is_imported = not bool(path)
        items.append(LinkItem(lt, is_imported=is_imported))
        processed_type_ids.add(lt.Id)

    # ImportInstance (embedded CADs)
    for inst in FilteredElementCollector(doc).OfClass(ImportInstance).ToElements():
        tid = inst.GetTypeId()
        if tid in processed_type_ids:
            continue
        lt = doc.GetElement(tid)
        if lt is None:
            continue
        name = Element.Name.GetValue(lt)
        if not name or "Not Shared" in name:
            continue
        items.append(LinkItem(lt, is_imported=True))
        processed_type_ids.add(tid)

    # Images
    for lt in FilteredElementCollector(doc).OfClass(ImageType).ToElements():
        if get_link_path(lt):
            items.append(LinkItem(lt))

    items.sort(key=sort_key)
    return items


# ╔╦╗╔═╗╦╔╗╔
# ║║║╠═╣║║║║
# ╩ ╩╩ ╩╩╝╚╝ MAIN
# ==================================================
if __name__ == "__main__":

    # ── 1. Collect all links ───────────────────────────────────────────────
    all_link_items = get_all_link_items()
    if not all_link_items:
        forms.alert(
            u"No linked files found in this project.\n"
            u"Use Insert \u2192 Link Revit / Link CAD / Link IFC / Link Image.",
            exitscript=True
        )

    selected_items = []

    # ── 2. Selection (3 branches) ──────────────────────────────────────────
    sel_ids = uidoc.Selection.GetElementIds()
    sel_els = [doc.GetElement(i) for i in sel_ids]

    # Branch A — viewport instance
    link_instances = [e for e in sel_els
                      if isinstance(e, (RevitLinkInstance, ImportInstance))]

    # Branch B — Project Browser type
    link_types_direct = [e for e in sel_els
                         if isinstance(e, (RevitLinkType, CADLinkType, ImageType))]

    if link_instances:
        seen_ids = set()
        for inst in link_instances:
            tid = inst.GetTypeId()
            if tid in seen_ids:
                continue
            seen_ids.add(tid)
            lt = doc.GetElement(tid)
            if lt is None:
                continue
            is_imp = isinstance(lt, CADLinkType) and not get_link_path(lt)
            selected_items.append(LinkItem(lt, is_imported=is_imp))

    elif link_types_direct:
        seen_ids = set()
        for lt in link_types_direct:
            if lt.Id in seen_ids:
                continue
            seen_ids.add(lt.Id)
            is_imp = isinstance(lt, CADLinkType) and not get_link_path(lt)
            selected_items.append(LinkItem(lt, is_imported=is_imp))

    else:
        # Branch C — show list
        chosen = forms.SelectFromList.show(
            all_link_items,
            title=u"🔄  Select Links to Reload",
            multiselect=True,
            button_name=u"Reload Selected",
        )
        if not chosen:
            forms.alert(u"No files selected. Reload cancelled.", exitscript=True)
        selected_items = list(chosen)

    if not selected_items:
        forms.alert(u"No links selected. Nothing to reload.", exitscript=True)

    # ── 3. Warn: imported files cannot reload ──────────────────────────────
    imported_items = [i for i in selected_items if i.is_imported]
    if imported_items:
        names = u"\n".join([u"   📌  " + i.name for i in imported_items])
        forms.alert(
            u"These files are IMPORTED (not linked) and cannot reload:\n\n{}\n\n"
            u"💡 Use 'Insert \u2192 Link CAD' (not 'Import') to enable reloading.".format(names)
        )

    # ── 4. Reload ──────────────────────────────────────────────────────────
    results = []
    for item in selected_items:
        status, detail = item.reload()
        results.append((item.kind, item.name, status, detail))

    # ── 5. Show results ────────────────────────────────────────────────────
    count_ok     = sum(1 for r in results if r[2].startswith(u"✅"))
    count_fail   = sum(1 for r in results if r[2].startswith(u"❌"))
    count_import = sum(1 for r in results if r[2].startswith(u"📌"))

    table = format_results_table(results)

    if count_fail == 0 and count_import == 0:
        footer = u"🎉  All links reloaded successfully!"
    elif count_ok == 0:
        footer = u"💥  No links were reloaded. Check Manage \u2192 Links."
    else:
        footer = u"⚠  Partial reload — review failed rows above."

    summary = (
        u"✅ {ok} reloaded   "
        u"❌ {fail} failed   "
        u"📌 {imp} imported"
    ).format(ok=count_ok, fail=count_fail, imp=count_import)

    forms.alert(
        u"{table}\n\n{summary}\n\n{footer}".format(
            table=table, summary=summary, footer=footer
        ),
        title=u"🔄  Reload Links — Results",
    )