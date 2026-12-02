from functools import lru_cache

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ui.theme import PURPLE
from ui.presentation import ui_color
from core.preferences import ROOT


ICON_SIZE = 16
ICON_SPACING = 7

ICONS = {
    "moon": '<path d="M20.5 15A9 9 0 0 1 9 3.5 9 9 0 1 0 20.5 15Z"/>',
    "video": '<rect x="3" y="6" width="12" height="12" rx="2"/><path d="m15 10 6-4v12l-6-4"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8" cy="8" r="1.5"/><path d="m4 18 5-5 3 3 4-5 4 5"/>',
    "eye": '<path d="M2 12c5-8 15-8 20 0-5 8-15 8-20 0Z"/><circle cx="12" cy="12" r="3"/>',
    "trash": '<path d="M3 6h18M9 6V3h6v3m4 0-1 15H6L5 6m5 4v7m4-7v7"/>',
    "pin": '<path d="m14 4 6 6-3 1-3 4v3l-8-8h3l4-3 1-3ZM9 15l-5 5"/>',
    "search": '<circle cx="10" cy="10" r="5.5"/><path d="m14 14 6 6"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
    "pipette": '<path d="m18 3 3 3-5 5m-4-4 5 5m-1-2-8 8-4 2 2-4 8-8"/>',
    "zoom_in": '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M7 10h6m-3-3v6"/>',
    "zoom_out": '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M7 10h6"/>',
    "file_video": '<path d="M5 3h10l4 4v14H5zM14 3v5h5m-9 4 5 2.5L10 17z"/>',
    "home": '<path d="M3 10 12 3l9 7M5 9v12h14V9M9 21v-7h6v7"/>',
    "region": '<path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/>',
    "screen": '<path d="M3 4h18v13H3zM12 17v4m-4 0h8"/>',
    "window": '<path d="M3 4h18v16H3zM3 9h18m-15-2h1m2 0h1"/>',
    "all": '<path d="M3 5h11v9H3zM17 8h4v11H10v-2m-5 0h7"/>',
    "camera": '<path d="M3 7h4l2-3h6l2 3h4v13H3zM16 13a4 4 0 1 0-8 0 4 4 0 0 0 8 0Z"/>',
    "record": '<path d="M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16Zm0 5a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z"/>',
    "history": '<path d="M3 12a9 9 0 1 1 3 7M3 5v7h7m2-5v5l3 2"/>',
    "settings": '<path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2M19 12a7 7 0 1 0-14 0 7 7 0 0 0 14 0Zm-4 0a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z"/>',
    "workspace": '<path d="M3 7h18v13H3zM8 7V4h8v3M3 12h18"/>',
    "folder": '<path d="M3 5h7l3 3h8v12H3z"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "fit": '<path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6M8 8h8v8H8z"/>',
    "actual": '<path d="M4 20V4h16v16zM10 10l2-2v8m-2 0h4"/>',
    "sliders": '<path d="M5 3v6m0 4v8m7-18v12m0 4v2m7-18v2m0 4v12M2 9h6m1 10h6m1-14h6"/>',
    "sun": '<path d="M16 12a4 4 0 1 0-8 0 4 4 0 0 0 8 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1"/>',
    "contrast": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 0v18m0-4 6-6m-6 2 4-4"/>',
    "sparkles": '<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z"/>',
    "clock": '<path d="M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0Zm-9-5v5l3 2"/>',
    "bolt": '<path d="m13 2-9 12h7l-1 8 10-12h-7z"/>',
    "keyboard": '<path d="M2 6h20v12H2zM5 10h1m3 0h1m4 0h1m3 0h1M7 14h10"/>',
    "tray": '<path d="M3 17h18v4H3zM12 3v10m-4-4 4 4 4-4"/>',
    "power": '<path d="M12 2v10M6 6a9 9 0 1 0 12 0"/>',
    "upload": '<path d="M3 15v6h18v-6M12 16V3M7 8l5-5 5 5"/>',
    "gallery": '<path d="M3 3h18v18H3zM3 16l5-5 4 4 3-3 6 6m-5-10h.01"/>',
    "smile": '<path d="M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0ZM8 10h.01m8 0h.01M8 14a5 5 0 0 0 8 0"/>',
    "paw": '<path d="M9 14c1-3 5-3 6 0l3 3c1 2-1 4-3 3l-3-1-3 1c-2 1-4-1-3-3zM4 11h.01M8 6h.01m8 0h.01m4 5h.01"/>',
    "star_filled": '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z" fill="currentColor"/>',
    "star": '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z"/>',
    "sticker_face": '<path d="M3 3h18v11l-7 7H3zM14 21v-7h7M8 8h.01m7 0h.01M7 12q2 3 5 2"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5zm-9 9 9 5 9-5M3 16l9 5 9-5"/>',
    "outline": '<path d="M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5"/>',
    "shadow": '<path d="M3 3h13v13H3zm6 16v2h12V9h-2"/>',
    "fill": '<path d="m4 12 8-8 8 8-8 8zM4 12h16M8 4l4 4"/>',
    "width": '<path d="M3 5v14m18-14v14M6 12h12m-9-3-3 3 3 3m6-6 3 3-3 3"/>',
    "height": '<path d="M5 3h14M5 21h14M12 6v12m-3-9 3-3 3 3m-6 6 3 3 3-3"/>',
    "lock": '<path d="M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/>',
    "search": '<path d="M16 10a6 6 0 1 0-12 0 6 6 0 0 0 12 0Zm-2 4 6 6"/>',

    "open_image": '''
        <path d="M3 5h7l3 3h8v12H3z"/>
        <path d="M3 12h18"/>
    ''',
    "crop_image": '''
        <path d="M6 3v15h15M3 6h15v15"/>
    ''',
    "rotate_left": '''
        <path d="M4 10a8 8 0 1 1 3 10
        M4 3v7h7"/>
    ''',
    "rotate_right": '''
        <path d="M20 10a8 8 0 1 0-3 10
        M20 3v7h-7"/>
    ''',
    "flip_h": '''
        <path d="M12 3v18M9 5 3 12l6 7z
        M15 5l6 7-6 7z"/>
    ''',
    "flip_v": '''
        <path d="M3 12h18M5 9l7-6 7 6z
        M5 15l7 6 7-6z"/>
    ''',
    "resize_image": '''
        <path d="M4 10V4h6M14 4h6v6
        M20 14v6h-6M10 20H4v-6"/>
    ''',

    "bold": '''
        <path d="M6 4h7a4 4 0 0 1 0 8H6z
        M6 12h8a4 4 0 0 1 0 8H6z"/>
    ''',
    "italic": '''
        <path d="M12 4h8M4 20h8M16 4 8 20"/>
    ''',
    "underline": '''
        <path d="M6 4v8a6 6 0 0 0 12 0V4
        M4 21h16"/>
    ''',
    "align_left": '''
        <path d="M4 5h16M4 10h10
        M4 15h16M4 20h10"/>
    ''',
    "align_center": '''
        <path d="M4 5h16M7 10h10
        M4 15h16M7 20h10"/>
    ''',
    "align_right": '''
        <path d="M4 5h16M10 10h10
        M4 15h16M10 20h10"/>
    ''',
    "reset_text": '''
        <path d="M20 7a9 9 0 1 0 1 9
        M20 3v5h-5"/>
    ''',

    "layer_front": '''
        <path d="M4 3h16M12 21V7
        M6 13l6-6 6 6"/>
    ''',

    "layer_up": '''
        <path d="M12 20V4
        M6 10l6-6 6 6"/>
    ''',

    "layer_down": '''
        <path d="M12 4v16
        M6 14l6 6 6-6"/>
    ''',

    "layer_back": '''
        <path d="M4 21h16M12 3v14
        M6 11l6 6 6-6"/>
    ''',

    "delete_object": '''
        <path d="M4 6h16M9 6V3h6v3
        M6 6l1 15h10l1-15
        M10 10v7M14 10v7"/>
    ''',

    "sticker": """
        <circle cx="12" cy="12" r="9"/>
        <path d="M8 14q4 5 8 0"/>
        <circle cx="9" cy="9" r="0.8"/>
        <circle cx="15" cy="9" r="0.8"/>
    """,

    "select": '<path d="M4 3l7 17 2-7 7-2z"/>',

    "pen": '<path d="m15 4 5 5M4 20l5-1L21 7l-4-4L5 15z"/>',

    "line": '<path d="M4 12h16"/>',

    "arrow": '<path d="M5 19 19 5M9 5h10v10"/>',
    "arrow_right": '<path d="M4 12h15m-6-6 6 6-6 6"/>',
    "add": '<path d="M12 5v14M5 12h14"/>',

    "rect": '<rect x="4" y="5" width="16" height="14" rx="2"/>',

    "ellipse": '<circle cx="12" cy="12" r="8"/>',

    "text": '<path d="M4 5h16M12 5v15M8 20h8"/>',

    "marker": '<path d="m5 15 10-10 5 5-10 10H5zM4 20h8"/>',

    "erase": '<path d="m3 13 10-10 8 8-10 10H8zM8 8l8 8M11 21h10"/>',

    "blur": '<path d="M12 3C8 8 5 11 5 15a7 7 0 0 0 14 0c0-4-3-7-7-12z"/>',

    "pixelate": '''
        <rect x="4" y="4" width="6" height="6"/>
        <rect x="14" y="4" width="6" height="6"/>
        <rect x="4" y="14" width="6" height="6"/>
        <rect x="14" y="14" width="6" height="6"/>
    ''',

    "redact": '''
        <rect x="3" y="6" width="18" height="12"
        rx="2" fill="currentColor"/>
    ''',

    "palette": '''
        <circle cx="12" cy="12" r="9"/>
        <circle cx="8" cy="8" r="1"/>
        <circle cx="15" cy="7" r="1"/>
        <circle cx="17" cy="13" r="1"/>
        <path d="M8 17h3"/>
    ''',

    "undo": '<path d="M9 4 3 10l6 6M3 10h11a5 5 0 0 1 0 10"/>',

    "redo": '<path d="m15 4 6 6-6 6M21 10H10a5 5 0 0 0 0 10"/>',

    "new": '<path d="M20 7a9 9 0 1 0 1 9M20 3v5h-5"/>',

    "copy": '''
        <rect x="8" y="8" width="12" height="12" rx="2"/>
        <path d="M16 8V5a2 2 0 0 0-2-2H5
        a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>
    ''',

    "save": '''
        <path d="M4 3h13l4 4v13H3V3z"/>
        <path d="M7 3v6h10V3"/>
        <rect x="7" y="14" width="10" height="6" rx="1"/>
    ''',

    "close": '<path d="m6 6 12 12M18 6 6 18"/>'
}


class ThemeIcon(QIconEngine):
    def __init__(self, name, color):
        super().__init__()
        self.name = name
        self.color = color

    def clone(self):
        return ThemeIcon(self.name, self.color)

    def pixmap(self, size, mode, state):
        return self.static_icon().pixmap(size, mode, state)

    def paint(self, painter, rect, mode, state):
        self.static_icon().paint(painter, rect, mode=mode, state=state)

    def static_icon(self):
        return outline_icon(self.name, ui_color(self.color))


def app_icon():
    return QIcon(str(ROOT / "assets" / "moonshot.ico"))


def make_icon(name, color="#B9C2D3"):
    return QIcon(ThemeIcon(name, color)) if name in ICONS else QIcon()


@lru_cache(maxsize=256)
def outline_icon(name, color):

    body = ICONS.get(name, "")
    body = body.replace("currentColor", color)

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         width="24" height="24"
         viewBox="0 0 24 24"
         fill="none"
         stroke="{color}"
         stroke-width="1.7"
         stroke-linecap="round"
         stroke-linejoin="round">
        {body}
    </svg>
    """

    return render_icon(svg, 64)


def color_icon(color):

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="9"
                fill="{color}"
                stroke="#697386"
                stroke-width="1"/>
    </svg>
    """

    return render_icon(svg, 48)


def render_icon(svg, size):
    renderer = QSvgRenderer(
        QByteArray(svg.encode("utf-8"))
    )

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()

    disabled = QPixmap(size, size)
    disabled.fill(Qt.GlobalColor.transparent)
    painter = QPainter(disabled)
    painter.setOpacity(0.45)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()

    icon = QIcon(pixmap)
    icon.addPixmap(disabled, QIcon.Mode.Disabled)
    return icon


def set_button_icon(button, name, color="#B9C2D3"):
    button.setIcon(make_icon(name, color))
    button.setIconSize(QSize(ICON_SIZE, ICON_SIZE))


def icon_label(label, name, *, size=ICON_SIZE, color=PURPLE):
    if isinstance(label, str):
        label = QLabel(label)

    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(ICON_SPACING)

    glyph = QLabel()
    glyph.setFixedSize(size, size)
    glyph._refresh_theme_icon = lambda: glyph.setPixmap(outline_icon(name, ui_color(color)).pixmap(size, size))
    glyph._refresh_theme_icon()
    glyph.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    layout.addWidget(glyph)
    layout.addWidget(label, 1)
    return row

