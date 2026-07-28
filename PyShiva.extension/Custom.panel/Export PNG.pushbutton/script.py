# -*- coding: utf-8 -*-
__title__   = "Export\n PNG-JPG ✨"
__doc__     = """Version = 2.4
Date    = 07.11.2025
________________________________________________________________
Description:

🖼️ This handy tool lets you export the visible part of your screen as PNG or JPG !  

HOW IT WORKS:
- 🎨 Choose between two formats: PNG 🖌️ or JPG 📸  
- 📏 Pick your desired resolution: 150DPI / 300DPI / 600DPI  
- 💾 Decide where to save your masterpiece  

________________________________________________________________
🧩 How-To:

1. 📐 Adjust the visible screen area you want to capture  
2. 🖲️ Hit the export button  
3. 🔄 Select your preferred format: PNG or JPG  
4. ⚙️ Choose your resolution: 150DPI / 300DPI / 600DPI  
5. 📂 Pick the folder where you want to save your image  

________________________________________________________________
🆕 Last Updates:
- [04/11/2025] v1.0 🌱 First release  
- [04/10/2025] v1.5 💾 Added directory selection  
- [05/10/2025] v2.0 🖼️ Added JPG export support  
- [05/11/2025] v2.1 🪄 Fixed "os not defined" issue  
- [05/11/2025] v2.2 📂 Added "Open Folder / FILE" option after export
- [07/11/2025] v2.2 🈚 Added autosugest name
________________________________________________________________
🦸 Author: Shiva"""

from pyrevit import revit, DB, forms
import os
import subprocess
import datetime


# ------------------------------------------------------------
# STEP 1 — Choose file format
# ------------------------------------------------------------
format_choice = forms.CommandSwitchWindow.show(
    ["JPG", "PNG"],
    message="Select image format to export"
)

if not format_choice:
    forms.alert("Export canceled by user.", exitscript=True)


# ------------------------------------------------------------
# STEP 2 — Choose resolution (DPI)
# ------------------------------------------------------------
dpi_choice = forms.CommandSwitchWindow.show(
    ["150 DPI", "300 DPI", "600 DPI"],
    message="Select export resolution"
)

if not dpi_choice:
    forms.alert("Export canceled by user.", exitscript=True)

dpi_map = {
    "150 DPI": DB.ImageResolution.DPI_150,
    "300 DPI": DB.ImageResolution.DPI_300,
    "600 DPI": DB.ImageResolution.DPI_600
}


# ------------------------------------------------------------
# STEP 3 — Auto Filename Suggestion
# ------------------------------------------------------------
doc = revit.doc
view = doc.ActiveView
project_name = doc.Title.replace(" ", "_")
view_name = view.Name.replace(" ", "_").replace("/", "-").replace("\\", "-")
date_str = datetime.datetime.now().strftime("%Y-%m-%d")

file_ext = 'jpg' if format_choice == "JPG" else 'png'
default_name = "{}_{}_{}.{}".format(project_name, view_name, date_str, file_ext)

save_dialog = forms.save_file(
    file_ext=file_ext,
    title='Export current view as {}'.format(format_choice),
    init_dir=None,
    default_name=default_name
)

if not save_dialog:
    forms.alert("No file selected. Export canceled.", exitscript=True)


# ------------------------------------------------------------
# STEP 4 — Set up export options
# ------------------------------------------------------------
options = DB.ImageExportOptions()
options.ExportRange = DB.ExportRange.VisibleRegionOfCurrentView
options.FilePath = save_dialog

if format_choice == "JPG":
    options.HLRandWFViewsFileType = DB.ImageFileType.JPEGLossless
    options.ShadowViewsFileType = DB.ImageFileType.JPEGLossless
else:
    options.HLRandWFViewsFileType = DB.ImageFileType.PNG
    options.ShadowViewsFileType = DB.ImageFileType.PNG

options.ImageResolution = dpi_map[dpi_choice]
options.ZoomType = DB.ZoomFitType.Zoom


# ------------------------------------------------------------
# STEP 5 — Execute export with progress bar
# ------------------------------------------------------------
export_success = False
try:
    with forms.ProgressBar(title="Exporting view as {}...".format(format_choice)) as pb:
        for i in range(0, 100, 20):
            pb.update_progress(i, 100)
        revit.doc.ExportImage(options)
        pb.update_progress(100, 100)
    export_success = True

except Exception as e:
    forms.alert("❌ Export failed:\n\n{}".format(e), exitscript=True)


# ------------------------------------------------------------
# STEP 6 — Notify and offer open options
# ------------------------------------------------------------
if export_success:
    user_choice = forms.alert(
        "✅ Export successful!\n\n"
        "Format: {}\nResolution: {}\nSaved as:\n{}\n\n"
        "What would you like to do next?".format(
            format_choice, dpi_choice, save_dialog
        ),
        options=["🗂 Open Folder", "🖼 Open File", "❌ Close"]
    )

    try:
        folder_path = os.path.dirname(save_dialog)
        if user_choice == "🗂 Open Folder":
            if os.path.exists(folder_path):
                subprocess.Popen(r'explorer "{}"'.format(folder_path))

        elif user_choice == "🖼 Open File":
            if os.path.exists(save_dialog):
                subprocess.Popen(r'explorer "{}"'.format(save_dialog))
            else:
                forms.alert("⚠️ File not found:\n{}".format(save_dialog))

    except Exception as e:
        forms.alert("⚠️ Could not open:\n\n{}".format(e))
