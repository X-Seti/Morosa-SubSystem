#this belongs in apps/gui/disc_settings.py - Version: 1
# X-Seti - December 23 2026 - Morosa - Dialog for a disc's or a folder's machine settings.

"""
Morosa disc settings dialog - Machine (CD32 / CDTV), Profile and Fast RAM for one game or for a
whole folder, each with Automatic. Saved with disc_rules into the folder's .morosa.json.
"""

##Methods list -
# DiscSettings
# DiscSettings.rule
# ask

import os

from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QVBoxLayout


class DiscSettings(QDialog):
    """Settings for path: for its title, or (folder=True) for the folder it is in, or path itself
    when it is a folder."""

    def __init__(self, path: str, folder: bool = False, parent=None):  #vers 1
        super().__init__(parent)
        from apps.methods import config, disc_rules
        self.path = os.path.abspath(path)
        self.is_folder = folder or os.path.isdir(self.path)
        self.folder = self.path if os.path.isdir(self.path) else os.path.dirname(self.path)
        self.title = "" if self.is_folder else disc_rules.title_of(self.path)
        meta = disc_rules.read_folder(self.folder)
        current = (meta.get("folder") if self.is_folder else meta.get("titles", {}).get(self.title)) or {}
        self.setWindowTitle("Morosa - " + ("folder settings" if self.is_folder else "game settings"))
        lay = QVBoxLayout(self)
        what = f"Every disc in {os.path.basename(self.folder)} and the folders inside it" if self.is_folder \
            else f"Every copy of “{self.title}” in {os.path.basename(self.folder)}"
        lay.addWidget(QLabel(what))
        form = QFormLayout()
        self.machine = QComboBox()
        self.machine.addItems(["Automatic (by name and folder)", "CD32", "CDTV"])
        self.machine.setCurrentIndex(("", "CD32", "CDTV").index(current.get("machine", "")))
        self.profile = QComboBox()
        self.profiles = [""] + list(config.profiles())
        self.profile.addItems(["Automatic (a saved one of that machine, or the ROMs found)"] + self.profiles[1:])
        if current.get("profile") in self.profiles:
            self.profile.setCurrentIndex(self.profiles.index(current["profile"]))
        self.fast = QComboBox()
        self.fast.addItems(["Automatic (only for floppy games put on CD)", "On (SX-32, 8 MB)", "Off (stock machine)"])
        self.fast.setCurrentIndex(("auto", "on", "off").index(current.get("fast", "auto")))
        form.addRow("Machine", self.machine)
        form.addRow("Profile", self.profile)
        form.addRow("Fast RAM", self.fast)
        lay.addLayout(form)
        if not self.is_folder:
            effective = disc_rules.lookup(self.path)
            if effective["from"] and effective["from"] != [self.title]:
                lay.addWidget(QLabel("Folder settings in use: " + disc_rules.describe(effective)))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def rule(self) -> dict:  #vers 1
        return {"machine": ("", "CD32", "CDTV")[self.machine.currentIndex()],
                "profile": self.profiles[self.profile.currentIndex()],
                "fast": ("auto", "on", "off")[self.fast.currentIndex()]}


def ask(path: str, folder: bool = False) -> str:  #vers 1
    """Show the dialog and save; returns a line saying what was saved, '' when cancelled."""
    import sys
    from PyQt6.QtWidgets import QApplication
    from apps.methods import disc_rules
    app = QApplication.instance() or QApplication(sys.argv[:1])
    dlg = DiscSettings(path, folder)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return ""
    rule = dlg.rule()
    where = disc_rules.save(dlg.folder, rule, dlg.title)
    who = dlg.title or os.path.basename(dlg.folder)
    return f"{who}: {disc_rules.describe(rule)} (saved in {where})"
