import json
import weakref

from PySide6.QtCore import QEvent, QLibraryInfo, QLocale, QObject, QTimer, QTranslator, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit, QMenu,
    QPlainTextEdit, QTabWidget, QTextEdit, QToolBar, QWidget,
)

from core.preferences import ROOT, preference


_catalog = {}


def tr(source):
    if source in _catalog:
        return _catalog[source]
    return "\n".join("\t".join(_catalog.get(part, part) for part in line.split("\t"))
                     for line in source.split("\n"))


def display_text(widget, source, **values):
    widget.setProperty("localizedTextTemplate", source)
    widget.setProperty("localizedTextValues", values)
    widget.setText(tr(source).format(**values))


def set_source_text(widget, source):
    widget.setProperty("localizedTextTemplate", None)
    widget.setText(source)


def display_item(combo, index, source, **values):
    combo.setProperty(f"localeItem{index}", [source, values])
    combo.setItemText(index, tr(source).format(**values))


def current_language():
    choice = preference("language")
    if choice == "system":
        choice = QLocale.system().name().split("_")[0].lower()
    return choice if choice in ("en", "ru", "fr") else "en"


class Localization(QObject):
    language_changed = Signal()

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.pending = weakref.WeakSet()
        self.translating = False
        self.language = None
        self.qtbase = QTranslator(self)
        self.timer = QTimer(self, singleShot=True, interval=24)
        self.timer.timeout.connect(self.flush)
        app.installEventFilter(self)
        self.apply()

    def apply(self):
        language = current_language()
        if language == self.language:
            return
        self.language = language
        self.timer.stop()
        self.pending.clear()
        self.translating = True
        try:
            self.load_language(language)
        finally:
            self.translating = False
        self.language_changed.emit()

    def load_language(self, language):
        path = ROOT / "locales" / f"{language}.json"
        _catalog.clear()
        if path.is_file():
            _catalog.update(json.loads(path.read_text(encoding="utf-8")))
        QLocale.setDefault(QLocale(language))
        self.app.removeTranslator(self.qtbase)
        if _catalog:
            for directory in (
                ROOT / "locales", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
            ):
                if self.qtbase.load(f"qtbase_{language}", str(directory)):
                    self.app.installTranslator(self.qtbase)
                    break
        for root in self.app.topLevelWidgets():
            self.translate_tree(root)

    def eventFilter(self, obj, event):
        if _catalog and not self.translating and event.type() in (
            QEvent.Type.Show, QEvent.Type.LayoutRequest, QEvent.Type.ActionChanged
        ):
            if isinstance(obj, QWidget):
                self.pending.add(obj)
                if not self.timer.isActive():
                    self.timer.start()
        return False

    def flush(self):
        pending = set(self.pending)
        self.pending.clear()
        self.translating = True
        try:
            for root in pending:
                parent = root.parentWidget()
                while parent is not None and parent not in pending:
                    parent = parent.parentWidget()
                if parent is None:
                    self.translate_tree(root)
        finally:
            self.translating = False

    def field(self, obj, key, get, set_value):
        value = get()
        if not value:
            return
        raw_key = "_moonshot_locale_" + str(key)
        original, last = obj.property(raw_key) or ("", "")
        if value != last:
            original = value
        translated = tr(original)
        if original != translated or original != value:
            obj.setProperty(raw_key, [original, translated])
        if value != translated:
            set_value(translated)

    def translate_tree(self, root):
        for obj in [root, *root.findChildren(QWidget), *root.findChildren(QAction)]:
            if obj.property("literalText"):
                continue
            if isinstance(obj, (QLabel, QAbstractButton, QAction)):
                template = obj.property("localizedTextTemplate")
                if template:
                    value = tr(template).format(**obj.property("localizedTextValues"))
                    if value != obj.text():
                        obj.setText(value)
                else:
                    self.field(obj, "text", obj.text, obj.setText)
            if isinstance(obj, (QGroupBox, QMenu)):
                self.field(obj, "title", obj.title, obj.setTitle)
            if isinstance(obj, QWidget):
                self.field(obj, "tip", obj.toolTip, obj.setToolTip)
                self.field(obj, "accessible", obj.accessibleName, obj.setAccessibleName)
                if (obj.isWindow() or isinstance(obj, QToolBar)) and not obj.property("literalWindowTitle"):
                    self.field(obj, "window", obj.windowTitle, obj.setWindowTitle)
            if isinstance(obj, (QLineEdit, QPlainTextEdit, QTextEdit)):
                self.field(obj, "placeholder", obj.placeholderText, obj.setPlaceholderText)
            if isinstance(obj, QComboBox) and not obj.property("literalItems"):
                count = obj.property("localizedItemCount")
                for index in range(obj.count() if count is None else min(count, obj.count())):
                    template = obj.property(f"localeItem{index}")
                    if template:
                        source, values = template
                        label = tr(source).format(**values)
                        if label != obj.itemText(index):
                            obj.setItemText(index, label)
                    else:
                        self.field(obj, ("combo", index), lambda i=index: obj.itemText(i),
                                   lambda value, i=index: obj.setItemText(i, value))
            if isinstance(obj, QTabWidget):
                for index in range(obj.count()):
                    self.field(obj, ("tab", index), lambda i=index: obj.tabText(i),
                               lambda value, i=index: obj.setTabText(i, value))
