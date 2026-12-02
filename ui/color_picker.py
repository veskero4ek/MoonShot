import json

from core.preferences import settings
from ui.localization import display_text, set_source_text, tr
from ui.presentation import tool_header, ui_color

from PySide6.QtCore import (
    Qt, QRect, QPoint, Signal
)

from PySide6.QtGui import (
    QColor, QPainter, QPen, QFont,
    QCursor, QGuiApplication
)

from PySide6.QtWidgets import (
    QApplication, QWidget, QDialog,
    QFrame, QLabel, QPushButton,
    QToolButton, QVBoxLayout,
    QHBoxLayout, QStyle
)



# ==========================================
# SHARED ICON SYSTEM
# ==========================================

def tool_icon(name, fallback="SP_FileIcon"):

    try:

        from ui import icons

        registry = getattr(
            icons, "ICONS", {}
        )

        renderer = getattr(
            icons, "make_icon", None
        )

        if callable(renderer) and name in registry:

            icon = renderer(name)

            if not icon.isNull():

                return icon

    except Exception:

        pass

    standard = getattr(
        QStyle.StandardPixmap,
        fallback
    )

    return QApplication.style().standardIcon(
        standard
    )


def make_button(
    text, icon, callback,
    fallback="SP_FileIcon"
):

    button = QPushButton(text)

    button.setIcon(
        tool_icon(icon, fallback)
    )

    button.setCursor(
        Qt.CursorShape.PointingHandCursor
    )

    button.clicked.connect(
        lambda checked=False: callback()
    )

    return button


def label(text, name=None):

    widget = QLabel(text)

    if name:

        widget.setObjectName(name)

    return widget


# ==========================================
# COLOR FORMATS
# ==========================================

def color_values(color):

    r, g, b, _ = color.getRgb()

    h, s, v, _ = color.getHsv()

    hh, ss, ll, _ = color.getHsl()

    h = max(0, h)
    hh = max(0, hh)

    return {
        "HEX": color.name().upper(),

        "RGB": (
            f"rgb({r}, {g}, {b})"
        ),

        "HSV": (
            f"hsv({h}°, "
            f"{round(s / 255 * 100)}%, "
            f"{round(v / 255 * 100)}%)"
        ),

        "HSL": (
            f"hsl({hh}, "
            f"{round(ss / 255 * 100)}%, "
            f"{round(ll / 255 * 100)}%)"
        )
    }


# ==========================================
# SCREEN PICKER OVERLAY
# ==========================================

class ColorPickerOverlay(QWidget):

    finished = Signal(object)

    def __init__(self, screenshot, screen):

        super().__init__(
            None,
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )

        self.image = screenshot.toImage()

        self.image.setDevicePixelRatio(1)

        self.done = False

        self.setAttribute(
            Qt.WidgetAttribute.WA_DeleteOnClose
        )

        self.setMouseTracking(True)

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self.setCursor(
            Qt.CursorShape.CrossCursor
        )

        self.winId()

        if self.windowHandle() is not None:

            self.windowHandle().setScreen(screen)

        self.setGeometry(
            screen.geometry()
        )

        self.point = (
            QCursor.pos()
            - screen.geometry().topLeft()
        )

    def pixel_position(self):

        x = int(
            self.point.x()
            * self.image.width()
            / max(1, self.width())
        )

        y = int(
            self.point.y()
            * self.image.height()
            / max(1, self.height())
        )

        return QPoint(
            max(
                0,
                min(self.image.width() - 1, x)
            ),
            max(
                0,
                min(self.image.height() - 1, y)
            )
        )

    def current_color(self):

        point = self.pixel_position()

        return self.image.pixelColor(
            point.x(), point.y()
        )

    def mouseMoveEvent(self, event):

        self.point = event.position().toPoint()

        self.update()

    def mousePressEvent(self, event):

        self.point = event.position().toPoint()

        if event.button() == Qt.MouseButton.LeftButton:

            self.finish(
                self.current_color()
            )

        elif event.button() == Qt.MouseButton.RightButton:

            self.finish(None)

    def keyPressEvent(self, event):

        if event.key() == Qt.Key.Key_Escape:

            self.finish(None)

        elif event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter
        ):

            self.finish(
                self.current_color()
            )

    def finish(self, color):

        if self.done:
            return

        self.done = True

        self.hide()

        self.finished.emit(color)

        self.close()

    def closeEvent(self, event):

        if not self.done:

            self.done = True

            self.finished.emit(None)

        event.accept()

    def paintEvent(self, event):

        painter = QPainter(self)

        # Замороженное изображение экрана.

        painter.drawImage(
            self.rect(),
            self.image
        )

        pixel = self.pixel_position()

        color = self.current_color()

        # Размер увеличительной области.

        cells = 11
        cell = 12

        grid_size = cells * cell

        panel_width = 246
        panel_height = 222

        x = self.point.x() + 26
        y = self.point.y() + 26

        if x + panel_width > self.width():

            x = self.point.x() - panel_width - 26

        if y + panel_height > self.height():

            y = self.point.y() - panel_height - 26

        x = max(
            4,
            min(x, self.width() - panel_width - 4)
        )

        y = max(
            4,
            min(y, self.height() - panel_height - 4)
        )

        panel = QRect(
            x, y,
            panel_width,
            panel_height
        )

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.setPen(
            QPen(QColor(ui_color("#A78BFA")), 1)
        )

        painter.setBrush(
            QColor(ui_color("#161A24"))
        )

        painter.drawRoundedRect(
            panel, 12, 12
        )

        painter.setFont(
            QFont("Segoe UI", 10)
        )

        painter.setPen(
            QColor(ui_color("#C4B5FD"))
        )

        painter.drawText(
            x + 12,
            y + 20,
            tr("MOONSHOT COLOR PICKER")
        )

        # Pixel magnifier.

        gx = x + (panel_width - grid_size) // 2

        gy = y + 30

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing,
            False
        )

        for row in range(cells):

            for column in range(cells):

                px = pixel.x() + column - cells // 2

                py = pixel.y() + row - cells // 2

                if (
                    0 <= px < self.image.width()
                    and
                    0 <= py < self.image.height()
                ):

                    sample = self.image.pixelColor(
                        px, py
                    )

                else:

                    sample = QColor("#080B12")

                rect = QRect(
                    gx + column * cell,
                    gy + row * cell,
                    cell,
                    cell
                )

                painter.fillRect(
                    rect, sample
                )

        # Центральный пиксель.

        center = QRect(
            gx + cells // 2 * cell,
            gy + cells // 2 * cell,
            cell,
            cell
        )

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

        painter.setPen(
            QPen(QColor("#000000"), 3)
        )

        painter.drawRect(center)

        painter.setPen(
            QPen(QColor("#FFFFFF"), 1)
        )

        painter.drawRect(center)

        # Образец цвета.

        painter.fillRect(
            QRect(x + 12, y + 172, 30, 30),
            color
        )

        painter.setPen(
            QColor(ui_color("#F1F4FC"))
        )

        painter.setFont(
            QFont("Segoe UI", 12)
        )

        painter.drawText(
            x + 51,
            y + 185,
            color.name().upper()
        )

        painter.setFont(
            QFont("Segoe UI", 9)
        )

        painter.setPen(
            QColor(ui_color("#98A3B9"))
        )

        painter.drawText(
            x + 51,
            y + 200,
            f"RGB: {color.red()}, "
            f"{color.green()}, "
            f"{color.blue()}"
        )

        painter.drawText(
            x + 12,
            y + 215,
            tr("Click to copy  |  Esc to cancel")
        )

        painter.end()


# ==========================================
# COLOR PICKER PANEL
# ==========================================

class ColorPickerPanel(QDialog):

    def __init__(self, owner):

        super().__init__()

        self.owner = owner

        self.setWindowTitle(
            "MoonShot | Color Picker"
        )

        self.setFixedWidth(440)

        self.settings = settings()

        self.history = self.load_colors(
            "colors/history"
        )

        self.palette = self.load_colors(
            "colors/palette"
        )

        self.color = QColor(
            self.history[0]
            if self.history
            else "#A78BFA"
        )

        self.values = {}

        self.build_interface()

        self.refresh()

    # --------------------------------------
    # STORAGE
    # --------------------------------------

    def load_colors(self, key):

        try:

            raw = self.settings.value(
                key, "[]"
            )

            values = json.loads(str(raw))

            if isinstance(values, list):

                return [
                    QColor(value).name().upper()
                    for value in values
                    if isinstance(value, str)
                    and QColor(value).isValid()
                ][:10]

        except Exception:

            pass

        return []

    def save_colors(self):

        self.settings.setValue(
            "colors/history",
            json.dumps(self.history)
        )

        self.settings.setValue(
            "colors/palette",
            json.dumps(self.palette)
        )

        self.settings.sync()

    # --------------------------------------
    # INTERFACE
    # --------------------------------------

    def build_interface(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            18, 18, 18, 18
        )

        layout.setSpacing(12)

        header = QHBoxLayout()

        icon = QLabel()

        icon.setPixmap(
            tool_icon("pipette").pixmap(32, 32)
        )

        header.addWidget(icon)

        titles = QVBoxLayout()

        titles.addWidget(
            label("Color Picker", "title")
        )

        titles.addWidget(
            label(
                "Capture every shade.",
                "muted"
            )
        )

        header.addLayout(titles)

        header.addStretch()

        layout.addWidget(tool_header(header))

        # Pick color button.

        pick = make_button(
            "Pick color from screen",
            "pipette",
            self.owner.pick_screen_color
        )

        pick.setObjectName("primary")

        layout.addWidget(pick)

        # Color preview.

        card = QFrame()

        card.setObjectName("card")

        card_layout = QVBoxLayout(card)

        self.preview = QFrame()

        self.preview.setFixedHeight(95)

        card_layout.addWidget(self.preview)

        self.hex_title = label(
            "#A78BFA", "title"
        )

        self.hex_title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        card_layout.addWidget(
            self.hex_title
        )

        # Color format rows.

        for name in (
            "HEX", "RGB", "HSV", "HSL"
        ):

            row = QHBoxLayout()

            title = label(name, "section")

            title.setFixedWidth(40)

            row.addWidget(title)

            value = QLabel()

            value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            self.values[name] = value

            row.addWidget(value, 1)

            copy = make_button(
                "Copy",
                "copy",
                lambda n=name: self.copy_color(n)
            )

            row.addWidget(copy)

            card_layout.addLayout(row)

        layout.addWidget(card)

        # Color history.

        row = QHBoxLayout()

        row.addWidget(
            label("COLOR HISTORY", "section")
        )

        row.addStretch()

        row.addWidget(
            make_button(
                "Clear",
                "delete_object",
                self.clear_history,
                "SP_DialogResetButton"
            )
        )

        layout.addLayout(row)

        self.history_row = QHBoxLayout()

        self.history_row.setSpacing(6)

        layout.addLayout(self.history_row)

        # Favorites palette.

        layout.addWidget(
            label("MY PALETTE", "section")
        )

        self.palette_row = QHBoxLayout()

        self.palette_row.setSpacing(6)

        layout.addLayout(self.palette_row)

        row = QHBoxLayout()

        self.favorite_button = make_button(
            "Add to palette",
            "star",
            self.toggle_palette
        )

        row.addWidget(
            self.favorite_button, 1
        )

        row.addWidget(
            make_button(
                "Close",
                "close",
                self.hide,
                "SP_DialogCloseButton"
            )
        )

        layout.addLayout(row)

        self.status = label(
            "Colors are stored locally.",
            "muted"
        )

        layout.addWidget(self.status)

    # --------------------------------------
    # COLOR OPERATIONS
    # --------------------------------------

    def accept_color(self, color):

        if color is None:
            return

        self.color = QColor(color)

        value = self.color.name().upper()

        self.history = [
            value,
            *[
                item
                for item in self.history
                if item != value
            ]
        ][:10]

        self.save_colors()

        self.refresh()

        self.copy_color("HEX")

    def select_color(self, value):

        self.color = QColor(value)

        self.refresh()

    def copy_color(self, name):

        value = color_values(
            self.color
        )[name]

        QApplication.clipboard().setText(
            value
        )

        display_text(self.status, "Copied: {value}", value=value)

    def clear_history(self):

        self.history.clear()

        self.save_colors()

        self.refresh()

        set_source_text(self.status, "Color history cleared.")

    def toggle_palette(self):

        value = self.color.name().upper()

        if value in self.palette:

            self.palette.remove(value)

            message = "Removed from palette."

        elif len(self.palette) >= 10:

            set_source_text(self.status, "Palette is full. Remove a color first.")

            return

        else:

            self.palette.insert(0, value)

            message = "Added to palette."

        self.save_colors()

        self.refresh()

        set_source_text(self.status, message)

    # --------------------------------------
    # COLOR SWATCHES
    # --------------------------------------

    def build_swatches(self, layout, colors):

        while layout.count():

            item = layout.takeAt(0)

            widget = item.widget()

            if widget is not None:

                widget.hide()
                widget.deleteLater()

        selected = self.color.name().upper()

        for value in colors:

            button = QToolButton()

            button.setFixedSize(32, 32)

            button.setToolTip(value)

            button.setAccessibleName(value)

            border = (
                "#FFFFFF"
                if value == selected
                else "#42485D"
            )

            button.setProperty("literalColors", True)
            button.setStyleSheet(f"""
                QToolButton {{
                    background: {value};
                    border: 2px solid {border};
                    border-radius: 7px;
                    padding: 0;
                }}
                QToolButton:hover {{
                    border-color: #C4B5FD;
                }}
            """)

            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            button.clicked.connect(
                lambda checked=False, c=value:
                    self.select_color(c)
            )

            layout.addWidget(button)

        if not colors:

            layout.addWidget(
                label("No saved colors", "muted")
            )

        layout.addStretch()

    def refresh(self):

        value = self.color.name().upper()

        self.preview.setProperty("literalColors", True)
        self.preview.setStyleSheet(f"""
            background: {value};
            border: 1px solid #535D72;
            border-radius: 9px;
        """)

        self.hex_title.setText(value)

        for name, result in color_values(
            self.color
        ).items():

            self.values[name].setText(result)

        self.favorite_button.setText(
            "Remove from palette"
            if value in self.palette
            else "Add to palette"
        )

        self.build_swatches(
            self.history_row,
            self.history
        )

        self.build_swatches(
            self.palette_row,
            self.palette
        )
