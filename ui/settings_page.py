import sys

import PySide6
from PySide6.QtCore import QSignalBlocker, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from core.preferences import DEFAULTS, DEFAULT_HOTKEYS, ROOT, VERSION, preference, settings
from ui.icons import make_icon, set_button_icon
from ui.localization import tr
from ui.presentation import THEMES, ToggleSwitch
from ui.system_tray import autostart_enabled, set_autostart


class SettingsPage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.store = settings()
        self.hotkeys = {}
        self.categories = {}
        self.toggles = {}
        self.theme_timer = QTimer(self, interval=55, singleShot=True)
        self.theme_timer.timeout.connect(self.owner.presentation.apply)
        self.cleanup_timer = QTimer(self, interval=350, singleShot=True)
        self.cleanup_timer.timeout.connect(self.owner.prune_history)
        self.category = 0
        self.rebuild()

    def rebuild(self):
        layout = self.layout()
        if layout is None:
            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
        else:
            self.category = max(0, self.navigation.currentRow())
            while layout.count():
                item = layout.takeAt(0)
                item.widget().hide()
                item.widget().deleteLater()
        self.hotkeys.clear()
        self.toggles.clear()
        title = QLabel("Settings")
        title.setObjectName("heading")
        layout.addWidget(title)
        body = QWidget()
        row = QHBoxLayout(body)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)
        self.navigation = QListWidget()
        self.navigation.setObjectName("settingsNavigation")
        self.navigation.setFixedWidth(166)
        self.stack = QStackedWidget()
        row.addWidget(self.navigation)
        row.addWidget(self.stack, 1)
        layout.addWidget(body, 1)
        self.categories.clear()
        self.pending_forms = {}
        for title, icon, populate in (
            ("General", "sliders", self.general), ("Appearance", "palette", self.appearance),
            ("Language", "globe", self.language), ("Capture", "camera", self.capture),
            ("Recording", "video", self.recording), ("Hotkeys", "keyboard", self.shortcuts),
            ("Storage", "folder", self.storage), ("Privacy", "lock", self.privacy),
            ("About", "info", self.about),
        ):
            self.categories[self.stack.count()] = title
            self.navigation.addItem(QListWidgetItem(make_icon(icon), tr(title)))
            panel = QFrame()
            panel.setObjectName("settingsPanel")
            form = QFormLayout(panel)
            form.setContentsMargins(16, 8, 12, 18)
            form.setVerticalSpacing(14)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
            section = QLabel(title)
            section.setObjectName("settingsCategory")
            form.addRow(section)
            self.pending_forms[self.stack.count()] = (form, populate)
            scroll = QScrollArea()
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidgetResizable(True)
            scroll.setWidget(panel)
            self.stack.addWidget(scroll)
        self.navigation.currentRowChanged.connect(self.navigate)
        self.navigation.setCurrentRow(self.category)

    def retranslate(self):
        for index, title in self.categories.items():
            self.navigation.item(index).setText(tr(title))

    def navigate(self, index):
        if index >= 0:
            pending = self.pending_forms.pop(index, None)
            if pending is not None:
                form, populate = pending
                populate(form)
            self.stack.setCurrentIndex(index)

    def update_value(self, key, value):
        self.store.setValue(key, value)
        for field in self.toggles.get(key, ()):
            if field.isChecked() != value:
                with QSignalBlocker(field):
                    field.setChecked(value)
        if key == "appearance/animations":
            self.owner.presentation.set_animations(value)
        elif key.startswith("appearance/"):
            self.theme_timer.start()
        elif key == "language":
            self.owner.localization.apply()
            self.retranslate()
        elif key.startswith("recording/") and self.owner._recorder is not None:
            self.owner._recorder.apply_preferences()

    def toggle(self, form, title, key, update=None):
        field = ToggleSwitch()
        field.setAccessibleName(title)
        field.setChecked(preference(key))
        self.toggles.setdefault(key, []).append(field)
        field.toggled.connect(update or (lambda value: self.update_value(key, value)))
        form.addRow(title, field)
        return field

    def choose(self, form, title, key, items):
        field = QComboBox()
        for label, value in items:
            field.addItem(label, value)
        field.setCurrentIndex(max(0, field.findData(preference(key))))
        field.currentIndexChanged.connect(lambda _: self.update_value(key, field.currentData()))
        form.addRow(title, field)

    def number(self, form, title, key, maximum, suffix):
        field = QSpinBox()
        field.setRange(0, maximum)
        field.setSuffix(suffix)
        field.setSpecialValueText(tr("Unlimited"))
        field.setValue(preference(key))
        field.editingFinished.connect(lambda: self.store_limit(key, field.value()))
        form.addRow(title, field)

    def folder(self, form, title, key):
        row = QHBoxLayout()
        line = QLineEdit(preference(key), placeholderText="System folder")
        line.setReadOnly(True)
        row.addWidget(line, 1)
        pick = self.button("Browse", "folder", lambda: self.choose_folder(key, line))
        reset = self.button("Use default", "undo", lambda: self.reset_folder(key, line))
        row.addWidget(pick)
        row.addWidget(reset)
        form.addRow(title, row)

    def choose_folder(self, key, line):
        picked = QFileDialog.getExistingDirectory(self, tr("Choose a folder"), line.text())
        if picked:
            self.update_value(key, picked)
            line.setText(picked)

    def reset_folder(self, key, line):
        self.update_value(key, "")
        line.clear()

    def button(self, title, icon, callback):
        button = QPushButton(title)
        set_button_icon(button, icon)
        button.clicked.connect(callback)
        return button

    def general(self, form):
        startup = ToggleSwitch()
        startup.setAccessibleName("Start with Windows")
        startup.setChecked(autostart_enabled())
        startup.setEnabled(sys.platform == "win32")
        startup.toggled.connect(lambda enabled: self.startup(startup, enabled))
        form.addRow("Start with Windows", startup)
        self.toggle(form, "Start minimized to tray", "general/start_hidden")
        self.toggle(form, "Close to tray", "tray/close_to_tray", self.owner.toggle_close_to_tray)
        self.toggle(form, "Show notifications", "general/notifications")
        form.addRow(self.button("Restore default settings", "undo", self.restore_defaults))

    def startup(self, field, enabled):
        try:
            set_autostart(enabled)
        except OSError as error:
            with QSignalBlocker(field):
                field.setChecked(autostart_enabled())
            self.warning(str(error))

    def appearance(self, form):
        self.choose(form, "Color scheme", "appearance/mode", (
            ("Theme default", "theme"), ("Light", "light"), ("Dark", "dark"), ("System default", "system")))
        themes = QGridLayout()
        themes.setHorizontalSpacing(8)
        themes.setVerticalSpacing(8)
        for index, (name, (accent, background, surface)) in enumerate(THEMES.items()):
            card = QPushButton(name)
            card.setCheckable(True)
            card.setAutoExclusive(True)
            card.setChecked(name == preference("appearance/theme"))
            card.setProperty("literalColors", True)
            card.setMinimumHeight(52)
            card.setStyleSheet(
                f"QPushButton {{background:{background}; color:{'#17263A' if name == 'Arctic' else '#F1F4FC'};"
                f" border:1px solid {surface}; border-left:5px solid {accent}; padding:7px;}}"
                f"QPushButton:hover, QPushButton:checked, QPushButton:focus {{border:2px solid {accent};}}"
            )
            card.clicked.connect(lambda _, theme=name: self.select_theme(theme))
            themes.addWidget(card, index // 2, index % 2)
        form.addRow(themes)
        form.addRow("Accent color", self.button("Choose color", "palette", self.pick_accent))
        form.addRow(self.button("Use theme accent", "undo", lambda: self.update_value("appearance/accent", "")))
        self.toggle(form, "Interface animations", "appearance/animations")

    def select_theme(self, theme):
        self.store.setValue("appearance/accent", "")
        self.update_value("appearance/theme", theme)

    def pick_accent(self):
        current = preference("appearance/accent") or THEMES[preference("appearance/theme")][0]
        color = QColorDialog.getColor(QColor(current), self, tr("Accent color"),
                                      QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if color.isValid():
            self.update_value("appearance/accent", color.name())

    def language(self, form):
        self.choose(form, "Interface language", "language", (
            ("System default", "system"), ("English", "en"), ("Русский", "ru"), ("Français", "fr")))

    def capture(self, form):
        self.choose(form, "Image format", "capture/format", ((name, name) for name in ("PNG", "JPEG", "WebP")))
        self.toggle(form, "Copy screenshots to clipboard", "capture/copy")
        self.folder(form, "Screenshot folder", "capture/folder")

    def recording(self, form):
        self.choose(form, "Frame rate", "recording/fps", ((f"{fps} FPS", fps) for fps in (15, 30, 60)))
        self.choose(form, "Video quality", "recording/quality", (("Standard", 28), ("High", 23), ("Ultra", 18)))
        self.toggle(form, "Show mouse cursor", "recording/cursor")
        self.toggle(form, "Desktop sound", "recording/desktop_audio")
        self.choose(form, "Replay length", "recording/replay_seconds",
                    ((f"{seconds} s", seconds) for seconds in (15, 30, 60, 120, 300)))
        self.folder(form, "Recording folder", "recording/folder")

    def shortcuts(self, form):
        for key, title in (("region", "Capture region"), ("screen", "Fullscreen"),
                           ("repeat", "Repeat region"), ("window", "Active window"),
                           ("record", "Start or stop recording"), ("replay", "Save replay"),
                           ("buffer", "Start or stop replay buffer")):
            edit = QKeySequenceEdit(QKeySequence.fromString(self.owner.hotkey_values()[key]))
            edit.setMaximumSequenceLength(1)
            self.hotkeys[key] = edit
            form.addRow(title, edit)
        apply = self.button("Apply shortcuts", "check", self.apply_shortcuts)
        reset = self.button("Restore default shortcuts", "undo", self.default_shortcuts)
        form.addRow(apply, reset)
        apply.setEnabled(sys.platform == "win32")
        reset.setEnabled(sys.platform == "win32")

    def apply_shortcuts(self):
        choices = {key: edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
                   for key, edit in self.hotkeys.items()}
        self.save_shortcuts(choices)

    def default_shortcuts(self):
        failed = self.owner.restore_default_hotkeys()
        for key, value in DEFAULT_HOTKEYS.items():
            if key in self.hotkeys:
                self.hotkeys[key].setKeySequence(QKeySequence.fromString(value))
        if failed:
            self.warning(tr("Unavailable: {keys}").format(keys=", ".join(failed)))

    def save_shortcuts(self, choices):
        try:
            self.owner.update_hotkeys(choices)
        except ValueError as error:
            self.warning(str(error))
            return False
        return True

    def storage(self, form):
        self.toggle(form, "Keep capture history", "history/enabled")
        self.number(form, "Remove entries older than", "history/days", 3650, " d")
        self.number(form, "Local capture storage limit", "history/limit_mb", 65536, " MiB")
        info = QLabel("Automatic cleanup keeps favorites and preserves exported files.")
        info.setWordWrap(True)
        form.addRow(info)
        form.addRow(self.button("Open history", "history", lambda: self.owner.show_page("history")))
        form.addRow(self.button("Clear history", "trash", lambda: self.owner.show_page("history").act("clear")))

    def store_limit(self, key, value):
        if value == preference(key):
            return
        self.update_value(key, value)
        self.cleanup_timer.start()

    def privacy(self, form):
        description = QLabel("Captures, preferences, palettes and sticker collections are stored on this device.")
        description.setWordWrap(True)
        form.addRow(description)
        self.toggle(form, "Copy screenshots to clipboard", "capture/copy")
        self.toggle(form, "Keep capture history", "history/enabled")

    def about(self, form):
        form.addRow("MoonShot", QLabel(VERSION))
        form.addRow("PySide6", QLabel(PySide6.__version__))
        form.addRow("Python", QLabel(sys.version.split()[0]))
        description = QLabel("Screen capture, annotation and recording for Windows.")
        description.setWordWrap(True)
        form.addRow(description)
        form.addRow(self.button("Third-party licenses", "info", self.open_notices))

    def open_notices(self):
        packaged = ROOT / "licenses" / "THIRD_PARTY_NOTICES.md"
        notices = packaged if packaged.is_file() else ROOT / "THIRD_PARTY_NOTICES.md"
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(notices)))

    def warning(self, message):
        QMessageBox.warning(self, tr("Settings"), tr(message))

    def restore_defaults(self):
        if QMessageBox.question(
            self, tr("Restore default settings"),
            tr("Restore the default preferences? Captures, palettes and stickers are kept."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        if sys.platform == "win32":
            self.default_shortcuts()
            try:
                set_autostart(False)
            except OSError as error:
                self.warning(str(error))
        for key in DEFAULTS:
            self.store.remove(key)
        self.owner.toggle_close_to_tray(True)
        self.owner.presentation.set_animations(DEFAULTS["appearance/animations"])
        self.owner.presentation.apply()
        self.owner.localization.apply()
        if self.owner._recorder is not None:
            self.owner._recorder.apply_preferences()
        self.rebuild()
