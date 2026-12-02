import re
import weakref

from PySide6.QtCore import QEvent, QEasingCurve, QObject, QPropertyAnimation, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPalette
from PySide6.QtWidgets import QCheckBox, QFrame, QGraphicsOpacityEffect, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from core.preferences import preference
from ui.theme import STYLE


THEMES = {
    "Midnight Purple": ("#A78BFA", "#0D1018", "#171C29"),
    "Ocean Blue": ("#38BDF8", "#091421", "#102235"),
    "Emerald": ("#34D399", "#091813", "#132820"),
    "Crimson": ("#FB7185", "#1C111A", "#2B1A26"),
    "Sunset": ("#FB923C", "#1C1410", "#2D2019"),
    "Rose": ("#F472B6", "#1B111B", "#2B1B2A"),
    "Arctic": ("#2563AB", "#EDF4FA", "#FFFFFF"),
    "AMOLED": ("#A78BFA", "#000000", "#0F1014"),
    "Graphite": ("#B6BCC9", "#151719", "#24262A"),
    "Royal Gold": ("#EAB308", "#171409", "#272112"),
}

BASE = {
    "background": "#0D1018",
    "sidebar": "#131722",
    "surface": "#171C29",
    "stroke": "#262D3D",
    "text": "#F1F4FC",
    "muted": "#98A3B9",
    "accent": "#A78BFA",
    "accent_text": "#C4B5FD",
    "soft": "#29233F",
    "hover": "#393054",
    "pressed": "#4B3B70",
    "disabled": "#687186",
}

ALIASES = {
    "background": "080B12 101018 161322 171225",
    "surface": "161A24 1C202C 202532 202534 222737 292F40",
    "stroke": "353B4C 42485D 303747 42495C 393F50 3D4458",
    "muted": "B9C2D3 AAB4C8 C5CDDB C4CDDF D7DDEC 798298",
    "accent": "8B6CE0",
    "accent_text": "E5DCFF D8CCFF",
    "soft": "232039 3B3155 39354A 353044",
    "hover": "67529C 51466F 42405C",
    "disabled": "626B80 535D72",
}

CONTROLS = """
QLineEdit, QComboBox, QSpinBox, QKeySequenceEdit, QListWidget {
    background: #171C29; border: 1px solid #262D3D; border-radius: 8px; padding: 6px 9px;
    selection-background-color: #393054; selection-color: #F1F4FC;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QKeySequenceEdit:focus, QPushButton:focus {
    border: 1px solid #A78BFA;
}
QComboBox QAbstractItemView {
    background: #171C29; border: 1px solid #262D3D; padding: 3px;
    selection-background-color: #393054; selection-color: #F1F4FC;
}
QSlider::groove:horizontal { height: 5px; background: #262D3D; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #4B3B70; border-radius: 2px; }
QSlider::handle:horizontal { width: 13px; margin: -4px 0; border-radius: 6px; background: #A78BFA; }
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus { background: #C4B5FD; }
QMenu { background: #171C29; border: 1px solid #67529C; padding: 6px; }
QMenu::item { padding: 7px 24px 7px 22px; border-radius: 6px; }
QMenu::item:disabled { color: #687186; }
QMenu::separator { height: 1px; background: #262D3D; margin: 4px 8px; }
QMenu::item:selected:enabled, QListWidget::item:selected { background: #393054; }
QListWidget::item { border-radius: 8px; padding: 4px; }
QListWidget::item:hover { background: #29233F; }
QLabel#swatch { padding: 6px; border-radius: 6px; }
"""

_colors = {}
_animations_enabled = True
_pattern = re.compile(r"#[\da-fA-F]{6}\b")


def blend(a, b, weight):
    a, b = QColor(a), QColor(b)
    return QColor.fromRgbF(
        *(a.getRgbF()[i] * (1 - weight) + b.getRgbF()[i] * weight for i in range(3))
    ).name()


def ui_color(value):
    return _colors.get(value.upper(), value)


def recolor(css):
    return _pattern.sub(lambda match: ui_color(match.group()), css)


class Presentation(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.styles = weakref.WeakKeyDictionary()
        self.updating = False
        self.set_animations(preference("appearance/animations"))
        app.installEventFilter(self)
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda _: self.apply())
        self.apply()

    def set_animations(self, enabled):
        global _animations_enabled
        _animations_enabled = enabled

    def apply(self):
        name = preference("appearance/theme")
        accent, bg, surface = THEMES.get(name, THEMES["Midnight Purple"])
        custom = QColor(preference("appearance/accent"))
        if custom.isValid():
            accent = custom.name()
        mode = preference("appearance/mode")
        light = (mode == "light" or mode == "theme" and name == "Arctic" or
                 mode == "system" and QGuiApplication.styleHints().colorScheme().name == "Light")
        if light:
            bg, surface = "#EDF4FA", "#FFFFFF"
        elif name == "Arctic":
            bg, surface = "#101925", "#182637"
        text = "#17263A" if light else "#F1F4FC"
        colors = {
            "background": bg, "surface": surface, "sidebar": blend(bg, surface, .55),
            "stroke": blend(surface, text, .18), "text": text,
            "muted": blend(surface, text, .64), "disabled": blend(surface, text, .48),
            "accent": blend(accent, text, .39) if light else accent,
            "accent_text": blend(accent, text, .65),
            "soft": blend(surface, accent, .14), "hover": blend(surface, accent, .24),
            "pressed": blend(surface, accent, .34),
        }
        if getattr(self, "current_colors", None) == colors:
            return
        self.current_colors = colors
        _colors.clear()
        _colors.update({BASE[key]: value for key, value in colors.items()})
        _colors.update({"#" + code: colors[key] for key, values in ALIASES.items() for code in values.split()})
        palette = QPalette()
        for role, key in (
            (QPalette.ColorRole.Window, "background"), (QPalette.ColorRole.Base, "surface"),
            (QPalette.ColorRole.AlternateBase, "sidebar"), (QPalette.ColorRole.WindowText, "text"),
            (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.Button, "soft"),
            (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Highlight, "hover"),
            (QPalette.ColorRole.HighlightedText, "text"), (QPalette.ColorRole.ToolTipBase, "surface"),
            (QPalette.ColorRole.ToolTipText, "text"), (QPalette.ColorRole.PlaceholderText, "muted"),
        ):
            palette.setColor(role, QColor(colors[key]))
        for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["disabled"]))
        self.updating = True
        try:
            self.app.setPalette(palette)
            self.app.setStyleSheet(recolor(STYLE + CONTROLS))
            for widget, (source, _) in list(self.styles.items()):
                self.apply_style(widget, source)
            for widget in self.app.allWidgets():
                refresh_icon = getattr(widget, "_refresh_theme_icon", None)
                if refresh_icon:
                    refresh_icon()
        finally:
            self.updating = False

    def apply_style(self, widget, source):
        if widget.property("literalColors"):
            return
        css = recolor(source)
        self.styles[widget] = (source, css)
        if widget.styleSheet() != css:
            widget.setStyleSheet(css)

    def eventFilter(self, widget, event):
        if (not self.updating and isinstance(widget, QWidget)
                and event.type() in (QEvent.Type.StyleChange, QEvent.Type.Polish)):
            text = widget.styleSheet()
            old = self.styles.get(widget)
            if text and (old is None or text != old[1]):
                self.updating = True
                try:
                    self.apply_style(widget, text)
                finally:
                    self.updating = False
            elif not text and old is not None:
                self.styles.pop(widget, None)
        if event.type() == QEvent.Type.Show and isinstance(widget, QWidget):
            if isinstance(widget, QMenu):
                QTimer.singleShot(0, widget, lambda: fade_window(widget))
            elif widget.property("animatedPanel"):
                QTimer.singleShot(0, widget, lambda: fade_in(widget))
        return False


class NavigationButton(QPushButton):
    def __init__(self, title):
        super().__init__(title)
        self.setObjectName("navigation")
        self.intensity = 0.0
        self.transition = QVariantAnimation(self)
        self.transition.setDuration(150)
        self.transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.transition.valueChanged.connect(self.update_intensity)
        self.toggled.connect(lambda _: self.animate())
        self.pressed.connect(self.animate)
        self.released.connect(self.animate)

    def update_intensity(self, value):
        self.intensity = value
        self.update()

    def animate(self, hover=None):
        self.transition.stop()
        hovered = self.underMouse() if hover is None else hover
        target = 1.0 if self.isDown() else .72 if self.isChecked() else .43 if hovered else 0.0
        if _animations_enabled:
            self.transition.setStartValue(self.intensity)
            self.transition.setEndValue(target)
            self.transition.start()
        else:
            self.update_intensity(target)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.animate(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.animate(False)

    def paintEvent(self, event):
        color = QColor(ui_color(BASE["accent"]))
        color.setAlphaF(self.intensity * .24)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        painter.end()
        super().paintEvent(event)


class ToggleSwitch(QCheckBox):
    def __init__(self):
        super().__init__()
        self.setFixedSize(46, 26)
        self.position = 0.0
        self.transition = QVariantAnimation(self, duration=150)
        self.transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.transition.valueChanged.connect(self.update_position)
        self.toggled.connect(self.move_handle)

    def update_position(self, value):
        self.position = value
        self.update()

    def move_handle(self, checked):
        target = float(checked)
        self.transition.stop()
        if self.isVisible() and _animations_enabled:
            self.transition.setStartValue(self.position)
            self.transition.setEndValue(target)
            self.transition.start()
        else:
            self.update_position(target)

    def hitButton(self, position):
        return self.rect().contains(position)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        position = self.position if self.transition.state() == QVariantAnimation.State.Running else float(self.isChecked())
        track = QColor(blend(ui_color(BASE["stroke"]), ui_color(BASE["accent"]), position))
        painter.setOpacity(1 if self.isEnabled() else .5)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QColor(ui_color(BASE["accent"])))
            painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 13, 13)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(self.rect().adjusted(3, 3, -3, -3), 10, 10)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(round(6 + position * 19), 6, 14, 14)


class Toast(QFrame):
    def __init__(self, owner):
        super().__init__(owner)
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMaximumWidth(375)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 11, 15, 11)
        self.title = QLabel()
        self.title.setObjectName("cardTitle")
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.title)
        layout.addWidget(self.message)
        self.timeout = QTimer(self, interval=2600, singleShot=True)
        self.timeout.timeout.connect(self.hide)
        owner.installEventFilter(self)
        self.hide()

    def show_notice(self, title, message):
        self.title.setText(title)
        self.message.setText(message)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        fade_in(self)
        self.timeout.start()

    def reposition(self):
        self.move(max(8, self.parentWidget().width() - self.width() - 18), 60)

    def eventFilter(self, obj, event):
        if self.isVisible() and event.type() == QEvent.Type.Resize:
            self.reposition()
        return False


def tool_header(layout):
    frame = QFrame()
    frame.setObjectName("toolHeader")
    layout.setContentsMargins(14, 11, 14, 11)
    frame.setLayout(layout)
    return frame


def fade_in(widget, duration=160):
    if not _animations_enabled or widget.graphicsEffect() is not None:
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(.68)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def finish():
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)
        animation.deleteLater()

    animation.finished.connect(finish)
    animation.start()


def fade_out(widget, complete, duration=140):
    if not _animations_enabled or not widget.isVisible() or widget.graphicsEffect() is not None:
        widget.hide()
        complete()
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    animation = QPropertyAnimation(effect, b"opacity", widget, duration=duration)
    animation.setStartValue(1.0)
    animation.setEndValue(0.0)
    animation.setEasingCurve(QEasingCurve.Type.InCubic)

    def finish():
        widget.hide()
        widget.setGraphicsEffect(None)
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        animation.deleteLater()
        complete()

    animation.finished.connect(finish)
    animation.start()


def fade_window(widget):
    if not _animations_enabled or not widget.isVisible() or widget.windowOpacity() < 1:
        return
    animation = QPropertyAnimation(widget, b"windowOpacity", widget)
    animation.setDuration(135)
    animation.setStartValue(.78)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    animation.finished.connect(animation.deleteLater)
    animation.start()
