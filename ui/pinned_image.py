from ui.presentation import tool_header
from ui.localization import tr

from PySide6.QtCore import (
    Qt, QPoint, QSize
)

from PySide6.QtGui import (
    QPixmap, QPainter, QColor,
    QShortcut, QKeySequence,
    QCursor, QGuiApplication
)

from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel,
    QFrame, QSlider,
    QVBoxLayout, QHBoxLayout,
    QFileDialog, QMessageBox,
    QSizeGrip
)

from ui.color_picker import (
    make_button, label, tool_icon
)


# ==========================================
# PINNED IMAGE CANVAS
# ==========================================

class PinnedCanvas(QWidget):

    def __init__(self, owner, pixmap):

        super().__init__(owner)

        self.owner = owner

        self.pixmap = QPixmap(pixmap)

        self.pixmap.setDevicePixelRatio(1)

        self.drag_origin = None

        self.setMinimumSize(140, 80)

        self.setCursor(
            Qt.CursorShape.OpenHandCursor
        )

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.fillRect(
            self.rect(),
            QColor("#080B12")
        )

        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform
        )

        image = self.pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        x = (
            self.width() - image.width()
        ) // 2

        y = (
            self.height() - image.height()
        ) // 2

        painter.drawPixmap(
            x, y, image
        )

        painter.end()

    def mousePressEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:

            self.drag_origin = (
                event.globalPosition().toPoint()
                - self.owner.frameGeometry().topLeft()
            )

            self.setCursor(
                Qt.CursorShape.ClosedHandCursor
            )

            event.accept()

        else:

            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):

        if (
            self.drag_origin is not None
            and event.buttons()
            & Qt.MouseButton.LeftButton
        ):

            self.owner.move(
                event.globalPosition().toPoint()
                - self.drag_origin
            )

            event.accept()

        else:

            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):

        self.drag_origin = None

        self.setCursor(
            Qt.CursorShape.OpenHandCursor
        )

        event.accept()

    def wheelEvent(self, event):

        delta = event.angleDelta().y()

        if delta:

            factor = 1.15 ** (
                delta / 120
            )

            self.owner.zoom_image(factor)

        event.accept()

    def mouseDoubleClickEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:

            self.owner.fit_original()


# ==========================================
# PINNED IMAGE WINDOW
# ==========================================

class PinnedImageWindow(QWidget):

    def __init__(self, pixmap, title="Pinned capture"):

        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        self.pixmap = QPixmap(pixmap)

        self.pixmap.setDevicePixelRatio(1)

        self.setObjectName("pinRoot")
        self.setProperty("literalWindowTitle", True)

        self.setWindowTitle(
            f"MoonShot | {title}"
        )

        self.setWindowIcon(
            tool_icon("pin")
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_DeleteOnClose
        )

        self.setMinimumSize(300, 180)

        self.build_interface()

        self.fit_original()

    def build_interface(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            8, 8, 8, 8
        )

        layout.setSpacing(7)

        # Header.

        header = QHBoxLayout()

        icon = QLabel()

        icon.setPixmap(
            tool_icon("pin").pixmap(18, 18)
        )

        header.addWidget(icon)

        header.addWidget(
            label("PINNED IMAGE", "section")
        )

        header.addStretch()

        self.info = label(
            f"{self.pixmap.width()} × "
            f"{self.pixmap.height()}",
            "muted"
        )

        header.addWidget(self.info)

        layout.addWidget(tool_header(header))

        # Image canvas.

        self.canvas = PinnedCanvas(
            self, self.pixmap
        )

        layout.addWidget(
            self.canvas, 1
        )

        # Opacity.

        opacity_row = QHBoxLayout()

        opacity_row.addWidget(
            label("Opacity", "muted")
        )

        self.opacity_slider = QSlider(
            Qt.Orientation.Horizontal
        )

        self.opacity_slider.setRange(20, 100)

        self.opacity_slider.setValue(100)

        self.opacity_slider.valueChanged.connect(
            self.change_opacity
        )

        opacity_row.addWidget(
            self.opacity_slider, 1
        )

        self.opacity_label = QLabel("100%")

        self.opacity_label.setFixedWidth(38)

        opacity_row.addWidget(
            self.opacity_label
        )

        layout.addLayout(opacity_row)

        # Controls.

        row = QHBoxLayout()

        row.addWidget(
            make_button(
                "−",
                "zoom_out",
                lambda: self.zoom_image(1 / 1.2)
            )
        )

        row.addWidget(
            make_button(
                "+",
                "zoom_in",
                lambda: self.zoom_image(1.2)
            )
        )

        row.addWidget(
            make_button(
                "Fit",
                "resize_image",
                self.fit_original
            )
        )

        row.addStretch()

        row.addWidget(
            make_button(
                "Copy",
                "copy",
                self.copy_image
            )
        )

        row.addWidget(
            make_button(
                "Save",
                "save",
                self.save_image,
                "SP_DialogSaveButton"
            )
        )

        layout.addLayout(row)

        # Status bar.

        footer = QHBoxLayout()

        self.status = label(
            "Drag to move · Scroll to zoom",
            "muted"
        )

        footer.addWidget(self.status, 1)

        footer.addWidget(
            QSizeGrip(self)
        )

        layout.addLayout(footer)

        self.shortcuts = []

        for keys, command in [
            ("Ctrl+C", self.copy_image),
            ("Ctrl+S", self.save_image),
            ("Escape", self.close)
        ]:

            shortcut = QShortcut(
                QKeySequence(keys), self
            )

            shortcut.activated.connect(
                command
            )

            self.shortcuts.append(shortcut)

    # --------------------------------------
    # IMAGE SIZE
    # --------------------------------------

    def available_screen(self):

        screen = QGuiApplication.screenAt(
            self.frameGeometry().center()
        )

        if screen is None:

            screen = QGuiApplication.screenAt(
                QCursor.pos()
            )

        return (
            screen
            or QApplication.primaryScreen()
        )

    def fit_original(self):

        screen = self.available_screen()

        limit_width = 850
        limit_height = 600

        if screen is not None:

            geometry = screen.availableGeometry()

            limit_width = min(
                limit_width,
                max(300, geometry.width() - 40)
            )

            limit_height = min(
                limit_height,
                max(150, geometry.height() - 190)
            )

        size = self.pixmap.size()

        size.scale(
            QSize(limit_width, limit_height),
            Qt.AspectRatioMode.KeepAspectRatio
        )

        # Маленькие изображения не растягиваем.

        width = min(
            size.width(),
            self.pixmap.width()
        )

        height = min(
            size.height(),
            self.pixmap.height()
        )

        self.resize(
            max(320, width + 16),
            max(190, height + 125)
        )

    def zoom_image(self, factor):

        width = round(
            self.canvas.width() * factor
        )

        height = round(
            self.canvas.height() * factor
        )

        screen = self.available_screen()

        max_width = 2000
        max_height = 1500

        if screen is not None:

            geometry = screen.availableGeometry()

            max_width = max(
                300, geometry.width() - 20
            )

            max_height = max(
                180, geometry.height() - 40
            )

        self.resize(
            max(
                300,
                min(max_width, width + 16)
            ),
            max(
                180,
                min(max_height, height + 125)
            )
        )

    # --------------------------------------
    # OPACITY AND EXPORT
    # --------------------------------------

    def change_opacity(self, value):

        self.setWindowOpacity(
            value / 100
        )

        self.opacity_label.setText(
            f"{value}%"
        )

    def copy_image(self):

        QApplication.clipboard().setPixmap(
            self.pixmap
        )

        self.status.setText(
            "Image copied to clipboard."
        )

    def save_image(self):

        dialog = QFileDialog(
            self,
            "Save pinned image",
            "MoonShot_Pin.png",
            "PNG images (*.png)"
        )

        dialog.setAcceptMode(
            QFileDialog.AcceptMode.AcceptSave
        )

        dialog.setDefaultSuffix("png")

        if not dialog.exec():
            return

        path = dialog.selectedFiles()[0]

        if not self.pixmap.save(path, "PNG"):

            QMessageBox.warning(
                self,
                tr("Save error"),
                tr("Unable to save the image.")
            )

            return

        self.status.setText(
            "Image saved successfully."
        )
