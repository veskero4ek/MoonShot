import math

from pathlib import Path

from PySide6.QtCore import (
    Qt, QRect, QRectF, QSize,
    Signal, QTimer, QSaveFile,
    QIODevice, QStandardPaths
)

from PySide6.QtGui import (
    QColor, QImage, QPixmap,
    QPainter, QTransform,
    QKeySequence, QShortcut,
    QImageWriter
)

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow, QWidget,
    QFrame, QLabel, QPushButton,
    QToolButton, QSlider,
    QVBoxLayout, QHBoxLayout,
    QGridLayout, QScrollArea,
    QGraphicsView, QGraphicsScene,
    QRubberBand, QFileDialog,
    QMessageBox, QDialog,
    QSpinBox, QCheckBox,
    QFormLayout, QDialogButtonBox
)

from core.image_tools import (
    load_image,
    normalize_image,
    validate_size,
    process_image,
    flatten_image
)

from ui.presentation import tool_header
from ui.icons import icon_label, make_icon, set_button_icon
from ui.localization import display_text, set_source_text, tr
from core.preferences import save_directory



# --------------------------------------------
# IMAGE CANVAS
# --------------------------------------------

class ImageCanvas(QGraphicsView):

    cropped = Signal(QRect)
    file_dropped = Signal(str)
    zoom_changed = Signal(int)

    def __init__(self):

        super().__init__()

        self.scene_object = QGraphicsScene(self)

        self.setScene(self.scene_object)

        self.item = self.scene_object.addPixmap(
            QPixmap()
        )

        self.item.setTransformationMode(
            Qt.TransformationMode.SmoothTransformation
        )

        self.setObjectName("studioCanvas")

        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )

        self.setTransformationAnchor(
            QGraphicsView.ViewportAnchor.AnchorUnderMouse
        )

        self.setDragMode(
            QGraphicsView.DragMode.ScrollHandDrag
        )

        self.setAcceptDrops(True)

        self.crop_mode = False

        self.crop_start = None

        self.rubber = QRubberBand(
            QRubberBand.Shape.Rectangle,
            self.viewport()
        )

    def display_image(
        self, image, fit=False, original_size=None
    ):

        if image.isNull():

            self.item.setPixmap(QPixmap())

            self.scene_object.setSceneRect(
                QRectF()
            )

            return

        pixmap = QPixmap.fromImage(image)

        pixmap.setDevicePixelRatio(1)

        self.item.setPixmap(pixmap)

        size = original_size or image.size()

        sx = size.width() / image.width()
        sy = size.height() / image.height()

        self.item.setTransform(
            QTransform.fromScale(sx, sy)
        )

        self.scene_object.setSceneRect(
            0, 0,
            size.width(),
            size.height()
        )

        if fit:
            self.fit_image()

    def fit_image(self):

        rect = self.scene_object.sceneRect()

        if rect.isEmpty():
            return

        self.resetTransform()

        self.fitInView(
            rect,
            Qt.AspectRatioMode.KeepAspectRatio
        )

        self.report_zoom()

    def actual_size(self):

        self.resetTransform()
        self.report_zoom()

    def report_zoom(self):

        self.zoom_changed.emit(
            round(self.transform().m11() * 100)
        )

    def change_zoom(self, factor):

        current = self.transform().m11()

        target = current * factor

        if 0.02 <= target <= 16:

            self.scale(factor, factor)
            self.report_zoom()

    def wheelEvent(self, event):

        if self.crop_mode:

            event.accept()
            return

        delta = event.angleDelta().y()

        if delta:

            self.change_zoom(
                1.15 ** (delta / 120)
            )

        event.accept()

    def set_crop_mode(self, enabled):

        self.crop_mode = enabled

        self.crop_start = None

        self.rubber.hide()

        self.setDragMode(
            QGraphicsView.DragMode.NoDrag
            if enabled
            else QGraphicsView.DragMode.ScrollHandDrag
        )

        if enabled:

            self.viewport().setCursor(
                Qt.CursorShape.CrossCursor
            )

        else:

            self.viewport().unsetCursor()

    def mousePressEvent(self, event):

        if (
            self.crop_mode
            and event.button() == Qt.MouseButton.LeftButton
        ):

            self.crop_start = (
                event.position().toPoint()
            )

            self.rubber.setGeometry(
                QRect(
                    self.crop_start,
                    QSize()
                )
            )

            self.rubber.show()

            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):

        if (
            self.crop_mode
            and self.crop_start is not None
        ):

            rect = QRect(
                self.crop_start,
                event.position().toPoint()
            ).normalized()

            self.rubber.setGeometry(rect)

            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):

        if (
            self.crop_mode
            and self.crop_start is not None
            and event.button() == Qt.MouseButton.LeftButton
        ):

            start = self.mapToScene(
                self.crop_start
            )

            end = self.mapToScene(
                event.position().toPoint()
            )

            rect = QRectF(
                start, end
            ).normalized()

            rect = rect.intersected(
                self.scene_object.sceneRect()
            )

            self.crop_start = None
            self.rubber.hide()

            x = math.floor(rect.left())
            y = math.floor(rect.top())

            right = math.ceil(rect.right())
            bottom = math.ceil(rect.bottom())

            result = QRect(
                x, y,
                right - x,
                bottom - y
            )

            if (
                result.width() >= 3
                and result.height() >= 3
            ):

                self.cropped.emit(result)

            return

        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event):

        if event.mimeData().hasUrls():

            event.acceptProposedAction()

    def dragMoveEvent(self, event):

        if event.mimeData().hasUrls():

            event.acceptProposedAction()

    def dropEvent(self, event):

        for url in event.mimeData().urls():

            if url.isLocalFile():

                self.file_dropped.emit(
                    url.toLocalFile()
                )

                event.acceptProposedAction()

                return


# --------------------------------------------
# RESIZE DIALOG
# --------------------------------------------

class ResizeDialog(QDialog):

    def __init__(self, width, height, parent):

        super().__init__(parent)

        self.setWindowTitle("Resize image")
        self.setWindowIcon(make_icon("fit"))

        self.ratio = width / height

        layout = QFormLayout(self)

        self.width_box = QSpinBox()
        self.height_box = QSpinBox()

        for box in (
            self.width_box, self.height_box
        ):

            box.setRange(1, 12000)
            box.setSuffix(" px")

        self.width_box.setValue(width)
        self.height_box.setValue(height)

        self.lock_ratio = QCheckBox(
            "Keep aspect ratio"
        )

        self.lock_ratio.setChecked(True)

        layout.addRow(
            icon_label("Width", "width"), self.width_box
        )

        layout.addRow(
            icon_label("Height", "height"), self.height_box
        )

        layout.addRow(icon_label(self.lock_ratio, "lock"))

        self.width_box.valueChanged.connect(
            self.width_changed
        )

        self.height_box.valueChanged.connect(
            self.height_changed
        )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )

        set_button_icon(buttons.button(QDialogButtonBox.StandardButton.Ok), "check")
        set_button_icon(buttons.button(QDialogButtonBox.StandardButton.Cancel), "close")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout.addRow(buttons)

    def width_changed(self, value):

        if self.lock_ratio.isChecked():

            self.height_box.blockSignals(True)

            self.height_box.setValue(
                max(1, round(value / self.ratio))
            )

            self.height_box.blockSignals(False)

    def height_changed(self, value):

        if self.lock_ratio.isChecked():

            self.width_box.blockSignals(True)

            self.width_box.setValue(
                max(1, round(value * self.ratio))
            )

            self.width_box.blockSignals(False)


# --------------------------------------------
# MOONSHOT STUDIO
# --------------------------------------------

class ImageEditor(QMainWindow):

    def __init__(
        self, parent=None, capture_provider=None
    ):

        super().__init__(
            parent, Qt.WindowType.Window
        )

        self.capture_provider = capture_provider

        self.setWindowTitle(
            "MoonShot Studio"
        )
        self.setWindowIcon(make_icon("moon", "#A78BFA"))

        self.resize(1250, 800)
        self.setMinimumSize(900, 600)

        self.image = QImage()

        self.saved_key = None
        self.filename = "Untitled"

        self.undo_stack = []
        self.redo_stack = []

        self.sliders = {}
        self.value_labels = {}
        self.filter_buttons = {}

        self.preset = "Original"

        self.preview_pending = False

        self.preview_timer = QTimer(self)

        self.preview_timer.setSingleShot(True)

        self.preview_timer.timeout.connect(
            self.update_preview
        )

        self.build_interface()

        self.refresh_controls()

    def label(self, text, name=None):

        label = QLabel(text)

        if name:
            label.setObjectName(name)

        return label

    def button(
        self, text, command, primary=False, *, icon=None
    ):

        button = QPushButton(text)
        if icon:
            set_button_icon(button, icon, "#171225" if primary else "#B9C2D3")

        button.clicked.connect(
            lambda checked=False: command()
        )

        if primary:

            button.setObjectName("primary")

        return button

    def tool_button(
        self, icon, tooltip, command
    ):

        button = QToolButton()

        button.setIcon(make_icon(icon))

        button.setIconSize(QSize(19, 19))

        button.setFixedSize(38, 38)

        button.setToolTip(tooltip)

        button.setAccessibleName(tooltip)

        button.clicked.connect(
            lambda checked=False: command()
        )

        return button

    # ----------------------------------------
    # INTERFACE
    # ----------------------------------------

    def build_interface(self):

        root = QWidget()

        self.setCentralWidget(root)

        layout = QVBoxLayout(root)

        layout.setContentsMargins(
            18, 16, 18, 16
        )

        layout.setSpacing(12)

        # Header

        header = QHBoxLayout()

        titles = QVBoxLayout()

        titles.setSpacing(3)

        titles.addWidget(
            icon_label(self.label("MoonShot Studio", "heading"), "moon", size=22)
        )

        self.file_label = self.label(
            "IMAGE EDITOR",
            "muted"
        )

        titles.addWidget(icon_label(self.file_label, "gallery", size=14))

        header.addLayout(titles)

        header.addStretch()

        header.addWidget(
            self.button(
                "Open image",
                self.open_file,
                icon="open_image"
            )
        )

        self.capture_button = self.button(
            "Last capture",
            self.open_last_capture,
            icon="history"
        )

        header.addWidget(self.capture_button)

        self.export_button = self.button(
            "Export image",
            self.export_image,
            icon="save",
            primary=True
        )

        header.addWidget(self.export_button)

        layout.addWidget(tool_header(header))

        # Toolbar

        toolbar = QFrame()

        toolbar.setObjectName("panel")

        tools = QHBoxLayout(toolbar)

        tools.setContentsMargins(
            8, 6, 8, 6
        )

        self.edit_buttons = []

        actions = [
            (
                "open_image", "Open image",
                self.open_file
            ),
            (
                "undo", "Undo - Ctrl+Z",
                self.undo
            ),
            (
                "redo", "Redo - Ctrl+Y",
                self.redo
            ),
            (
                "crop_image", "Crop",
                self.toggle_crop
            ),
            (
                "rotate_left", "Rotate left",
                lambda: self.rotate(-90)
            ),
            (
                "rotate_right", "Rotate right",
                lambda: self.rotate(90)
            ),
            (
                "flip_h", "Flip horizontally",
                lambda: self.flip(True)
            ),
            (
                "flip_v", "Flip vertically",
                lambda: self.flip(False)
            ),
            (
                "resize_image", "Resize image",
                self.resize_image
            )
        ]

        for icon, tooltip, command in actions:

            button = self.tool_button(
                icon, tooltip, command
            )

            tools.addWidget(button)

            if icon != "open_image":

                self.edit_buttons.append(button)

            if icon == "undo":
                self.undo_button = button

            elif icon == "redo":
                self.redo_button = button

            elif icon == "crop_image":

                self.crop_button = button
                button.setCheckable(True)

        tools.addStretch()

        self.copy_button = self.button(
            "Copy image",
            self.copy_image,
            icon="copy"
        )

        tools.addWidget(self.copy_button)

        layout.addWidget(toolbar)

        # Workspace

        workspace = QHBoxLayout()

        workspace.setSpacing(12)

        self.canvas = ImageCanvas()

        self.canvas.cropped.connect(
            self.crop_image
        )

        self.canvas.file_dropped.connect(
            self.open_path
        )

        self.canvas.zoom_changed.connect(
            self.update_zoom_label
        )

        workspace.addWidget(self.canvas, 1)

        # Right panel

        scroll = QScrollArea()

        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(275)

        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        panel = QFrame()

        panel.setObjectName("panel")

        self.adjust_panel = panel

        controls = QVBoxLayout(panel)

        controls.setContentsMargins(
            15, 15, 15, 15
        )

        controls.setSpacing(13)

        controls.addWidget(
            icon_label(self.label("ADJUSTMENTS", "section"), "sliders")
        )

        for name, title, icon in [
            ("brightness", "Brightness", "sun"),
            ("contrast", "Contrast", "contrast"),
            ("saturation", "Saturation", "blur"),
            ("sharpness", "Sharpness", "sparkles")
        ]:

            row = QHBoxLayout()

            row.addWidget(icon_label(title, icon, size=14))
            row.addStretch()

            value = self.label("0", "muted")

            self.value_labels[name] = value

            row.addWidget(value)

            controls.addLayout(row)

            slider = QSlider(
                Qt.Orientation.Horizontal
            )

            slider.setRange(-100, 100)
            slider.setValue(0)

            slider.valueChanged.connect(
                self.adjustments_changed
            )

            self.sliders[name] = slider

            controls.addWidget(slider)

        controls.addSpacing(8)

        controls.addWidget(
            icon_label(self.label("FILTERS", "section"), "palette")
        )

        filters = QGridLayout()

        filters.setSpacing(7)

        presets = [
            ("Original", "#42485D", "gallery"),
            ("Mono", "#787878", "contrast"),
            ("Warm", "#A97856", "sun"),
            ("Cold", "#45678D", "blur"),
            ("Vintage", "#937B56", "history"),
            ("Vivid", "#7655B5", "sparkles")
        ]

        for index, (name, color, icon) in enumerate(presets):

            button = QPushButton(name)
            set_button_icon(button, icon)

            button.setCheckable(True)

            button.setMinimumHeight(57)

            button.setStyleSheet(f"""
                QPushButton {{
                    background: {color};
                    border: 2px solid transparent;
                    color: white;
                    font-weight: bold;
                }}
                QPushButton:hover,
                QPushButton:checked {{
                    border-color: #C4B5FD;
                }}
            """)

            button.clicked.connect(
                lambda checked=False, n=name:
                    self.choose_filter(n)
            )

            self.filter_buttons[name] = button

            filters.addWidget(
                button,
                index // 2,
                index % 2
            )

        self.filter_buttons[
            "Original"
        ].setChecked(True)

        controls.addLayout(filters)

        controls.addSpacing(8)

        self.apply_button = self.button(
            "Apply adjustments",
            self.apply_adjustments,
            icon="check",
            primary=True
        )

        controls.addWidget(self.apply_button)

        controls.addWidget(
            self.button(
                "Reset adjustments",
                self.reset_adjustments,
                icon="new"
            )
        )

        controls.addStretch()

        controls.addWidget(
            self.label(
                "All processing stays on your PC.",
                "muted"
            )
        )

        scroll.setWidget(panel)

        workspace.addWidget(scroll)

        layout.addLayout(workspace, 1)

        # Bottom status bar

        footer = QFrame()

        footer.setObjectName("panel")

        bar = QHBoxLayout(footer)

        bar.setContentsMargins(
            12, 8, 12, 8
        )

        self.info = self.label(
            "Open or drop an image to begin",
            "muted"
        )

        bar.addWidget(self.info)

        bar.addStretch()

        bar.addWidget(
            self.button(
                "−",
                lambda: self.canvas.change_zoom(
                    1 / 1.2
                )
            )
        )

        self.zoom_label = QLabel("100%")

        bar.addWidget(self.zoom_label)

        bar.addWidget(
            self.button(
                "+",
                lambda: self.canvas.change_zoom(
                    1.2
                )
            )
        )

        bar.addWidget(
            self.button(
                "Fit",
                self.canvas.fit_image,
                icon="fit"
            )
        )

        bar.addWidget(
            self.button(
                "1:1",
                self.canvas.actual_size,
                icon="actual"
            )
        )

        layout.addWidget(footer)

        # Shortcuts

        shortcuts = [
            ("Ctrl+O", self.open_file),
            ("Ctrl+S", self.export_image),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Y", self.redo),
            ("Ctrl+C", self.copy_image),
            ("Escape", self.cancel_crop)
        ]

        self.shortcuts = []

        for keys, command in shortcuts:

            shortcut = QShortcut(
                QKeySequence(keys), self
            )

            shortcut.activated.connect(
                command
            )

            self.shortcuts.append(shortcut)

    # ----------------------------------------
    # FILE OPENING
    # ----------------------------------------

    def has_image(self):

        return not self.image.isNull()

    def is_dirty(self):

        return self.has_image() and (
            self.preview_pending
            or self.saved_key != self.image.cacheKey()
        )

    def confirm_discard(self):

        if not self.is_dirty():
            return True

        answer = QMessageBox.question(
            self,
            tr("Unsaved changes"),
            tr("Discard unsaved changes?"),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        return (
            answer == QMessageBox.StandardButton.Yes
        )

    def open_file(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Open image"),
            "",
            tr("Images (*.png *.jpg *.jpeg *.webp "
            "*.bmp *.gif *.tif *.tiff);;"
            "All files (*)")
        )

        if path:
            self.open_path(path)

    def open_path(self, path):

        if not self.confirm_discard():
            return

        try:

            image = load_image(path)

            self.set_image(
                image,
                Path(path).name,
                saved=True
            )

        except Exception as error:

            self.show_error(error)

    def open_last_capture(self):

        if self.capture_provider is None:
            return

        pixmap = self.capture_provider()

        if pixmap is None or pixmap.isNull():

            QMessageBox.information(
                self,
                tr("No capture"),
                tr("Take a screenshot first.")
            )

            return

        if not self.confirm_discard():
            return

        try:

            self.set_image(
                normalize_image(
                    pixmap.toImage()
                ),
                "MoonShot_Capture.png",
                saved=False
            )

        except Exception as error:

            self.show_error(error)

    def set_image(
        self, image, filename, saved
    ):

        self.preview_timer.stop()

        self.clear_adjustment_values()

        self.image = image
        self.filename = filename

        self.undo_stack.clear()
        self.redo_stack.clear()

        self.saved_key = (
            image.cacheKey()
            if saved else None
        )

        self.cancel_crop()

        self.canvas.display_image(
            image, fit=True
        )

        self.refresh_controls()

    # ----------------------------------------
    # IMAGE HISTORY
    # ----------------------------------------

    def limit_history(self, stack):

        # Ограничиваем расход оперативной памяти.

        total = sum(
            image.sizeInBytes()
            for image in stack
        )

        while (
            len(stack) > 15
            or total > 192 * 1024 * 1024
        ):

            removed = stack.pop(0)

            total -= removed.sizeInBytes()

    def commit(self, image, fit=False):

        image = normalize_image(image)

        self.undo_stack.append(
            QImage(self.image)
        )

        self.limit_history(self.undo_stack)

        self.redo_stack.clear()

        self.image = image

        self.canvas.display_image(
            self.image, fit=fit
        )

        self.refresh_controls()

    def undo(self):

        if self.preview_pending:

            self.reset_adjustments()
            return

        if not self.undo_stack:
            return

        self.cancel_crop()

        self.redo_stack.append(
            QImage(self.image)
        )

        self.limit_history(self.redo_stack)

        self.image = self.undo_stack.pop()

        self.canvas.display_image(
            self.image, fit=True
        )

        self.refresh_controls()

    def redo(self):

        if not self.redo_stack:
            return

        if self.preview_pending:
            return

        self.cancel_crop()

        self.undo_stack.append(
            QImage(self.image)
        )

        self.limit_history(self.undo_stack)

        self.image = self.redo_stack.pop()

        self.canvas.display_image(
            self.image, fit=True
        )

        self.refresh_controls()

    # ----------------------------------------
    # ADJUSTMENTS
    # ----------------------------------------

    def choose_filter(self, name):

        self.preset = name

        for title, button in (
            self.filter_buttons.items()
        ):

            button.setChecked(
                title == name
            )

        self.adjustments_changed()

    def adjustments_changed(self, *args):

        for name, slider in self.sliders.items():

            self.value_labels[name].setText(
                f"{slider.value():+d}"
            )

        if not self.has_image():
            return

        self.preview_pending = (
            self.preset != "Original"
            or any(
                slider.value() != 0
                for slider in self.sliders.values()
            )
        )

        if self.preview_pending:

            self.preview_timer.start(100)

        else:

            self.preview_timer.stop()

            self.canvas.display_image(
                self.image
            )

        self.refresh_controls()

    def adjustment_values(self):

        return {
            name: slider.value()
            for name, slider
            in self.sliders.items()
        }

    def update_preview(self):

        if not self.preview_pending:
            return

        try:

            preview = self.image.scaled(
                1600,
                1600,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ) if max(
                self.image.width(),
                self.image.height()
            ) > 1600 else self.image

            result = process_image(
                preview,
                **self.adjustment_values(),
                preset=self.preset
            )

            self.canvas.display_image(
                result,
                original_size=self.image.size()
            )

        except Exception as error:

            self.reset_adjustments()

            self.show_error(error)

    def apply_adjustments(self):

        if not self.preview_pending:
            return True

        self.preview_timer.stop()

        try:

            result = process_image(
                self.image,
                **self.adjustment_values(),
                preset=self.preset
            )

            self.clear_adjustment_values()

            self.commit(result)

            return True

        except Exception as error:

            self.show_error(error)

            return False

    def clear_adjustment_values(self):

        self.preview_pending = False
        self.preset = "Original"

        for name, slider in self.sliders.items():

            slider.blockSignals(True)
            slider.setValue(0)
            slider.blockSignals(False)

            self.value_labels[name].setText("0")

        for name, button in (
            self.filter_buttons.items()
        ):

            button.setChecked(
                name == "Original"
            )

    def reset_adjustments(self):

        self.preview_timer.stop()

        self.clear_adjustment_values()

        if self.has_image():

            self.canvas.display_image(
                self.image
            )

        self.refresh_controls()

    # ----------------------------------------
    # CROP AND TRANSFORM
    # ----------------------------------------

    def toggle_crop(self):

        if not self.has_image():
            return

        if self.canvas.crop_mode:

            self.cancel_crop()
            return

        if not self.apply_adjustments():

            self.crop_button.setChecked(False)
            return

        self.canvas.set_crop_mode(True)

        self.crop_button.setChecked(True)

        set_source_text(self.info, "Drag to crop | Escape to cancel")

    def cancel_crop(self):

        self.canvas.set_crop_mode(False)

        self.crop_button.setChecked(False)

        self.refresh_controls()

    def crop_image(self, rect):

        if not self.apply_adjustments():
            return

        rect = rect.intersected(
            self.image.rect()
        )

        if rect.isEmpty():
            return

        result = self.image.copy(rect)

        self.cancel_crop()

        self.commit(result, fit=True)

    def rotate(self, angle):

        if not self.has_image():
            return

        if not self.apply_adjustments():
            return

        self.cancel_crop()

        transform = QTransform()

        transform.rotate(angle)

        result = self.image.transformed(
            transform,
            Qt.TransformationMode.SmoothTransformation
        )

        self.commit(result, fit=True)

    def flip(self, horizontal):

        if not self.has_image():
            return

        if not self.apply_adjustments():
            return

        self.cancel_crop()

        transform = QTransform.fromScale(
            -1 if horizontal else 1,
            1 if horizontal else -1
        )

        result = self.image.transformed(
            transform
        )

        self.commit(result)

    def resize_image(self):

        if not self.has_image():
            return

        dialog = ResizeDialog(
            self.image.width(),
            self.image.height(),
            self
        )

        if not dialog.exec():
            return

        width = dialog.width_box.value()
        height = dialog.height_box.value()

        try:

            validate_size(width, height)

            if not self.apply_adjustments():
                return

            self.cancel_crop()

            result = self.image.scaled(
                width,
                height,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

            self.commit(result, fit=True)

        except Exception as error:

            self.show_error(error)

    # ----------------------------------------
    # EXPORT
    # ----------------------------------------

    def copy_image(self):

        if not self.has_image():
            return

        if not self.apply_adjustments():
            return

        QApplication.clipboard().setImage(
            self.image
        )

        set_source_text(self.info, "Image copied to clipboard")

    def export_image(self):

        if not self.has_image():
            return

        formats = {
            "PNG (*.png)": ("png", ".png"),
            "JPEG (*.jpg)": ("jpeg", ".jpg"),
            "WebP (*.webp)": ("webp", ".webp"),
            "BMP (*.bmp)": ("bmp", ".bmp")
        }

        supported = {
            bytes(fmt).decode("ascii").lower()
            for fmt in
            QImageWriter.supportedImageFormats()
        }

        formats = {
            label: data
            for label, data in formats.items()
            if data[0] in supported
        }

        if not formats:

            self.show_error(
                "No supported export formats."
            )

            return

        stem = Path(self.filename).stem

        folder = save_directory("capture/folder", QStandardPaths.StandardLocation.PicturesLocation)
        path, selected = QFileDialog.getSaveFileName(
            self,
            tr("Export image"),
            str(folder / (stem + "_edited.png")),
            ";;".join(formats)
        )

        if not path:
            return

        fmt, extension = formats.get(
            selected,
            next(iter(formats.values()))
        )

        target = Path(path)

        valid_extensions = (
            {".jpg", ".jpeg"}
            if fmt == "jpeg"
            else {extension}
        )

        if target.suffix.lower() not in valid_extensions:

            target = target.with_suffix(extension)

            if target.exists():

                answer = QMessageBox.question(
                    self,
                    tr("Replace file"),
                    tr("Replace {name}?").format(name=target.name),
                )

                if answer != QMessageBox.StandardButton.Yes:
                    return

        if not self.apply_adjustments():
            return

        image = self.image

        if fmt in ("jpeg", "bmp"):

            image = flatten_image(image)

        output = QSaveFile(str(target))

        if not output.open(
            QIODevice.OpenModeFlag.WriteOnly
        ):

            self.show_error(output.errorString())

            return

        writer = QImageWriter(
            output,
            fmt.encode("ascii")
        )

        if fmt in ("jpeg", "webp"):

            writer.setQuality(95)

        if not writer.write(image):

            error = writer.errorString()

            output.cancelWriting()

            self.show_error(error)

            return

        if not output.commit():

            self.show_error(
                output.errorString()
            )

            return

        self.saved_key = self.image.cacheKey()

        self.filename = target.name

        self.refresh_controls()

        display_text(self.info, "Exported: {name}", name=target.name)

    # ----------------------------------------
    # STATUS AND LIFECYCLE
    # ----------------------------------------

    def update_zoom_label(self, value):

        self.zoom_label.setText(
            f"{value}%"
        )

    def show_error(self, error):

        QMessageBox.warning(
            self,
            tr("MoonShot Studio"),
            tr(str(error))
        )

    def refresh_controls(self):

        ready = self.has_image()

        for button in self.edit_buttons:

            button.setEnabled(ready)

        self.export_button.setEnabled(ready)

        self.copy_button.setEnabled(ready)

        self.adjust_panel.setEnabled(ready)

        self.undo_button.setEnabled(
            bool(self.undo_stack)
            or self.preview_pending
        )

        self.redo_button.setEnabled(
            bool(self.redo_stack)
            and not self.preview_pending
        )

        self.apply_button.setEnabled(
            self.preview_pending
        )

        if ready:

            dirty = " *" if self.is_dirty() else ""

            self.file_label.setProperty("literalText", True)
            self.file_label.setText(
                self.filename + dirty
            )

            if not self.canvas.crop_mode:

                set_source_text(self.info,
                    f"{self.image.width()} × "
                    f"{self.image.height()} px"
                    "  |  RGBA"
                )

        else:

            self.file_label.setProperty("literalText", False)
            self.file_label.setText(
                "IMAGE EDITOR"
            )

            set_source_text(self.info, "Open or drop an image to begin")

    def closeEvent(self, event):

        if not self.confirm_discard():

            event.ignore()
            return

        self.preview_timer.stop()

        self.clear_adjustment_values()

        self.image = QImage()

        self.undo_stack.clear()
        self.redo_stack.clear()

        self.saved_key = None

        self.cancel_crop()

        self.canvas.display_image(
            self.image
        )

        self.refresh_controls()

        event.accept()
