from ui.localization import tr

from pathlib import Path

from PySide6.QtCore import (
    Qt, QTimer, QSize
)

from PySide6.QtGui import (
    QAction, QCursor,
    QGuiApplication, QPixmap
)

from PySide6.QtWidgets import (
    QApplication, QToolBar,
    QFileDialog, QMessageBox
)

from core.image_tools import load_image

from ui.color_picker import (
    ColorPickerPanel,
    ColorPickerOverlay,
    tool_icon
)

from ui.pinned_image import (
    PinnedImageWindow
)


class DesktopToolsMixin:

    def __init__(self, *args, **kwargs):

        self._color_panel = None

        self._color_overlay = None

        self._color_return_visible = False

        self._pinned_windows = []

        super().__init__(*args, **kwargs)

    # ======================================
    # MAIN WINDOW
    # ======================================

    def build_interface(self):

        super().build_interface()

        toolbar = QToolBar(
            "Desktop Tools", self
        )

        toolbar.setMovable(False)

        toolbar.setFloatable(False)

        toolbar.setIconSize(
            QSize(17, 17)
        )

        toolbar.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )

        toolbar.setStyleSheet("""
            QToolBar {
                background: #0D1018;
                border: none;
                border-bottom: 1px solid #262D3D;
                spacing: 6px;
                padding: 4px 12px;
            }

            QToolButton {
                color: #D7DDEC;
                background: transparent;
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 5px 10px;
            }

            QToolButton:hover {
                background: #393054;
                border-color: #A78BFA;
            }

            QToolButton:pressed {
                background: #51416F;
            }
        """)

        self.addToolBar(
            Qt.ToolBarArea.TopToolBarArea,
            toolbar
        )

        actions = [
            (
                "Color Picker",
                "pipette",
                self.show_color_picker
            ),

            (
                "Pin last capture",
                "pin",
                self.pin_last_capture
            ),

            (
                "Pin image",
                "open_image",
                self.pin_image_file
            ),

            (
                "Close all pins",
                "close",
                self.close_all_pins
            )
        ]

        for title, icon, callback in actions:

            action = QAction(
                tool_icon(icon),
                title,
                self
            )

            action.triggered.connect(
                lambda checked=False, fn=callback:
                    fn()
            )

            toolbar.addAction(action)

    # ======================================
    # SYSTEM TRAY
    # ======================================

    def setup_system_tray(self):

        super().setup_system_tray()

        if self._tray is None:
            return

        menu = self._tray_menu

        actions = menu.actions()

        anchor = actions[-1] if actions else None

        if (
            len(actions) >= 2
            and actions[-2].isSeparator()
        ):

            anchor = actions[-2]

        commands = [
            (
                "Color Picker",
                "pipette",
                self.show_color_picker
            ),

            (
                "Pick screen color",
                "pipette",
                self.pick_screen_color
            ),

            (
                "Pin last capture",
                "pin",
                self.pin_last_capture
            ),

            (
                "Pin image...",
                "open_image",
                self.pin_image_file
            ),

            (
                "Close all pins",
                "close",
                self.close_all_pins
            )
        ]

        menu.insertSeparator(anchor)

        for title, icon, callback in commands:

            action = QAction(
                tool_icon(icon),
                title,
                menu
            )

            action.triggered.connect(
                lambda checked=False, fn=callback:
                    fn()
            )

            menu.insertAction(
                anchor, action
            )

    # ======================================
    # COLOR PICKER
    # ======================================

    def get_color_panel(self):

        if self._color_panel is None:

            self._color_panel = (
                ColorPickerPanel(self)
            )

        return self._color_panel

    def show_color_picker(self):

        if not self.capture_available():
            return

        panel = self.get_color_panel()

        panel.show()

        panel.raise_()

        panel.activateWindow()

    def pick_screen_color(self):

        if not self.capture_available():
            return

        if self._color_overlay is not None:
            return

        self.get_color_panel()

        self._color_return_visible = (
            self.isVisible()
            and not self.isMinimized()
        )

        self.capture_busy = True

        self._color_panel.hide()

        self.hide()

        QTimer.singleShot(
            350,
            self.open_color_overlay
        )

    def open_color_overlay(self):

        try:

            screen = QGuiApplication.screenAt(
                QCursor.pos()
            )

            if screen is None:

                screen = QApplication.primaryScreen()

            if screen is None:

                raise RuntimeError(
                    "No monitor available."
                )

            screenshot = screen.grabWindow(0)

            if screenshot.isNull():

                raise RuntimeError(
                    "Unable to capture the screen."
                )

            overlay = ColorPickerOverlay(
                screenshot, screen
            )

            self._color_overlay = overlay

            overlay.finished.connect(
                self.color_picker_finished
            )

            overlay.showFullScreen()

            overlay.raise_()

            overlay.activateWindow()

            overlay.setFocus()

        except Exception as error:

            self.color_picker_finished(None)

            QMessageBox.warning(
                self._color_panel,
                tr("Color Picker"),
                tr(str(error))
            )

    def color_picker_finished(self, color):

        self._color_overlay = None

        self.capture_busy = False

        if self._color_return_visible:

            self.show()

        self._color_return_visible = False

        panel = self.get_color_panel()

        panel.accept_color(color)

        panel.show()

        panel.raise_()

        panel.activateWindow()

    # ======================================
    # PIN IMAGE
    # ======================================

    def pin_last_capture(self):

        if not self.capture_available():
            return

        pixmap = getattr(
            self, "last_capture", None
        )

        if pixmap is None or pixmap.isNull():

            QMessageBox.information(
                self,
                tr("MoonShot"),
                tr("Take a screenshot first.")
            )

            return

        self.create_pin(
            pixmap,
            "Pinned capture"
        )

    def pin_image_file(self):

        if not self.capture_available():
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Pin image to screen"),
            "",
            tr("Images (*.png *.jpg *.jpeg "
            "*.webp *.bmp *.gif *.tiff)")
        )

        if not path:
            return

        try:

            image = load_image(path)

            pixmap = QPixmap.fromImage(image)

            self.create_pin(
                pixmap,
                Path(path).name
            )

        except Exception as error:

            QMessageBox.warning(
                self,
                tr("Pin image"),
                tr(str(error))
            )

    def create_pin(self, pixmap, title):

        if len(self._pinned_windows) >= 10:

            QMessageBox.information(
                self,
                tr("MoonShot"),
                tr("Close a pinned image first. "
                "Maximum: 10 pinned windows.")
            )

            return

        window = PinnedImageWindow(
            pixmap, title
        )

        self._pinned_windows.append(window)

        window.destroyed.connect(
            lambda obj=None, w=window:
                self.remove_pin(w)
        )

        screen = QGuiApplication.screenAt(
            QCursor.pos()
        )

        if screen is None:

            screen = QApplication.primaryScreen()

        if screen is not None:

            geometry = screen.availableGeometry()

            offset = (
                len(self._pinned_windows) - 1
            ) * 22

            x = (
                geometry.center().x()
                - window.width() // 2
                + offset
            )

            y = (
                geometry.center().y()
                - window.height() // 2
                + offset
            )

            window.move(
                max(geometry.left(), x),
                max(geometry.top(), y)
            )

        window.show()

        window.raise_()

    def remove_pin(self, window):

        self._pinned_windows = [
            item
            for item in self._pinned_windows
            if item is not window
        ]

    def close_all_pins(self):

        for window in list(
            self._pinned_windows
        ):

            window.close()

    # ======================================
    # APPLICATION EXIT
    # ======================================

    def closeEvent(self, event):

        super().closeEvent(event)

        if event.isAccepted():

            self.close_all_pins()

            if self._color_panel is not None:

                self._color_panel.close()
