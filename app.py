import sys
import sqlite3

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths, Qt, QTimer

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFileDialog,
    QMessageBox, QScrollArea, QStackedWidget
)

from ui.icons import app_icon, icon_label, make_icon, set_button_icon
from ui.localization import Localization, display_text, tr
from ui.presentation import NavigationButton, Presentation, fade_in
from ui.region_selector import RegionSelector
from core.capture import ScreenCapture
from core.history import CaptureHistory, IMAGE_FORMATS, write_pixmap
from core.preferences import VERSION, data_directory, preference, save_directory


class BaseMoonShot(QMainWindow):

    def __init__(self):

        super().__init__()

        application = QApplication.instance()
        self.presentation = application.presentation
        self.localization = application.localization
        self.history = CaptureHistory()
        self.history_cleanup = QTimer(self, interval=3600000)
        self.history_cleanup.timeout.connect(self.prune_history)
        self.history_cleanup.start()
        QTimer.singleShot(0, self.prune_history)
        self.pages = {}
        self.navigation = {}

        self.setWindowTitle(
            f"MoonShot - {VERSION}"
        )

        self.resize(1150, 750)

        self.setMinimumSize(820, 540)

        self.last_capture = None

        self.region_selector = None

        self.capture_busy = False

        self.build_interface()

    def label(self, text, style=None):

        label = QLabel(text)

        if style:
            label.setObjectName(style)

        return label

    def build_interface(self):

        root = QWidget()

        self.setCentralWidget(root)

        layout = QHBoxLayout(root)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(
            self.build_sidebar()
        )

        self.workspace = QStackedWidget()
        self.workspace.setContentsMargins(30, 26, 30, 22)
        layout.addWidget(self.workspace, 1)

        content = QWidget()

        self.content_layout = QVBoxLayout(content)

        self.content_layout.setContentsMargins(
            0, 0, 0, 0
        )

        self.content_layout.setSpacing(18)

        home = QScrollArea()
        home.setObjectName("homeScroll")
        home.setFrameShape(QFrame.Shape.NoFrame)
        home.setWidgetResizable(True)
        home.setWidget(content)
        self.workspace.addWidget(home)
        self.pages["home"] = home

        self.build_home()

    def show_page(self, name):
        if name not in self.pages:
            if name == "history":
                from ui.history import HistoryPage
                page = HistoryPage(self)
            else:
                from ui.settings_page import SettingsPage
                page = SettingsPage(self)
            self.workspace.addWidget(page)
            self.pages[name] = page
        page = self.pages[name]
        changed = self.workspace.currentWidget() is not page
        self.workspace.setCurrentWidget(page)
        for key, button in self.navigation.items():
            button.setChecked(key == name)
        if changed and name != "settings":
            fade_in(page)
        return page

    def build_sidebar(self):

        sidebar = QFrame()

        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(190)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(
            16, 28, 16, 22
        )

        layout.setSpacing(8)

        brand = QHBoxLayout()
        brand.setSpacing(9)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(32, 32))
        brand.addWidget(logo)
        brand.addWidget(self.label("MoonShot", "logo"), 1)
        layout.addLayout(brand)
        layout.addSpacing(22)
        layout.addWidget(self.label("WORKSPACE", "sectionLabel"))

        for key, name, icon, callback in (
            ("home", "Home", "home", lambda: self.show_page("home")),
            ("capture", "Capture", "camera", self.open_advanced_capture),
            ("editor", "Editor", "pen", self.open_image_editor),
            ("recording", "Recording", "record", self.open_screen_recorder),
            ("history", "History", "history", lambda: self.show_page("history")),
        ):
            button = self.navigation_button(name, icon, callback)
            if key in ("home", "history"):
                self.navigation[key] = button
                button.setCheckable(True)
                button.setChecked(key == "home")
            layout.addWidget(button)

        layout.addStretch()
        divider = QFrame()
        divider.setObjectName("sidebarDivider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        button = self.navigation_button("Settings", "settings", lambda: self.show_page("settings"))
        button.setCheckable(True)
        self.navigation["settings"] = button
        layout.addWidget(button)

        return sidebar

    def navigation_button(self, title, icon, callback):
        button = NavigationButton(title)
        button.setMinimumHeight(40)
        set_button_icon(button, icon)
        button.clicked.connect(lambda _: callback())
        return button

    def create_card(
        self,
        icon,
        title,
        description,
        button_text,
        command,
        *,
        featured=False,
    ):

        card = QFrame()

        card.setObjectName("featuredCapture" if featured else "captureTile")

        layout = QVBoxLayout(card)

        margins = (26, 24, 26, 24) if featured else (16, 11, 16, 11)
        layout.setContentsMargins(*margins)

        layout.setSpacing(8)

        title_widget = self.label(title, "featureTitle" if featured else "tileTitle")
        title_widget.setWordWrap(True)
        if featured:
            emblem = QFrame()
            emblem.setObjectName("captureEmblem")
            emblem.setFixedSize(64, 64)
            emblem_layout = QVBoxLayout(emblem)
            emblem_layout.setContentsMargins(0, 0, 0, 0)
            glyph = QLabel()
            glyph._refresh_theme_icon = lambda: glyph.setPixmap(make_icon(icon, "#A78BFA").pixmap(34, 34))
            glyph._refresh_theme_icon()
            emblem_layout.addWidget(glyph, alignment=Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(emblem)
            layout.addStretch(1)
            layout.addWidget(title_widget)
        else:
            layout.addWidget(icon_label(title_widget, icon, size=18))

        description_label = self.label(
            description,
            "subtitle" if featured else "muted"
        )

        description_label.setWordWrap(True)

        layout.addWidget(description_label)

        if featured:
            layout.addStretch(1)

        button = QPushButton(button_text)
        button.setObjectName("capturePrimary" if featured else "captureSecondary")
        set_button_icon(button, "arrow_right")
        button.clicked.connect(command)
        layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)

        return card

    def build_home(self):

        header = QHBoxLayout()
        heading = self.label("Quick capture", "heading")
        heading.setWordWrap(True)
        header.addWidget(heading, 1)
        history = QPushButton("Open history")
        history.setObjectName("captureSecondary")
        set_button_icon(history, "history")
        history.clicked.connect(lambda: self.show_page("history"))
        header.addWidget(history)
        self.content_layout.addLayout(header)

        grid = QGridLayout()

        grid.setSpacing(14)

        grid.setColumnStretch(0, 5)
        grid.setColumnStretch(1, 4)

        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)
        grid.setRowStretch(2, 1)

        cards = [

            self.create_card(
                "region",
                "Capture Region",
                "Select a specific area of your screen.",
                "Capture region",
                self.capture_region,
                featured=True,
            ),

            self.create_card(
                "screen",
                "Full Screen",
                "Capture your primary display.",
                "Capture screen",
                self.capture_screen
            ),

            self.create_card(
                "window",
                "Capture Window",
                "Capture a specific application window.",
                "Choose a window", lambda: self.open_advanced_capture(mode="window")
            ),

            self.create_card(
                "record",
                "Record Screen",
                "Record your screen as a video.",
                "Start setup",
                self.open_screen_recorder
            )

        ]

        grid.addWidget(cards[0], 0, 0, 3, 1)
        for index, card in enumerate(cards[1:]):
            grid.addWidget(card, index, 1)

        self.content_layout.addLayout(grid, 1)

        footer = QFrame()

        footer.setObjectName("workspaceFooter")

        footer_layout = QHBoxLayout(footer)

        footer_layout.setContentsMargins(
            18, 12, 18, 12
        )

        self.status = self.label(
            "● Ready to capture",
            "muted"
        )

        self.status.setStyleSheet(
            "color: #58D6A0;"
        )

        footer_layout.addWidget(self.status)

        footer_layout.addStretch()

        footer_layout.addWidget(
            icon_label(self.label("Local processing", "muted"), "lock")
        )

        self.content_layout.addWidget(footer)

    # Восстановление главного окна

    def restore_window(self):

        self.show()
        self.raise_()
        self.activateWindow()

        self.capture_busy = False

    # Захват полного экрана


    def open_image_editor(self):

        from pages.image_editor import ImageEditor

        if not hasattr(self, "image_editor"):

            self.image_editor = ImageEditor(
                self,
                capture_provider=lambda: self.last_capture
            )

        self.image_editor.show()
        self.image_editor.raise_()
        self.image_editor.activateWindow()

        QTimer.singleShot(
            50,
            self.image_editor.canvas.fit_image
        )

    def closeEvent(self, event):

        editor = getattr(self, "image_editor", None)

        if editor is not None:

            if editor.isVisible() and not editor.close():

                event.ignore()
                return

        super().closeEvent(event)

    def capture_screen(self):

        if self.capture_busy:
            return

        self.capture_busy = True

        self.hide()

        QTimer.singleShot(
            350,
            self.take_screenshot
        )

    def take_screenshot(self):

        try:

            screenshot = (
                ScreenCapture.capture_fullscreen()
            )

        except Exception as error:

            self.restore_window()

            QMessageBox.warning(
                self,
                tr("Capture error"),
                tr(str(error))
            )

            return

        self.restore_window()

        self.process_capture(screenshot)

    # Захват выделенной области

    def capture_region(self):

        if self.capture_busy:
            return

        self.capture_busy = True

        self.hide()

        QTimer.singleShot(
            350,
            self.open_region_selector
        )

    def open_region_selector(self):

        try:

            screen = QApplication.primaryScreen()

            if screen is None:

                raise RuntimeError(
                    "No display detected."
                )

            screenshot = (
                ScreenCapture.capture_fullscreen()
            )

            self.region_selector = RegionSelector(
                screenshot,
                screen
            )

            self.region_selector.finished.connect(
                self.region_finished
            )

            self.region_selector.showFullScreen()

            self.region_selector.raise_()

            self.region_selector.activateWindow()

            self.region_selector.setFocus()

        except Exception as error:

            if self.region_selector is not None:

                selector = self.region_selector

                self.region_selector = None

                selector.blockSignals(True)
                selector.hide()
                selector.deleteLater()

            self.restore_window()

            QMessageBox.warning(
                self,
                tr("Capture error"),
                tr(str(error))
            )


    def region_finished(self, result):

        self.region_selector = None

        self.restore_window()

        if result is None:

            display_text(self.status, "Capture cancelled")

            return

        screenshot, action = result

        if action == "copy":
            self.last_capture = screenshot
            ScreenCapture.copy_to_clipboard(screenshot)
            display_text(self.status, "Copied {width} × {height} px",
                         width=screenshot.width(), height=screenshot.height())
            self.add_capture(screenshot)
        else:
            self.process_capture(screenshot)

    def add_capture(self, screenshot=None, path=None, kind="image"):
        try:
            if screenshot is not None:
                self.history.remember_image(screenshot, path)
            else:
                self.history.remember_file(path, kind)
        except (OSError, sqlite3.Error) as error:
            self.tray_notify("Capture History", str(error))
            display_text(self.status, "Could not update capture history.")
        else:
            page = self.pages.get("history")
            if page is not None and page.isVisible():
                page.refresh()

    def prune_history(self):
        try:
            removed = self.history.prune()
        except (OSError, sqlite3.Error) as error:
            self.tray_notify("Capture History", str(error))
            return
        page = self.pages.get("history")
        if removed and page is not None and page.isVisible():
            page.refresh()

    def process_capture(self, screenshot):
        self.last_capture = screenshot
        if preference("capture/copy"):
            ScreenCapture.copy_to_clipboard(screenshot)

        display_text(self.status, "Captured {width} × {height} px",
                     width=screenshot.width(), height=screenshot.height())
        filename = datetime.now().strftime("MoonShot_%Y-%m-%d_%H-%M-%S")
        format_name = preference("capture/format")
        extension, default_filter = IMAGE_FORMATS.get(format_name, IMAGE_FORMATS["PNG"])
        folder = save_directory("capture/folder", QStandardPaths.StandardLocation.PicturesLocation)
        path, selected_filter = QFileDialog.getSaveFileName(
            self, tr("Save screenshot"), str(folder / (filename + extension)),
            ";;".join(filter_name for _, filter_name in IMAGE_FORMATS.values()), default_filter
        )
        if path:
            destination = Path(path)
            format_name = next(
                (name for name, (suffix, _) in IMAGE_FORMATS.items()
                 if destination.suffix.lower() == suffix or name == "JPEG" and destination.suffix.lower() == ".jpeg"),
                None
            )
            if format_name is None:
                format_name = next(name for name, (_, filter_name) in IMAGE_FORMATS.items()
                                   if filter_name == (selected_filter or default_filter))
                destination = destination.with_suffix(IMAGE_FORMATS[format_name][0])
                if destination.exists() and QMessageBox.question(
                    self, tr("File exists"), tr("Replace the existing file?"),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                ) != QMessageBox.StandardButton.Yes:
                    self.add_capture(screenshot)
                    return
            try:
                write_pixmap(screenshot, destination, format_name)
                display_text(self.status, "Screenshot saved")
                self.add_capture(screenshot, destination)
                return
            except OSError as error:
                QMessageBox.warning(self, tr("Save error"), tr(str(error)))
        self.add_capture(screenshot)



from ui.advanced_capture import AdvancedCaptureMixin


from ui.system_tray import SystemTrayMixin


from ui.desktop_tools import DesktopToolsMixin


from ui.recording_tools import RecordingToolsMixin


class MoonShot(
    RecordingToolsMixin, 
    DesktopToolsMixin, 
    SystemTrayMixin,
    AdvancedCaptureMixin,
    BaseMoonShot
):
    pass


def main():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication(sys.argv)
    app.setApplicationName("MoonShot")
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())
    app.presentation = Presentation(app)
    app.localization = Localization(app)
    try:
        lock = QLockFile(str(data_directory() / "moonpixel.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            if "--tray" not in sys.argv:
                message = ("MoonShot is already running." if lock.error() == QLockFile.LockError.LockFailedError
                           else "Unable to lock the MoonShot data directory.")
                QMessageBox.information(None, tr("MoonShot"), tr(message))
            return 0
        window = MoonShot()
    except (OSError, sqlite3.Error) as error:
        QMessageBox.critical(None, tr("MoonShot"), tr(str(error)))
        return 1

    window.setWindowIcon(app.windowIcon())
    window.startup_show()
    window.destroyed.connect(app.quit)
    window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
