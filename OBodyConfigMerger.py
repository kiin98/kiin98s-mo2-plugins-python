import json
import os
import re
from collections import OrderedDict
import traceback
import textwrap

import mobase
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QComboBox, QDialog, QDialogButtonBox, QMessageBox
from mobase.widgets import TaskDialog

PLUGIN_PATTERN = r"""^(?!.*(PRN|AUX|NUL|CO(N|M[0-9¹²³])|LPT[0-9¹²³]|[<>:"/\|?*]))(?=\S)(?=.+\.es[plm]$).*"""
FORM_ID_PATTERN = r'(?i)\b(?:[0-9a-f]{1,8})\b'
PLUGIN_PATTERN_2 = r'^(.+)(\.(?i:esp|esm|esl))$'


class SelectDestinationDialog(QDialog):
    def __tr(self, text: str) -> str:
        return QApplication.translate("SelectDestinationDialog", text)

    def __init__(self, active_mods, callback, parent):
        super().__init__(parent)
        self.active_mods = active_mods
        self.callback = callback
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle(self.__tr("Select Destination"))

        layout = QVBoxLayout()

        self.combo_box = QComboBox()
        self.combo_box.addItem(
            self.__tr("<Overwrite Directory>"), ("overwrite", None)
        )
        self.combo_box.addItem(
            self.__tr("<Create new mod: OBody Config Overwrite>"),
            ("create", None),
        )
        for mod in self.active_mods:
            self.combo_box.addItem(mod, ("mod", mod))
        layout.addWidget(self.combo_box)

        self.buttonBox = QDialogButtonBox()
        self.buttonBox.setStandardButtons(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        layout.addWidget(self.buttonBox)

        self.setLayout(layout)

    def accept(self):
        self.callback(self.combo_box.currentData())
        super().accept()


class OBodyConfigMerger(mobase.IPluginTool):
    _organizer: mobase.IOrganizer

    def __tr(self, text: str) -> str:
        return QApplication.translate("OBodyConfigMerger", text)

    def __init__(self):
        super().__init__()
        self._parentWidget = None
        self.details = []
        self.new_mod_name = "OBody Config Overwrite"

    def init(self, organizer: mobase.IOrganizer) -> bool:
        self._organizer = organizer
        self._organizer.onUserInterfaceInitialized(self._ouiiCallback)
        return True

    def name(self):
        return "OBodyConfigMerger"

    def author(self):
        return "kiin98"

    def description(self):
        return self.__tr("A plugin to find and combine OBody configs within all active mods.")

    def version(self):
        return mobase.VersionInfo(1, 3, 5, mobase.ReleaseType.BETA)

    def settings(self):
        return []

    def icon(self):
        return QIcon()

    def displayName(self):
        return "OBodyConfigMerger"

    def tooltip(self):
        return self.__tr("A plugin to find and combine OBody configs within all active mods.")

    def display(self):
        active_mods = self.list_active_mods()

        def on_destination_selected(selected_option):
            select_mod_dialog.close()
            folder_name = os.path.join("SKSE", "Plugins")
            filename_to_find = "OBody_presetDistributionConfig.json"

            selected_mod_name = None
            destination, mod_name = selected_option
            if destination == "overwrite":
                output_path = os.path.join(self._organizer.overwritePath(), "SKSE", "Plugins")
            elif destination == "create":
                if self.new_mod_name not in self._organizer.modList().allModsByProfilePriority():
                    guessed_data = mobase.GuessedString(self.new_mod_name)
                    new_mod = self._organizer.createMod(guessed_data)
                output_path = os.path.join(self._organizer.modsPath(), self.new_mod_name, "SKSE", "Plugins")
                selected_mod_name = self.new_mod_name
            elif destination == "mod":
                output_path = os.path.join(self._organizer.modsPath(), mod_name, "SKSE", "Plugins")
                selected_mod_name = mod_name
            else:
                raise ValueError(f"Unknown destination: {destination}")

            combined_data = self.find_and_combine_json_files(folder_name, filename_to_find, selected_mod_name)
            if combined_data is not None:
                output_file = os.path.join(output_path, filename_to_find)
                os.makedirs(output_path, exist_ok=True)

                self.save_combined_json(combined_data, output_file)
                self.log("\n\n")
                self.log(self.__tr("Combined JSON data saved to:\n'{path}'").format(path=output_file))
                self.show_popup_done()
                self._organizer.refresh()
            self.details = []

        select_mod_dialog = SelectDestinationDialog(active_mods, on_destination_selected, self._parentWidget)
        select_mod_dialog.show()

    def log(self, msg):
        print("OBodyConfigMerger::log:", msg)
        self.details.append(msg)

    def show_popup_done(self):
        dialog = TaskDialog(
            title=self.__tr("OBodyConfigMerger Finished"),
            main=self.__tr("Successfully merged all configs!"),
        )
        dialog.setContent(self.details[-1])
        dialog.setDetails("\n".join(self.details))
        dialog.exec()

    def show_error_dialog(self, exc, filepath, modname):
        stacktrace = traceback.format_exc()
        next_steps = self.__tr(
            "{bullet} Make sure the file is a valid JSON file.\n"
            "{bullet} Validate it using an online JSON validator:\n"
            "  https://jsonlint.com/"
        ).format(bullet="•")
        dialog = TaskDialog(
            title=self.__tr("Plugin Error"),
            main=self.__tr("Failed to load JSON file"),
            icon=QMessageBox.Icon.Critical,
        )
        dialog.setContent(
            self.__tr(
                "<pre>Mod:\n{mod}\n\nFile:\n{file}\n\nError:\n{error}</pre>"
            ).format(mod=modname, file=textwrap.fill(filepath, width=80), error=textwrap.fill(str(exc), width=80))
        )
        dialog.setDetails(
            self.__tr(
                "Suggested next steps:\n{steps}\n\nStack trace:\n{trace}"
            ).format(steps=next_steps, trace=stacktrace)
        )
        dialog.exec()

    def _ouiiCallback(self, main_window: "QMainWindow"):
        self._parentWidget = main_window

    def list_active_mods(self):
        modlist = self._organizer.modList()
        active_mods = [mod for mod in modlist.allModsByProfilePriority() if modlist.state(mod) & mobase.ModState.ACTIVE]
        return active_mods

    def find_and_combine_json_files(self, folder_name, filename, selected_mod_name):
        active_mods = self.list_active_mods()
        combined_data = OrderedDict()
        for mod in active_mods:
            if mod == selected_mod_name:
                continue
            folder_path = os.path.join(self._organizer.modsPath(), mod, folder_name)
            file_path = os.path.join(folder_path, filename)
            if os.path.exists(file_path):
                self.log(self.__tr("\n\nOBody config found in: {path}").format(path=file_path))
                try:
                    with open(file_path, 'r', encoding='utf-8-sig') as file:
                        json_data = json.load(file, object_pairs_hook=OrderedDict)
                        self.log(self.__tr("Merging {mod}...").format(mod=mod))
                        self.merge_dicts(combined_data, json_data)
                except Exception as e:
                    self.show_error_dialog(e, file_path, mod)
                    return None
        return combined_data

    def clean_value_list(self, value_list, key):
        new_value_list = []
        for item in value_list:
            item = item.strip()
            if item == "":
                self.log(self.__tr("    Removed Empty String in: {key}").format(key=key))
                continue
            if key in ["blacklistedNpcsPluginFemale", "blacklistedNpcsPluginMale",
                       "blacklistedOutfitsFromORefitPlugin"]:
                if not re.fullmatch(PLUGIN_PATTERN, item):
                    self.log(self.__tr(
                        "    Removed Invalid Plugin Name in {key}: {item}"
                    ).format(key=key, item=item))
                    continue
            elif re.fullmatch(FORM_ID_PATTERN, item):
                item = self.fix_form_id(item)
            new_value_list.append(item)
        return new_value_list

    def fix_form_id(self, hex_string):
        match = re.fullmatch(FORM_ID_PATTERN, hex_string)
        new_key = match.group(0).zfill(8)
        new_key = new_key.upper()
        if new_key != hex_string:
            self.log(self.__tr("    Renamed FormID {old} to {new}").format(old=hex_string, new=new_key))
        return new_key

    def clean_dict(self, d):
        cleaned_dict = OrderedDict()
        for key, value in d.items():
            new_key = key
            if isinstance(key, str):
                new_key = new_key.strip()
                if new_key == "":
                    continue
                if key == "blacklistedRaces":
                    self.log(self.__tr(
                        "   Deprecated key: {key}, replaced with blacklistedRacesFemale, blacklistedRacesMale",
                    ).format(key=key))
                    new_key = "blacklistedRacesFemale"
                    cleaned_dict["blacklistedRacesMale"] = self.clean_value_list(value, "blacklistedRacesMale")
                elif re.fullmatch(PLUGIN_PATTERN_2, key):
                    match = re.fullmatch(PLUGIN_PATTERN_2, key)
                    name = match.group(1)
                    ending = match.group(2)
                    new_key = f"{name}{ending.lower()}"
                    if new_key != key:
                        self.log(self.__tr("Setting {old} to {new}").format(old=key, new=new_key))
                elif re.fullmatch(FORM_ID_PATTERN, key):
                   new_key = self.fix_form_id(key)

            if isinstance(value, dict):
                cleaned_dict[new_key] = self.clean_dict(value)
            elif isinstance(value, list):
                cleaned_dict[new_key] = self.clean_value_list(value, new_key)
            else:
                cleaned_dict[new_key] = value

        return cleaned_dict

    def merge_dicts(self, dict1, dict2):
        dict2 = self.clean_dict(dict2)

        for key, value in dict2.items():
            if key in dict1:
                if isinstance(dict1[key], OrderedDict) and isinstance(value, OrderedDict):
                    self.log(self.__tr("Merging nested dictionary for key: {key}").format(key=key))
                    self.merge_dicts(dict1[key], value)
                elif isinstance(dict1[key], list) and isinstance(value, list):
                    self.log(self.__tr("    Extending list for key: {key}").format(key=key))
                    combined_list = dict1[key] + value
                    dict1[key] = list(OrderedDict.fromkeys(combined_list))
                else:
                    self.log(self.__tr("Overwriting {key}: {old} with {new}").format(
                        key=key, old=dict1[key], new=dict2[key]
                    ))
                    dict1[key] = value
            else:
                dict1[key] = value

    @staticmethod
    def save_combined_json(combined_data, output_file):
        with open(output_file, 'w', encoding='utf-8') as file:
            json.dump(combined_data, file, ensure_ascii=False, indent=4)


def createPlugin():
    return OBodyConfigMerger()
