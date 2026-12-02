import ctypes
import os
import sys
import subprocess

from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import (
    Qt, QTimer,
    QAbstractNativeEventFilter, QSignalBlocker
)

from PySide6.QtGui import QCursor, QGuiApplication, QKeySequence

from PySide6.QtWidgets import (
    QApplication, QSystemTrayIcon,
    QMenu, QMessageBox
)

from core.preferences import DEFAULT_HOTKEYS, preference, settings
from ui.icons import app_icon, make_icon
from ui.localization import display_text, tr
from ui.presentation import Toast
from ui.advanced_capture import (
    Windows, screen_key
)


# ==========================================
# WINDOWS HOTKEYS
# ==========================================

WM_HOTKEY = 0x0312

MOD_NOREPEAT = 0x4000


def windows_hotkey(text):
    sequence = QKeySequence.fromString(text, QKeySequence.SequenceFormat.PortableText)
    if sequence.count() != 1:
        raise ValueError(tr("Enter one key combination per action."))
    combination = sequence[0]
    key = combination.key()
    qt_modifiers = combination.keyboardModifiers()
    modifier_map = {
        Qt.KeyboardModifier.AltModifier: 1,
        Qt.KeyboardModifier.ControlModifier: 2,
        Qt.KeyboardModifier.ShiftModifier: 4,
        Qt.KeyboardModifier.MetaModifier: 8,
    }
    if qt_modifiers & Qt.KeyboardModifier.KeypadModifier:
        raise ValueError(tr("Numeric keypad shortcuts are unavailable."))
    modifiers = sum(native for flag, native in modifier_map.items() if qt_modifiers & flag)
    special = {
        Qt.Key.Key_Print: 0x2C, Qt.Key.Key_Space: 0x20, Qt.Key.Key_Insert: 0x2D,
        Qt.Key.Key_Delete: 0x2E, Qt.Key.Key_Home: 0x24, Qt.Key.Key_End: 0x23,
        Qt.Key.Key_PageUp: 0x21, Qt.Key.Key_PageDown: 0x22, Qt.Key.Key_Left: 0x25,
        Qt.Key.Key_Up: 0x26, Qt.Key.Key_Right: 0x27, Qt.Key.Key_Down: 0x28,
    }
    if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
        native_key = 0x70 + key - Qt.Key.Key_F1
    elif Qt.Key.Key_A <= key <= Qt.Key.Key_Z or Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
        native_key = int(key)
        if not modifiers:
            raise ValueError(tr("Add a modifier to letter and number shortcuts."))
    else:
        native_key = special.get(key)
    if native_key is None:
        raise ValueError(tr("This key is unavailable for global shortcuts."))
    if not modifiers and key != Qt.Key.Key_Print and not Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
        raise ValueError(tr("Add a modifier to this shortcut."))
    return modifiers, native_key


class GlobalHotkeys(QAbstractNativeEventFilter):

    def __init__(self, owner):

        super().__init__()

        self.owner = owner
        self.registered = {}

        self.app = QApplication.instance()

        self.user32 = ctypes.WinDLL(
            "user32",
            use_last_error=True
        )

        self.user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT
        ]

        self.user32.RegisterHotKey.restype = (
            wintypes.BOOL
        )

        self.user32.UnregisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int
        ]

        self.user32.UnregisterHotKey.restype = (
            wintypes.BOOL
        )

        self.app.installNativeEventFilter(self)

        self.closed = False

    def register(
        self, identifier, modifiers, key, callback
    ):

        if identifier in self.registered:

            return False

        success = self.user32.RegisterHotKey(
            None,
            identifier,
            modifiers | MOD_NOREPEAT,
            key
        )

        if success:

            self.registered[identifier] = callback

            return True

        return False

    def unregister(self, identifier):

        if identifier in self.registered:

            self.user32.UnregisterHotKey(
                None, identifier
            )

            self.registered.pop(identifier, None)

    def nativeEventFilter(
        self, event_type, message
    ):

        if bytes(event_type) in (
            b"windows_generic_MSG",
            b"windows_dispatcher_MSG"
        ):

            msg = wintypes.MSG.from_address(
                int(message)
            )

            if msg.message == WM_HOTKEY:

                identifier = int(msg.wParam)

                callback = self.registered.get(
                    identifier
                )

                if callback is not None:

                    QTimer.singleShot(
                        0, callback
                    )

                    return True, 0

        return False, 0

    def clear(self):

        for identifier in list(
            self.registered
        ):

            self.unregister(identifier)

    def close(self):

        if self.closed:
            return

        self.clear()

        self.app.removeNativeEventFilter(self)

        self.closed = True


# ==========================================
# MOONSHOT ICON
# ==========================================

RUN_KEY = (
    r"Software\Microsoft\Windows"
    r"\CurrentVersion\Run"
)


def autostart_enabled():

    if sys.platform != "win32":
        return False

    import winreg

    try:

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY
        ) as key:

            winreg.QueryValueEx(
                key, "MoonPixel"
            )

            return True

    except OSError:

        return False


def startup_command():

    # Поддержка будущего EXE.

    if getattr(sys, "frozen", False):

        return subprocess.list2cmdline([
            sys.executable,
            "--tray"
        ])

    # Запуск проекта из виртуального окружения.

    root = Path(__file__).resolve().parent.parent

    app_path = root / "app.py"

    if not app_path.is_file():

        raise FileNotFoundError(
            "app.py was not found."
        )

    executable = Path(sys.executable)

    pythonw = executable.with_name(
        "pythonw.exe"
    )

    if pythonw.is_file():

        executable = pythonw

    command = (
        "import os, sys, runpy; "
        f"os.chdir({str(root)!r}); "
        f"sys.path.insert(0, {str(root)!r}); "
        f"runpy.run_path({str(app_path)!r}, "
        "run_name='__main__')"
    )

    return subprocess.list2cmdline([
        str(executable),
        "-c",
        command,
        "--tray"
    ])


def set_autostart(enabled):

    import winreg

    if enabled:

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY,
            0,
            winreg.KEY_SET_VALUE
        ) as key:

            winreg.SetValueEx(
                key,
                "MoonPixel",
                0,
                winreg.REG_SZ,
                startup_command()
            )

    else:

        try:

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                RUN_KEY,
                0,
                winreg.KEY_SET_VALUE
            ) as key:

                winreg.DeleteValue(
                    key, "MoonPixel"
                )

        except FileNotFoundError:

            pass


# ==========================================
# TRAY MENU STYLE
# ==========================================


# ==========================================
# MAIN APPLICATION MIXIN
# ==========================================

class SystemTrayMixin:

    def __init__(self, *args, **kwargs):

        self._tray = None
        self._hotkeys = None

        self._exit_requested = False
        self._return_hidden = False
        self._tray_notice_shown = False

        self._tray_settings = settings()

        self._close_to_tray = (
            self._tray_settings.value(
                "tray/close_to_tray",
                True,
                type=bool
            )
        )

        self._use_print_screen = (
            self._tray_settings.value(
                "hotkeys/print_screen",
                False,
                type=bool
            )
        )

        super().__init__(*args, **kwargs)

        self.setup_system_tray()

        if sys.platform == "win32":

            self._hotkeys = GlobalHotkeys(self)

            QApplication.instance().aboutToQuit.connect(
                self._hotkeys.close
            )

            self.configure_hotkeys()

    # --------------------------------------
    # CREATE TRAY
    # --------------------------------------

    def setup_system_tray(self):

        icon = app_icon()

        self.setWindowIcon(icon)

        QApplication.instance().setWindowIcon(
            icon
        )

        if not QSystemTrayIcon.isSystemTrayAvailable():

            return

        self._tray = QSystemTrayIcon(
            icon, self
        )

        self._tray.setToolTip(
            "MoonShot | Capture. Edit. Create."
        )

        self._tray_menu = QMenu(self)

        title = self._tray_menu.addAction(
            make_icon("moon", "#A78BFA"), "MoonShot"
        )

        title.setEnabled(False)

        self._tray_menu.addSeparator()

        self._region_action = self.add_tray_action(
            "Capture region",
            lambda: self.tray_capture("region"),
            "region"
        )

        self._screen_action = self.add_tray_action(
            "Fullscreen",
            lambda: self.tray_capture("screen"),
            "screen"
        )

        self._repeat_action = self.add_tray_action(
            "Repeat region",
            lambda: self.tray_capture("repeat"),
            "history"
        )

        self._window_action = self.add_tray_action(
            "Active window",
            self.capture_active_window,
            "window"
        )

        self._tray_menu.addSeparator()

        self.add_tray_action(
            "Advanced Capture...",
            self.tray_advanced_capture,
            "sliders"
        )

        self.add_tray_action(
            "Open Studio",
            self.tray_open_studio,
            "pen"
        )

        self.add_tray_action(
            "Open MoonShot",
            self.show_main_window,
            "home"
        )

        self._tray_menu.addSeparator()

        self._print_action = (
            self._tray_menu.addAction(
                make_icon("keyboard"), "Use Print Screen"
            )
        )

        self._print_action.setCheckable(True)

        self._print_action.setChecked(
            self._use_print_screen
        )

        self._print_action.toggled.connect(
            self.toggle_print_screen
        )

        self._startup_action = (
            self._tray_menu.addAction(
                make_icon("power"), "Start with Windows"
            )
        )

        self._startup_action.setCheckable(True)

        self._startup_action.setChecked(
            autostart_enabled()
        )

        self._startup_action.toggled.connect(
            self.toggle_autostart
        )

        self._close_action = (
            self._tray_menu.addAction(
                make_icon("tray"), "Close to tray"
            )
        )

        self._close_action.setCheckable(True)

        self._close_action.setChecked(
            self._close_to_tray
        )

        self._close_action.toggled.connect(
            self.toggle_close_to_tray
        )

        self._hotkey_status = (
            self._tray_menu.addAction(
                make_icon("keyboard"), "Global hotkeys"
            )
        )

        self._hotkey_status.setEnabled(False)

        self._tray_menu.addSeparator()

        self.add_tray_action(
            "Exit MoonShot",
            self.exit_moonshot,
            "power"
        )

        self._tray_menu.aboutToShow.connect(
            self.refresh_tray_menu
        )

        self._tray.setContextMenu(
            self._tray_menu
        )

        self._tray.activated.connect(
            self.tray_activated
        )

        self._tray.show()

        if sys.platform != "win32":

            self._print_action.setEnabled(False)
            self._startup_action.setEnabled(False)

    def add_tray_action(
        self, text, callback, icon
    ):

        action = self._tray_menu.addAction(
            make_icon(icon), text
        )

        action.triggered.connect(
            lambda checked=False: callback()
        )

        return action

    def tray_activated(self, reason):

        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick
        ):

            self.show_main_window()

    def refresh_tray_menu(self):
        for action, value in ((self._startup_action, autostart_enabled()),
                              (self._close_action, self._close_to_tray)):
            with QSignalBlocker(action):
                action.setChecked(value)
        self.localization.translate_tree(self._tray_menu)

        self._repeat_action.setEnabled(
            getattr(
                self, "_last_region", None
            ) is not None
        )

    # --------------------------------------
    # REGISTER GLOBAL HOTKEYS
    # --------------------------------------

    def hotkey_values(self):
        values = {key: self._tray_settings.value("hotkeys/" + key, default, type=str)
                  for key, default in DEFAULT_HOTKEYS.items()}
        if not self._tray_settings.contains("hotkeys/region") and self._use_print_screen:
            values["region"] = "Print"
        return values

    def register_hotkeys(self, choices):
        if self._hotkeys is None:
            return []
        combinations = [windows_hotkey(value) for value in choices.values()]
        if len(set(combinations)) != len(combinations):
            raise ValueError(tr("Each global shortcut must be unique."))
        actions = (
            ("region", lambda: self.tray_capture("region")),
            ("screen", lambda: self.tray_capture("screen")),
            ("repeat", lambda: self.tray_capture("repeat")),
            ("window", self.capture_active_window),
            ("record", self.toggle_screen_recording),
            ("replay", self.save_screen_replay),
            ("buffer", self.toggle_screen_replay_buffer),
        )
        self._hotkeys.clear()
        labels = {}
        failed = []
        for identifier, (key, callback) in enumerate(actions, 501):
            label = choices[key]
            if self._hotkeys.register(identifier, *windows_hotkey(label), callback):
                labels[key] = label
            else:
                labels[key] = "Unavailable"
                failed.append(label)
        if self._tray is not None:
            for action, key, title in (
                (self._region_action, "region", "Capture region"),
                (self._screen_action, "screen", "Fullscreen"),
                (self._repeat_action, "repeat", "Repeat region"),
                (self._window_action, "window", "Active window"),
                (self._record_hotkey_action, "record", "Start or stop recording"),
                (self._replay_hotkey_action, "replay", "Save replay"),
                (self._buffer_hotkey_action, "buffer", "Start or stop replay buffer"),
            ):
                action.setText(title + "\t" + labels[key])
            with QSignalBlocker(self._print_action):
                self._print_action.setChecked(choices["region"] == "Print" and "Print" not in failed)
            display_text(self._hotkey_status, "Global hotkeys: {count}/{total} active",
                         count=len(self._hotkeys.registered), total=len(actions))
        return failed

    def configure_hotkeys(self):
        choices = self.hotkey_values()
        try:
            failed = self.register_hotkeys(choices)
        except ValueError:
            failed = self.register_hotkeys(DEFAULT_HOTKEYS)
        if failed:
            self.tray_notify("Hotkey conflict", tr("Unavailable: {keys}").format(keys=", ".join(failed)))

    def update_hotkeys(self, choices):
        original = self.hotkey_values()
        failed = self.register_hotkeys(choices)
        if failed:
            try:
                self.register_hotkeys(original)
            except ValueError:
                self.register_hotkeys(DEFAULT_HOTKEYS)
            raise ValueError(tr("Unavailable: {keys}").format(keys=", ".join(failed)))
        self.store_hotkeys(choices)

    def store_hotkeys(self, choices):
        for key, value in choices.items():
            self._tray_settings.setValue("hotkeys/" + key, value)
        self._use_print_screen = choices["region"] == "Print"
        self._tray_settings.setValue("hotkeys/print_screen", self._use_print_screen)
        self._tray_settings.sync()

    def restore_default_hotkeys(self):
        failed = self.register_hotkeys(DEFAULT_HOTKEYS)
        self.store_hotkeys(DEFAULT_HOTKEYS)
        return failed or []

    def toggle_print_screen(self, enabled):
        choices = self.hotkey_values()
        choices["region"] = "Print" if enabled else DEFAULT_HOTKEYS["region"]
        try:
            self.update_hotkeys(choices)
        except ValueError as error:
            self.tray_notify("Hotkey conflict", str(error))

    def toggle_autostart(self, enabled):

        try:

            set_autostart(enabled)

            self.tray_notify(
                "Windows startup",
                "Enabled" if enabled else "Disabled"
            )

        except Exception as error:

            self._startup_action.blockSignals(True)

            self._startup_action.setChecked(
                autostart_enabled()
            )

            self._startup_action.blockSignals(False)

            QMessageBox.warning(
                self,
                tr("Startup error"),
                tr(str(error))
            )

    def toggle_close_to_tray(self, enabled):

        self._close_to_tray = enabled

        self._tray_settings.setValue(
            "tray/close_to_tray",
            enabled
        )

    # --------------------------------------
    # CAPTURE FROM ANY APPLICATION
    # --------------------------------------

    def capture_available(self):

        if self._exit_requested:
            return False

        if QApplication.activeModalWidget() is not None:
            return False

        if getattr(self, "capture_busy", False):
            return False

        if QApplication.activeModalWidget() is not None:

            return False

        return True

    def tray_capture(self, mode):

        if not self.capture_available():
            return

        if (
            mode == "repeat"
            and self._last_region is None
        ):

            self.tray_notify(
                "No previous region",
                "Capture an area first."
            )

            return

        display = QGuiApplication.screenAt(
            QCursor.pos()
        )

        if display is None:

            display = QApplication.primaryScreen()

        if display is None:

            return

        key = screen_key(display)

        self.begin_tray_capture(
            mode, key, None
        )

    def capture_active_window(self):

        if not self.capture_available():
            return

        try:

            windows = Windows()

            hwnd = windows.u.GetForegroundWindow()

            if not hwnd:

                raise RuntimeError(
                    "No active window found."
                )

            pid = windows.pid(hwnd)

            if pid == os.getpid():

                raise RuntimeError(
                    "Select another application "
                    "before using the hotkey."
                )

            target = (
                int(hwnd),
                pid
            )

            self.begin_tray_capture(
                "window",
                None,
                target
            )

        except Exception as error:

            self.tray_notify(
                "Window capture",
                str(error)
            )

    def begin_tray_capture(
        self, mode, screen, window
    ):

        self._return_hidden = (
            not self.isVisible()
            or self.isMinimized()
        )

        self.capture_busy = True

        self.hide()

        QTimer.singleShot(
            450,
            lambda: self._run_advanced_capture(
                mode, screen, window
            )
        )

    # --------------------------------------
    # WINDOW RESTORATION
    # --------------------------------------

    def restore_window(self):

        if self._return_hidden:

            self._return_hidden = False

            self.capture_busy = False

            self.hide()

            return

        super().restore_window()

    def show_main_window(self):

        if not self.capture_available():
            return

        if self.isMinimized():

            self.showNormal()

        else:

            self.show()

        self.raise_()
        self.activateWindow()

    def tray_advanced_capture(self):

        if not self.capture_available():
            return

        self.show_main_window()

        self.open_advanced_capture()

    def tray_open_studio(self):

        if not self.capture_available():
            return

        self.open_image_editor()

    def startup_show(self):

        if (
            ("--tray" in sys.argv or preference("general/start_hidden"))
            and self._tray is not None
            and self._tray.isVisible()
        ):

            self.hide()

        else:

            self.show()

    # --------------------------------------
    # NOTIFICATIONS
    # --------------------------------------

    def tray_notify(self, title, text):

        if not preference("general/notifications"):
            return

        if self.isVisible() and not self.isMinimized() and QApplication.activeWindow() is self:
            if not hasattr(self, "_toast"):
                self._toast = Toast(self)
            self._toast.show_notice(title, text)
            return

        if (
            self._tray is not None
            and self._tray.isVisible()
            and QSystemTrayIcon.supportsMessages()
        ):

            self._tray.showMessage(
                tr(title),
                tr(text),
                QSystemTrayIcon.MessageIcon.Information,
                2500
            )

    # --------------------------------------
    # CLOSE AND EXIT
    # --------------------------------------

    def closeEvent(self, event):

        if getattr(self, "capture_busy", False):

            event.ignore()

            return

        if (
            not self._exit_requested
            and self._close_to_tray
            and self._tray is not None
            and self._tray.isVisible()
        ):

            event.ignore()

            self.hide()

            if not self._tray_notice_shown:

                self._tray_notice_shown = True

                self.tray_notify(
                    "MoonShot",
                    "MoonShot is still running "
                    "in the system tray."
                )

            return

        super().closeEvent(event)

        if event.isAccepted():

            if self._hotkeys is not None:

                self._hotkeys.close()

            if self._tray is not None:

                self._tray.hide()

            QTimer.singleShot(
                0,
                QApplication.instance().quit
            )

        else:

            self._exit_requested = False

    def exit_moonshot(self):

        if not self.capture_available():

            self.tray_notify(
                "MoonShot",
                "Finish the current operation first."
            )

            return

        self._exit_requested = True

        self.close()
