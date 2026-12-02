from ui.localization import tr
from ui.presentation import tool_header
import ctypes
from ctypes import wintypes

import math
import os
import sys
import mss

from PySide6.QtCore import (
    Qt, QRect, QTimer, QSize
)

from PySide6.QtGui import (
    QImage, QPixmap, QShortcut, QKeySequence
)

from PySide6.QtWidgets import (
    QApplication, QDialog,
    QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox,
    QFrame, QGridLayout, QMessageBox,
    QToolBar
)


from ui.icons import icon_label, make_icon, set_button_icon



# -------------------------------------------
# MONITOR UTILITIES
# -------------------------------------------

def screen_key(screen):

    geometry = screen.geometry()

    return (
        screen.name(),
        geometry.x(),
        geometry.y(),
        geometry.width(),
        geometry.height()
    )


def resolve_screen(key):

    for screen in QApplication.screens():

        if screen_key(screen) == key:

            return screen

    raise RuntimeError(
        "The selected monitor is no longer available. "
        "Choose it again."
    )


def screen_pixmap(screen):

    pixmap = screen.grabWindow(0)

    if pixmap.isNull():

        raise RuntimeError(
            "Screen capture failed."
        )

    pixmap.setDevicePixelRatio(1)

    return pixmap


# -------------------------------------------
# DESKTOP CAPTURE
# -------------------------------------------

def grab_desktop(bounds=None):

    with mss.MSS() as session:

        monitor = dict(session.monitors[0])

        if bounds is not None:

            left, top, right, bottom = bounds

            left = max(
                left,
                monitor["left"]
            )

            top = max(
                top,
                monitor["top"]
            )

            right = min(
                right,
                monitor["left"] + monitor["width"]
            )

            bottom = min(
                bottom,
                monitor["top"] + monitor["height"]
            )

            if right <= left or bottom <= top:

                raise RuntimeError(
                    "The window is outside the visible desktop."
                )

            monitor = {
                "left": left,
                "top": top,
                "width": right - left,
                "height": bottom - top
            }

        shot = session.grab(monitor)

        image = QImage(
            shot.rgb,
            shot.width,
            shot.height,
            shot.width * 3,
            QImage.Format.Format_RGB888
        ).copy()

    if image.isNull():

        raise RuntimeError(
            "Desktop capture failed."
        )

    return QPixmap.fromImage(image)


# -------------------------------------------
# WINDOWS API
# -------------------------------------------

class Windows:

    def __init__(self):

        if sys.platform != "win32":

            raise RuntimeError(
                "Window capture is available on Windows only."
            )

        self.u = ctypes.WinDLL(
            "user32",
            use_last_error=True
        )

        self.d = ctypes.WinDLL("dwmapi")

        H = wintypes.HWND

        self.callback_type = ctypes.WINFUNCTYPE(
            wintypes.BOOL,
            H,
            wintypes.LPARAM
        )

        specs = {
            "EnumWindows": (
                [self.callback_type, wintypes.LPARAM],
                wintypes.BOOL
            ),

            "IsWindow": (
                [H], wintypes.BOOL
            ),

            "IsWindowVisible": (
                [H], wintypes.BOOL
            ),

            "IsIconic": (
                [H], wintypes.BOOL
            ),

            "GetWindowTextLengthW": (
                [H], ctypes.c_int
            ),

            "GetWindowTextW": (
                [H, wintypes.LPWSTR, ctypes.c_int],
                ctypes.c_int
            ),

            "GetWindowThreadProcessId": (
                [H, ctypes.POINTER(wintypes.DWORD)],
                wintypes.DWORD
            ),

            "GetForegroundWindow": (
                [], H
            ),

            "SetForegroundWindow": (
                [H], wintypes.BOOL
            ),

            "GetWindowRect": (
                [H, ctypes.POINTER(wintypes.RECT)],
                wintypes.BOOL
            )
        }

        for name, (args, result) in specs.items():

            function = getattr(self.u, name)

            function.argtypes = args
            function.restype = result

        self.d.DwmGetWindowAttribute.argtypes = [
            H,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD
        ]

        self.d.DwmGetWindowAttribute.restype = (
            ctypes.c_long
        )

    def pid(self, hwnd):

        pid = wintypes.DWORD()

        self.u.GetWindowThreadProcessId(
            hwnd,
            ctypes.byref(pid)
        )

        return pid.value

    def visible(self, hwnd):

        if not (
            self.u.IsWindow(hwnd)
            and self.u.IsWindowVisible(hwnd)
        ):

            return False

        if self.u.IsIconic(hwnd):

            return False

        cloaked = wintypes.DWORD()

        result = self.d.DwmGetWindowAttribute(
            hwnd,
            14,
            ctypes.byref(cloaked),
            ctypes.sizeof(cloaked)
        )

        return (
            result != 0
            or not cloaked.value
        )

    def list(self):

        result = []

        @self.callback_type
        def visit(hwnd, _):

            if (
                self.visible(hwnd)
                and self.pid(hwnd) != os.getpid()
            ):

                size = self.u.GetWindowTextLengthW(
                    hwnd
                )

                if size > 0:

                    buffer = ctypes.create_unicode_buffer(
                        size + 1
                    )

                    self.u.GetWindowTextW(
                        hwnd,
                        buffer,
                        size + 1
                    )

                    if buffer.value.strip():

                        result.append((
                            buffer.value.strip(),
                            int(hwnd),
                            self.pid(hwnd)
                        ))

            return True

        if not self.u.EnumWindows(visit, 0):

            raise ctypes.WinError(
                ctypes.get_last_error()
            )

        return sorted(
            result,
            key=lambda item: item[0].casefold()
        )

    def check(self, target):

        hwnd, pid = target

        if (
            not self.visible(hwnd)
            or self.pid(hwnd) != pid
        ):

            raise RuntimeError(
                "The selected window was closed, "
                "hidden or minimized."
            )

        return hwnd

    def activate(self, target):

        self.u.SetForegroundWindow(
            self.check(target)
        )

    def capture(self, target):

        hwnd = self.check(target)

        if self.u.GetForegroundWindow() != hwnd:

            raise RuntimeError(
                "The selected window is not active. "
                "Try again with a 3 or 5 second delay "
                "and click that window."
            )

        rect = wintypes.RECT()

        result = self.d.DwmGetWindowAttribute(
            hwnd,
            9,
            ctypes.byref(rect),
            ctypes.sizeof(rect)
        )

        if result != 0:

            if not self.u.GetWindowRect(
                hwnd, ctypes.byref(rect)
            ):

                raise RuntimeError(
                    "Cannot read the window bounds."
                )

        return grab_desktop((
            rect.left,
            rect.top,
            rect.right,
            rect.bottom
        ))


# -------------------------------------------
# ADVANCED CAPTURE INTERFACE
# -------------------------------------------

class CaptureDialog(QDialog):

    MODES = [
        (
            "region",
            "Region",
            "Select an area and annotate"
        ),

        (
            "screen",
            "Fullscreen",
            "Capture one display"
        ),

        (
            "window",
            "Window",
            "Capture a visible application"
        ),

        (
            "all",
            "All monitors",
            "Capture the virtual desktop"
        ),

        (
            "repeat",
            "Repeat region",
            "New image of the last area"
        )
    ]

    def __init__(self, parent, last_region, mode="region"):

        super().__init__(parent)

        self.setWindowTitle(
            "MoonShot | Advanced Capture"
        )

        self.setMinimumWidth(530)

        self.mode = mode

        self.buttons = {}

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            20, 18, 20, 18
        )

        layout.setSpacing(12)

        # Header

        self.setWindowIcon(make_icon("camera"))
        title = QLabel("Advanced Capture")

        title.setObjectName("title")

        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(icon_label(title, "camera", size=22))

        hint = QLabel(
            "Capture exactly what you need."
        )

        hint.setObjectName("muted")

        hint.setWordWrap(True)
        titles.addWidget(hint)
        layout.addWidget(tool_header(titles))

        # Capture modes

        grid = QGridLayout()

        grid.setSpacing(8)

        for index, (key, name, desc) in enumerate(
            self.MODES
        ):

            button = QPushButton(
                name + "\n" + desc
            )
            button.setObjectName("captureMode")

            set_button_icon(button, "history" if key == "repeat" else key)
            button.setCheckable(True)
            button.setMinimumHeight(65)

            button.clicked.connect(
                lambda checked=False, k=key:
                    self.select(k)
            )

            self.buttons[key] = button

            grid.addWidget(
                button,
                index // 2,
                index % 2,
                1,
                2 if key == "repeat" else 1
            )

        self.buttons["repeat"].setEnabled(
            last_region is not None
        )

        layout.addLayout(grid)

        # Capture settings

        card = QFrame()

        card.setObjectName("card")

        form = QVBoxLayout(card)

        # Monitor selector

        monitor_label = QLabel("DISPLAY")
        monitor_label.setObjectName("section")
        self.monitor_label = icon_label(monitor_label, "screen")

        self.monitor = QComboBox()

        for index, screen in enumerate(
            QApplication.screens(), 1
        ):

            geometry = screen.geometry()

            ratio = screen.devicePixelRatio()

            primary = (
                screen == QApplication.primaryScreen()
            )

            width = round(
                geometry.width() * ratio
            )

            height = round(
                geometry.height() * ratio
            )

            text = f"{index} · {screen.name()} · {width} × {height}"

            if primary:

                text += " · " + tr("Primary")

            self.monitor.addItem(
                make_icon("screen"),
                text,
                screen_key(screen)
            )

            if primary:

                self.monitor.setCurrentIndex(
                    self.monitor.count() - 1
                )

        form.addWidget(self.monitor_label)

        form.addWidget(self.monitor)

        # Window selector

        window_label = QLabel("APPLICATION WINDOW")
        window_label.setObjectName("section")
        self.window_label = icon_label(window_label, "window")

        self.window = QComboBox()
        self.window.setProperty("literalItems", True)

        self.window_error = ""

        try:

            for name, hwnd, pid in Windows().list():

                self.window.addItem(
                    make_icon("window"),
                    name[:120],
                    (hwnd, pid)
                )

        except Exception as error:

            self.window_error = str(error)

        form.addWidget(self.window_label)

        form.addWidget(self.window)

        # Capture delay

        delay_label = QLabel("CAPTURE DELAY")

        delay_label.setObjectName("section")

        form.addWidget(icon_label(delay_label, "clock"))

        self.delay = QComboBox()

        for seconds in (0, 1, 3, 5, 10):

            self.delay.addItem(
                make_icon("bolt" if seconds == 0 else "clock"),
                "Instant"
                if seconds == 0
                else tr("{seconds} seconds").format(seconds=seconds),
                seconds
            )

        form.addWidget(self.delay)

        self.description = QLabel()

        self.description.setObjectName("muted")

        self.description.setWordWrap(True)

        form.addWidget(self.description)

        layout.addWidget(card)

        # Bottom buttons

        row = QHBoxLayout()

        cancel = QPushButton("Cancel")
        set_button_icon(cancel, "close")

        cancel.clicked.connect(self.reject)

        row.addWidget(cancel)

        self.start = QPushButton(
            "Start capture"
        )
        set_button_icon(self.start, "camera", "#171225")

        self.start.setObjectName("primary")

        self.start.clicked.connect(
            self.accept
        )

        row.addWidget(self.start, 1)

        layout.addLayout(row)

        self.select(mode)

    def select(self, mode):

        self.mode = mode

        for key, button in self.buttons.items():

            button.setChecked(key == mode)

        monitor = mode in (
            "region", "screen"
        )

        window = mode == "window"

        self.monitor_label.setVisible(monitor)
        self.monitor.setVisible(monitor)

        self.window_label.setVisible(window)
        self.window.setVisible(window)

        self.start.setEnabled(
            (
                not monitor
                or self.monitor.count() > 0
            )
            and (
                not window
                or self.window.count() > 0
            )
        )

        if (
            window
            and self.delay.currentData() == 0
        ):

            self.delay.setCurrentIndex(2)

        descriptions = {

            "region": (
                "The screen freezes after the delay. "
                "Select and edit an area in Quick Editor."
            ),

            "screen": (
                "Capture the selected display "
                "at its native pixel resolution."
            ),

            "window": (
                "Keep the chosen window visible and active. "
                "Overlapping content may appear."
                if self.window.count()
                else (
                    self.window_error
                    or "No visible application windows found."
                )
            ),

            "all": (
                "Capture all connected displays "
                "in one image."
            ),

            "repeat": (
                "Capture a fresh image of the last region, "
                "without previous annotations. "
                "Check for private content before sharing."
            )
        }

        self.description.setText(
            descriptions[mode]
        )

    def options(self):

        return (
            self.mode,
            self.monitor.currentData(),
            self.window.currentData(),
            self.delay.currentData()
        )


# -------------------------------------------
# MAIN APPLICATION INTEGRATION
# -------------------------------------------

class AdvancedCaptureMixin:

    def build_interface(self):

        super().build_interface()

        self._last_region = None

        self._region_screen_key = None

        buttons = [
            button
            for button in self.findChildren(QPushButton)

            if (
                button.text()
                .strip()
                .replace("&", "")
                .casefold() == "capture"

                and not button.isEnabled()
            )
        ]

        if buttons:

            button = buttons[0]

            button.setObjectName(
                "navigation"
            )

            button.setEnabled(True)

            button.style().unpolish(button)

            button.style().polish(button)

        else:

            toolbar = QToolBar(
                "Capture", self
            )

            toolbar.setMovable(False)

            self.addToolBar(
                Qt.ToolBarArea.TopToolBarArea,
                toolbar
            )

            button = QPushButton(
                "Advanced capture",
                toolbar
            )

            set_button_icon(button, "camera")
            toolbar.addWidget(button)

        button.clicked.connect(
            self.open_advanced_capture
        )

        self._advanced_shortcut = QShortcut(
            QKeySequence("Ctrl+Shift+A"),
            self
        )

        self._advanced_shortcut.activated.connect(
            self.open_advanced_capture
        )

    # ---------------------------------------
    # OPEN CAPTURE PANEL
    # ---------------------------------------

    def open_advanced_capture(self, checked=False, *, mode="region"):

        if getattr(
            self, "capture_busy", False
        ):

            return

        dialog = CaptureDialog(
            self,
            self._last_region,
            mode,
        )

        if not dialog.exec():

            return

        mode, screen, window, delay = (
            dialog.options()
        )

        self.capture_busy = True

        self.hide()

        try:

            if mode == "window":

                Windows().activate(window)

        except Exception as error:

            self._advanced_error(error)

            return

        QTimer.singleShot(
            max(400, int(delay) * 1000),

            lambda: self._run_advanced_capture(
                mode, screen, window
            )
        )

    def _advanced_error(self, error):

        self.restore_window()

        QMessageBox.warning(
            self,
            tr("MoonShot Capture"),
            tr(str(error))
        )

    # ---------------------------------------
    # EXECUTE CAPTURE
    # ---------------------------------------

    def _run_advanced_capture(
        self, mode, screen, window
    ):

        try:

            if mode == "region":

                self.open_region_selector(screen)

                return

            elif mode == "screen":

                pixmap = screen_pixmap(
                    resolve_screen(screen)
                )

            elif mode == "all":

                pixmap = grab_desktop()

            elif mode == "window":

                pixmap = Windows().capture(window)

            elif mode == "repeat":

                if self._last_region is None:

                    raise RuntimeError(
                        "No previous region."
                    )

                key, rect, size = self._last_region

                pixmap = screen_pixmap(
                    resolve_screen(key)
                )

                if (
                    pixmap.size() != size
                    or not pixmap.rect().contains(rect)
                ):

                    raise RuntimeError(
                        "Display resolution has changed. "
                        "Select a new region."
                    )

                pixmap = pixmap.copy(rect)

            else:

                raise RuntimeError(
                    "Unknown capture mode."
                )

            self.restore_window()

            self.process_capture(pixmap)

        except Exception as error:

            self._advanced_error(error)

    # ---------------------------------------
    # REGION SELECTOR
    # ---------------------------------------

    def open_region_selector(
        self, screen=None
    ):

        from ui.region_selector import (
            RegionSelector
        )

        selector = None

        try:

            display = (
                resolve_screen(screen)
                if screen is not None
                else QApplication.primaryScreen()
            )

            if display is None:

                raise RuntimeError(
                    "No screen found."
                )

            screenshot = screen_pixmap(display)

            self._region_screen_key = (
                screen_key(display)
            )

            self._region_pixel_size = QSize(
                screenshot.size()
            )

            selector = RegionSelector(
                screenshot, display
            )

            self.region_selector = selector

            selector.finished.connect(
                self.region_finished
            )

            selector.winId()

            if selector.windowHandle() is not None:

                selector.windowHandle().setScreen(
                    display
                )

            selector.setGeometry(
                display.geometry()
            )

            selector.showFullScreen()

            selector.raise_()

            selector.activateWindow()

            selector.setFocus()

        except Exception as error:

            if selector is not None:

                try:

                    selector.finished.disconnect(
                        self.region_finished
                    )

                except (RuntimeError, TypeError):

                    pass

                selector.hide()

                selector.deleteLater()

            self.region_selector = None

            self._advanced_error(error)

    # ---------------------------------------
    # REMEMBER LAST REGION
    # ---------------------------------------

    def region_finished(self, result):

        selector = self.region_selector

        if (
            result is not None
            and selector is not None
            and self._region_screen_key is not None
        ):

            rect = QRect(
                selector.selection
            ).intersected(
                selector.rect()
            )

            if (
                not rect.isEmpty()
                and selector.width()
                and selector.height()
            ):

                size = self._region_pixel_size

                sx = (
                    size.width()
                    / selector.width()
                )

                sy = (
                    size.height()
                    / selector.height()
                )

                x = math.floor(rect.x() * sx)

                y = math.floor(rect.y() * sy)

                right = min(
                    size.width(),
                    math.ceil(
                        (rect.x() + rect.width()) * sx
                    )
                )

                bottom = min(
                    size.height(),
                    math.ceil(
                        (rect.y() + rect.height()) * sy
                    )
                )

                if right > x and bottom > y:

                    self._last_region = (
                        self._region_screen_key,

                        QRect(
                            x, y,
                            right - x,
                            bottom - y
                        ),

                        QSize(size)
                    )

        self._region_screen_key = None

        super().region_finished(result)
