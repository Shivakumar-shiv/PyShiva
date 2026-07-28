# -*- coding: utf-8 -*-
__title__   = "Duplicate Views\n with Rename"
__doc__     = """Version = 3.0
Date    = 30.10.2025
________________________________________________________________
Description:

🧠 This tool allows you to either duplicate or rename selected views with options to:

HOW IT WORKS:
- Duplicate views with different duplication types
- Rename existing views directly
- Apply find & replace to view names
- Add prefix and suffix to view names
- Preview all changes before applying

________________________________________________________________
🧩 How-To:

1. Pre-select views in the Project Browser, or
2. Run the tool and select views from a dialog
3. Choose to Duplicate or Rename
4. If Duplicate: Choose duplication type, then configure renaming
5. If Rename: Configure renaming options directly

________________________________________________________________
Last Updates:
- [29/10/2025] v1.0 First relese 
- [29/10/2025] v1.5 UI Modified
- [29/10/2025] v2.0 Bug fix in Renaming  
- [30/10/2025] v3.0 Added Renaming Views (Without Duplication)  
________________________________________________________________
Author: Shiva"""


__title__ = "Duplicate or\n✨ Rename Views"
__author__ = "[Shiva]"

# Import required modules
from pyrevit import revit, DB, script, forms
from System.Collections.Generic import List
import re

# Get logger for debugging
logger = script.get_logger()
output = script.get_output()

# Get the current document
doc = revit.doc
uidoc = revit.uidoc


def get_selected_views():
    """
    Get views pre-selected in the Project Browser.
    Returns a list of View objects or None if no views selected.
    """
    selection = uidoc.Selection
    selected_ids = selection.GetElementIds()

    views = []
    for elem_id in selected_ids:
        element = doc.GetElement(elem_id)
        # Check if the element is a View (excluding ViewSheets)
        if isinstance(element, DB.View) and not isinstance(element, DB.ViewSheet):
            views.append(element)

    return views if views else None


def prompt_view_selection():
    """
    Show a dialog to let user select views if none were pre-selected.
    Returns a list of selected View objects or None if cancelled.
    """
    # Collect all views in the project (excluding templates and sheets)
    all_views = DB.FilteredElementCollector(doc) \
        .OfClass(DB.View) \
        .WhereElementIsNotElementType() \
        .ToElements()

    # Filter out view templates and sheets
    valid_views = [v for v in all_views
                   if not v.IsTemplate
                   and not isinstance(v, DB.ViewSheet)]

    if not valid_views:
        forms.alert("❌ No views found in the project.", exitscript=True)

    # Create a dictionary for display: "View Name [View Type]"
    view_dict = {}
    for view in valid_views:
        view_type = view.ViewType
        display_name = "{} [{}]".format(
            view.Name,
            view_type.ToString()
        )
        view_dict[display_name] = view

    # Show selection dialog
    selected_names = forms.SelectFromList.show(
        sorted(view_dict.keys()),
        title="📋 Select Views",
        width=600,
        height=500,
        multiselect=True,
        button_name="Select Views"
    )

    if not selected_names:
        return None

    # Return the actual View objects
    return [view_dict[name] for name in selected_names]


def get_operation_mode():
    """
    Prompt user to select operation mode: Duplicate or Rename.
    Returns 'duplicate' or 'rename' or None if cancelled.
    """
    from collections import OrderedDict
    options = OrderedDict([
        ("📋 Duplicate Views", "duplicate"),
        ("✏️ Rename Views", "rename")
    ])

    selected = forms.CommandSwitchWindow.show(
        options.keys(),
        message="🎯 What would you like to do?"
    )

    if not selected:
        return None

    return options[selected]


def get_duplication_option():
    """
    Prompt user to select duplication type.
    Returns ViewDuplicateOption enum value or None if cancelled.
    """
    # Ordered dictionary to maintain specific order
    from collections import OrderedDict
    options = OrderedDict([
        ("📄 Duplicate", DB.ViewDuplicateOption.Duplicate),
        ("📋 Duplicate with Detailing", DB.ViewDuplicateOption.WithDetailing),
        ("🔗 Duplicate as Dependent", DB.ViewDuplicateOption.AsDependent)
    ])

    selected = forms.CommandSwitchWindow.show(
        options.keys(),
        message="🎯 Select duplication type:"
    )

    if not selected:
        return None

    return options[selected]


def get_rename_options(views, is_duplicate_mode=False):
    """
    Prompt user for renaming options with live preview using WPF form.

    Args:
        views: List of View objects
        is_duplicate_mode: If True, preview shows duplicated names first

    Returns dict with renaming options or None if cancelled.
    """
    from pyrevit import forms
    from pyrevit.forms import WPFWindow
    import clr
    clr.AddReference('PresentationFramework')
    clr.AddReference('PresentationCore')
    from System.Windows import Window
    from System.Windows.Markup import XamlReader
    from System.IO import StringReader

    # Determine window title based on mode
    window_title = "✨ Rename Duplicated Views" if is_duplicate_mode else "✨ Rename Views"

    # XAML definition for the custom form with enhanced styling
    xaml_string = """
    <Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
            xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
            Title="{}" 
            Width="500" Height="600"
            WindowStartupLocation="CenterScreen"
            ResizeMode="NoResize"
            Background="#F5F5F5">
        <Grid Margin="15">
            <Grid.RowDefinitions>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="*"/>
                <RowDefinition Height="Auto"/>
            </Grid.RowDefinitions>

            <!-- Find & Replace Section -->
            <GroupBox Header="🔍 Find &amp; Replace" Grid.Row="0" Padding="8" Margin="0,0,0,12"
                      Background="White" BorderBrush="#DDDDDD" BorderThickness="1">
                <Grid>
                    <Grid.RowDefinitions>
                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                    </Grid.RowDefinitions>
                    <Grid.ColumnDefinitions>
                        <ColumnDefinition Width="90"/>
                        <ColumnDefinition Width="*"/>
                    </Grid.ColumnDefinitions>

                    <TextBlock Text="Find:" Grid.Row="0" Grid.Column="0" VerticalAlignment="Center" 
                               Margin="0,0,10,0" FontWeight="SemiBold"/>
                    <TextBox Name="FindText" Grid.Row="0" Grid.Column="1" Margin="0,0,0,8" 
                             Padding="8" FontSize="13" BorderBrush="#CCCCCC"/>

                    <TextBlock Text="Replace:" Grid.Row="1" Grid.Column="0" VerticalAlignment="Center" 
                               Margin="0,0,10,0" FontWeight="SemiBold"/>
                    <TextBox Name="ReplaceText" Grid.Row="1" Grid.Column="1" 
                             Padding="8" FontSize="13" BorderBrush="#CCCCCC"/>
                </Grid>
            </GroupBox>

            <!-- Prefix & Suffix Section -->
            <GroupBox Header="📝 Prefix &amp; Suffix" Grid.Row="1" Padding="8" Margin="0,0,0,12"
                      Background="White" BorderBrush="#DDDDDD" BorderThickness="1">
                <Grid>
                    <Grid.RowDefinitions>
                        <RowDefinition Height="Auto"/>
                        <RowDefinition Height="Auto"/>
                    </Grid.RowDefinitions>
                    <Grid.ColumnDefinitions>
                        <ColumnDefinition Width="90"/>
                        <ColumnDefinition Width="*"/>
                    </Grid.ColumnDefinitions>

                    <TextBlock Text="Prefix:" Grid.Row="0" Grid.Column="0" VerticalAlignment="Center" 
                               Margin="0,0,10,0" FontWeight="SemiBold"/>
                    <TextBox Name="PrefixText" Grid.Row="0" Grid.Column="1" Margin="0,0,0,8" 
                             Padding="8" FontSize="13" BorderBrush="#CCCCCC"/>

                    <TextBlock Text="Suffix:" Grid.Row="1" Grid.Column="0" VerticalAlignment="Center" 
                               Margin="0,0,10,0" FontWeight="SemiBold"/>
                    <TextBox Name="SuffixText" Grid.Row="1" Grid.Column="1" 
                             Padding="8" FontSize="13" BorderBrush="#CCCCCC"/>
                </Grid>
            </GroupBox>

            <!-- Preview Button -->
            <Button Name="PreviewButton" Content="🔄 Update Preview" Grid.Row="2" 
                    Height="35" Margin="0,0,0,12" FontWeight="Bold" FontSize="13"
                    Background="#4CAF50" Foreground="White" BorderThickness="0"
                    Cursor="Hand">
                <Button.Style>
                    <Style TargetType="Button">
                        <Setter Property="Background" Value="#EAE2B7"/>
                        <Style.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter Property="Background" Value="#45a049"/>
                            </Trigger>
                        </Style.Triggers>
                    </Style>
                </Button.Style>
            </Button>

            <!-- Preview Section Header -->
            <GroupBox Header="👁️ Live Preview" Grid.Row="3" Padding="8" Margin="0,0,0,8"
                      Background="White" BorderBrush="#DDDDDD" BorderThickness="1">
                <Grid>
                    <Grid.ColumnDefinitions>
                        <ColumnDefinition Width="*"/>
                        <ColumnDefinition Width="Auto"/>
                        <ColumnDefinition Width="*"/>
                    </Grid.ColumnDefinitions>

                    <TextBlock Text="Original Name" Grid.Column="0" FontWeight="Bold" 
                               HorizontalAlignment="Center" Margin="0,0,0,5" FontSize="12"/>
                    <TextBlock Text="➜" Grid.Column="1" FontWeight="Bold" 
                               HorizontalAlignment="Center" Margin="15,0,15,5" FontSize="14"/>
                    <TextBlock Text="New Name" Grid.Column="2" FontWeight="Bold" 
                               HorizontalAlignment="Center" Margin="0,0,0,5" FontSize="12" Foreground="#0066CC"/>
                </Grid>
            </GroupBox>

            <!-- Preview List -->
            <Border Grid.Row="4" BorderBrush="#DDDDDD" BorderThickness="1" 
                    Background="White" Margin="0,0,0,12">
                <ScrollViewer VerticalScrollBarVisibility="Auto">
                    <ListBox Name="PreviewList" BorderThickness="0" Background="Transparent">
                        <ListBox.ItemTemplate>
                            <DataTemplate>
                                <Border BorderBrush="#EEEEEE" BorderThickness="0,0,0,1" Padding="8,10">
                                    <Grid>
                                        <Grid.ColumnDefinitions>
                                            <ColumnDefinition Width="*"/>
                                            <ColumnDefinition Width="Auto"/>
                                            <ColumnDefinition Width="*"/>
                                        </Grid.ColumnDefinitions>

                                        <TextBlock Text="{{Binding Original}}" Grid.Column="0" 
                                                   TextWrapping="Wrap" VerticalAlignment="Center" 
                                                   FontSize="12"/>
                                        <TextBlock Text="➜" Grid.Column="1" Margin="12,0" 
                                                   FontWeight="Bold" FontSize="13" 
                                                   Foreground="#666666" VerticalAlignment="Center"/>
                                        <TextBlock Text="{{Binding New}}" Grid.Column="2" 
                                                   TextWrapping="Wrap" Foreground="#0066CC" 
                                                   FontWeight="SemiBold" FontSize="12" VerticalAlignment="Center"/>
                                    </Grid>
                                </Border>
                            </DataTemplate>
                        </ListBox.ItemTemplate>
                    </ListBox>
                </ScrollViewer>
            </Border>

            <!-- Action Buttons -->
            <StackPanel Grid.Row="5" Orientation="Horizontal" HorizontalAlignment="Right">
                <Button Name="OkButton" Content="✅ Apply" Width="120" Height="35" 
                        Margin="0,0,10,0" IsDefault="True" FontWeight="Bold" FontSize="13"
                        Background="#2196F3" Foreground="White" BorderThickness="0" Cursor="Hand">
                    <Button.Style>
                        <Style TargetType="Button">
                            <Setter Property="Background" Value="#2196F3"/>
                            <Style.Triggers>
                                <Trigger Property="IsMouseOver" Value="True">
                                    <Setter Property="Background" Value="#1976D2"/>
                                </Trigger>
                            </Style.Triggers>
                        </Style>
                    </Button.Style>
                </Button>
                <Button Name="CancelButton" Content="❌ Cancel" Width="100" Height="35" 
                        IsCancel="True" FontSize="13" Background="#F44336" 
                        Foreground="White" BorderThickness="0" Cursor="Hand">
                    <Button.Style>
                        <Style TargetType="Button">
                            <Setter Property="Background" Value="#F44336"/>
                            <Style.Triggers>
                                <Trigger Property="IsMouseOver" Value="True">
                                    <Setter Property="Background" Value="#D32F2F"/>
                                </Trigger>
                            </Style.Triggers>
                        </Style>
                    </Button.Style>
                </Button>
            </StackPanel>
        </Grid>
    </Window>
    """.format(window_title)

    # Parse XAML
    window = XamlReader.Parse(xaml_string)

    # Get controls
    find_textbox = window.FindName("FindText")
    replace_textbox = window.FindName("ReplaceText")
    prefix_textbox = window.FindName("PrefixText")
    suffix_textbox = window.FindName("SuffixText")
    preview_button = window.FindName("PreviewButton")
    preview_list = window.FindName("PreviewList")
    ok_button = window.FindName("OkButton")
    cancel_button = window.FindName("CancelButton")

    # Store original view names
    original_names = [v.Name for v in views]

    # Class to hold preview data
    class PreviewItem:
        def __init__(self, original, new):
            self.Original = original
            self.New = new

    def update_preview(sender=None, args=None):
        """Update the preview list with transformed names."""
        find_text = find_textbox.Text if find_textbox.Text else ""
        replace_text = replace_textbox.Text if replace_textbox.Text else ""
        prefix = prefix_textbox.Text if prefix_textbox.Text else ""
        suffix = suffix_textbox.Text if suffix_textbox.Text else ""

        preview_items = []
        for name in original_names:
            if is_duplicate_mode:
                # Simulate what Revit will name the duplicated view
                # Revit adds " Copy 1" (or higher number) after duplication
                duplicated_name = name + " Copy 1"

                # Remove " Copy X" pattern (where X is any number)
                pattern = r' Copy \d+$'
                new_name = re.sub(pattern, '', duplicated_name)
            else:
                # For rename mode, start with the original name
                new_name = name

            # Apply transformations to the name

            # Find & Replace
            if find_text:
                new_name = new_name.replace(find_text, replace_text)

            # Add Prefix
            if prefix:
                new_name = prefix + new_name

            # Add Suffix
            if suffix:
                new_name = new_name + suffix

            # If duplicate mode and no transformations were applied, add a space to avoid duplicate name error
            if is_duplicate_mode and not find_text and not prefix and not suffix:
                new_name = new_name + " "

            preview_items.append(PreviewItem(name, new_name))

        preview_list.ItemsSource = preview_items

    # Set up event handlers
    preview_button.Click += update_preview
    find_textbox.TextChanged += update_preview
    replace_textbox.TextChanged += update_preview
    prefix_textbox.TextChanged += update_preview
    suffix_textbox.TextChanged += update_preview

    # Initialize preview
    update_preview()

    # Dialog result
    dialog_result = {"accepted": False}

    def on_ok(sender, args):
        dialog_result["accepted"] = True
        dialog_result["find"] = find_textbox.Text if find_textbox.Text else None
        dialog_result["replace"] = replace_textbox.Text if replace_textbox.Text else ""
        dialog_result["prefix"] = prefix_textbox.Text if prefix_textbox.Text else ""
        dialog_result["suffix"] = suffix_textbox.Text if suffix_textbox.Text else ""
        window.Close()

    def on_cancel(sender, args):
        dialog_result["accepted"] = False
        window.Close()

    ok_button.Click += on_ok
    cancel_button.Click += on_cancel

    # Show dialog
    window.ShowDialog()

    if dialog_result["accepted"]:
        return dialog_result
    else:
        return None


def rename_views(views, rename_options):
    """
    Rename the provided views using find/replace, prefix, and suffix.

    Args:
        views: List of View objects to rename
        rename_options: Dict with keys: 'find', 'replace', 'prefix', 'suffix'

    Returns:
        Tuple of (success_count, failed_views)
    """
    success_count = 0
    failed_views = []

    # Start a transaction
    t = DB.Transaction(doc, "Rename Views")
    t.Start()

    try:
        for view in views:
            try:
                original_name = view.Name
                new_name = original_name

                # Find & Replace
                find_text = rename_options.get('find')
                replace_text = rename_options.get('replace', '')
                if find_text:
                    new_name = new_name.replace(find_text, replace_text)

                # Add Prefix
                prefix = rename_options.get('prefix', '')
                if prefix:
                    new_name = prefix + new_name

                # Add Suffix
                suffix = rename_options.get('suffix', '')
                if suffix:
                    new_name = new_name + suffix

                # Only rename if the name actually changed
                if new_name != original_name:
                    try:
                        view.Name = new_name
                        logger.debug("✅ Renamed '{}' → '{}'".format(original_name, new_name))
                        success_count += 1
                    except Exception as e:
                        logger.warning("⚠️ Could not rename view '{}': {}".format(
                            original_name, str(e)))
                        failed_views.append(original_name)
                else:
                    logger.debug("ℹ️ No change for view '{}'".format(original_name))

            except Exception as e:
                logger.error("❌ Failed to rename view '{}': {}".format(view.Name, str(e)))
                failed_views.append(view.Name)

        # Commit transaction
        t.Commit()

    except Exception as e:
        # Rollback on error
        t.RollBack()
        logger.error("❌ Transaction failed: {}".format(str(e)))
        raise

    return success_count, failed_views


def duplicate_views(views, duplicate_option, rename_options=None):
    """
    Duplicate the provided views with the specified duplication option.
    Optionally rename using find/replace, prefix, and suffix.

    Args:
        views: List of View objects to duplicate
        duplicate_option: ViewDuplicateOption enum value
        rename_options: Dict with keys: 'find', 'replace', 'prefix', 'suffix' (optional)

    Returns:
        Tuple of (success_count, failed_views)
    """
    success_count = 0
    failed_views = []

    # Start a transaction
    t = DB.Transaction(doc, "Duplicate Views with Rename")
    t.Start()

    try:
        for view in views:
            try:
                # Check if view can be duplicated
                if not view.CanViewBeDuplicated(duplicate_option):
                    logger.warning("⚠️ View '{}' cannot be duplicated with selected option".format(view.Name))
                    failed_views.append(view.Name)
                    continue

                # Duplicate the view
                new_view_id = view.Duplicate(duplicate_option)
                new_view = doc.GetElement(new_view_id)

                # Get the actual name Revit assigned (usually "Original Name Copy X")
                duplicated_name = new_view.Name

                # Remove " Copy X" pattern (where X is any number) using regex
                pattern = r' Copy \d+$'
                new_name = re.sub(pattern, '', duplicated_name)

                # Apply renaming options if specified
                if rename_options:
                    # Find & Replace
                    find_text = rename_options.get('find')
                    replace_text = rename_options.get('replace', '')
                    if find_text:
                        new_name = new_name.replace(find_text, replace_text)

                    # Add Prefix
                    prefix = rename_options.get('prefix', '')
                    if prefix:
                        new_name = prefix + new_name

                    # Add Suffix
                    suffix = rename_options.get('suffix', '')
                    if suffix:
                        new_name = new_name + suffix

                    # If no transformations were applied, add a space to avoid duplicate name error
                    if not find_text and not prefix and not suffix:
                        new_name = new_name + " "

                    # Rename the view
                    try:
                        new_view.Name = new_name
                        logger.debug("✅ Renamed '{}' → '{}'".format(duplicated_name, new_name))
                    except Exception as e:
                        logger.warning("⚠️ Could not rename view '{}': {}".format(
                            duplicated_name, str(e)))

                success_count += 1
                logger.debug("✅ Duplicated view: {}".format(view.Name))

            except Exception as e:
                logger.error("❌ Failed to duplicate view '{}': {}".format(view.Name, str(e)))
                failed_views.append(view.Name)

        # Commit transaction
        t.Commit()

    except Exception as e:
        # Rollback on error
        t.RollBack()
        logger.error("❌ Transaction failed: {}".format(str(e)))
        raise

    return success_count, failed_views


def main():
    """Main execution function."""

    # Step 1: Get views (pre-selected or from dialog)
    views = get_selected_views()

    if not views:
        logger.info("ℹ️ No views pre-selected. Showing selection dialog...")
        views = prompt_view_selection()

    if not views:
        script.exit()

    logger.info("📋 Selected {} view(s)".format(len(views)))

    # Step 2: Get operation mode (Duplicate or Rename)
    operation_mode = get_operation_mode()

    if not operation_mode:
        script.exit()

    logger.info("🎯 Mode: {}".format(operation_mode))

    # Step 3: Handle based on mode
    if operation_mode == "rename":
        # RENAME MODE: Skip duplication, go directly to renaming
        rename_options = get_rename_options(views, is_duplicate_mode=False)

        if not rename_options:
            script.exit()

        logger.info("⚙️ Renaming views...")

        try:
            success_count, failed_views = rename_views(views, rename_options)

            # Log results
            if success_count > 0:
                logger.info("✅ Successfully renamed {} view(s)".format(success_count))

            if failed_views:
                logger.warning("⚠️ Failed to rename {} view(s)".format(len(failed_views)))
                for view_name in failed_views:
                    logger.warning("  - {}".format(view_name))

        except Exception as e:
            logger.error("❌ Rename failed: {}".format(str(e)))

    else:
        # DUPLICATE MODE: Get duplication option, then rename
        duplicate_option = get_duplication_option()

        if duplicate_option is None:
            script.exit()

        rename_options = get_rename_options(views, is_duplicate_mode=True)

        if not rename_options:
            script.exit()

        logger.info("⚙️ Duplicating and renaming views...")

        try:
            success_count, failed_views = duplicate_views(
                views,
                duplicate_option,
                rename_options
            )

            # Log results
            if success_count > 0:
                logger.info("✅ Successfully duplicated {} view(s)".format(success_count))

            if failed_views:
                logger.warning("⚠️ Failed to duplicate {} view(s)".format(len(failed_views)))
                for view_name in failed_views:
                    logger.warning("  - {}".format(view_name))

        except Exception as e:
            logger.error("❌ Duplication failed: {}".format(str(e)))


# Entry point
if __name__ == "__main__":
    main()