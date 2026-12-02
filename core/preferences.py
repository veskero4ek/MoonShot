from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

VERSION = "1.1.0"
ROOT = Path(__file__).resolve().parent.parent
LEGACY_DATA_NAME = "MoonPixel"

DEFAULT_HOTKEYS = {
    "region": "Ctrl+Shift+F9",
    "screen": "Ctrl+Shift+F10",
    "repeat": "Ctrl+Shift+F11",
    "window": "Ctrl+Shift+F8",
    "record": "Ctrl+Shift+F6",
    "replay": "Ctrl+Shift+F7",
    "buffer": "Ctrl+Shift+F5",
}

DEFAULTS = {
    "appearance/theme": "Midnight Purple",
    "appearance/mode": "theme",
    "appearance/accent": "",
    "appearance/animations": True,
    "language": "system",
    "general/notifications": True,
    "general/start_hidden": False,
    "tray/close_to_tray": True,
    "capture/format": "PNG",
    "capture/copy": True,
    "capture/folder": "",
    "recording/folder": "",
    "recording/fps": 30,
    "recording/quality": 23,
    "recording/cursor": True,
    "recording/desktop_audio": True,
    "recording/desktop_gain": 100,
    "recording/playback_device": "",
    "recording/mic_gain": 100,
    "recording/microphone": "",
    "recording/replay_seconds": 30,
    "history/enabled": True,
    "history/days": 0,
    "history/limit_mb": 0,
}


def settings():
    return QSettings("Moon", LEGACY_DATA_NAME)


def preference(key):
    default = DEFAULTS[key]
    return settings().value(key, default, type=type(default))


def data_directory():
    location = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.GenericDataLocation
    )
    root = Path(location) / LEGACY_DATA_NAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_directory(key, location):
    configured = preference(key)
    folder = Path(configured) if configured else Path(
        QStandardPaths.writableLocation(location) or Path.home()
    )
    return folder if folder.is_dir() else Path.home()
