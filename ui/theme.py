BG = "#0D1018"
SIDEBAR = "#131722"
CARD = "#171C29"
BORDER = "#262D3D"
TEXT = "#F1F4FC"
MUTED = "#98A3B9"
PURPLE = "#A78BFA"
GREEN = "#58D6A0"

STYLE = """
QMainWindow, QDialog, QWidget#pinRoot {
    background: #0D1018;
}

QWidget {
    font-family: "Segoe UI";
    font-size: 13px;
    color: #F1F4FC;
}

QFrame#sidebar {
    background: #131722;
    border-right: 1px solid #262D3D;
}

QFrame#card {
    background: #171C29;
    border: 1px solid #262D3D;
    border-radius: 16px;
}

QLabel#logo {
    color: #F1F4FC;
    font-size: 21px;
    font-weight: 700;
}

QLabel#heading {
    font-size: 32px;
    font-weight: 700;
}

QLabel#sectionLabel { color: #98A3B9; font-size: 11px; font-weight: 700; padding-left: 8px; }
QLabel#featureTitle { font-size: 34px; font-weight: 700; }
QLabel#tileTitle { font-size: 16px; font-weight: 650; }
QFrame#sidebarDivider { background: #262D3D; }
QScrollArea#homeScroll { background: transparent; border: 0; }
QFrame#featuredCapture {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #393054, stop:0.68 #29233F, stop:1 #171C29);
    border: 1px solid #67529C;
    border-radius: 20px;
}
QFrame#toolHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #393054, stop:0.68 #29233F, stop:1 #171C29);
    border: 1px solid #67529C;
    border-radius: 14px;
}
QFrame#toolHeader QLabel#heading { font-size: 25px; }
QFrame#smartTextPanel QFrame#toolHeader, QFrame#smartObjectPanel QFrame#toolHeader {
    border-radius: 9px;
}
QGraphicsView#studioCanvas {
    background: #0D1018; border: 1px solid #262D3D; border-radius: 12px;
}
QFrame#recordingMonitor {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #29233F, stop:1 #171C29);
    border: 1px solid #67529C; border-radius: 14px;
}
QPushButton#captureMode {
    background: #171C29; border: 1px solid #262D3D; padding: 8px; text-align: left;
}
QPushButton#captureMode:hover, QPushButton#captureMode:focus { border-color: #67529C; background: #29233F; }
QPushButton#captureMode:checked { border-color: #A78BFA; background: #393054; }
QPushButton#captureMode:disabled { background: #202532; color: #687186; }
QFrame#panel, QFrame#settingsPanel, QFrame#quickToolbar, QFrame#smartTextPanel,
QFrame#smartObjectPanel, QFrame#stickerStudio, QFrame#stickerCard {
    background: #171C29;
    border: 1px solid #262D3D;
    border-radius: 12px;
}
QFrame#quickToolbar, QFrame#smartTextPanel, QFrame#smartObjectPanel, QFrame#stickerStudio {
    border-color: #67529C;
}
QFrame#stickerCard:hover { border-color: #A78BFA; background: #29233F; }
QLabel#title, QLabel#galleryTitle { font-size: 23px; font-weight: 700; }
QLabel#panelTitle { font-size: 15px; font-weight: 700; }
QLabel#section, QLabel#galleryAccent { color: #A78BFA; font-size: 12px; font-weight: 650; }
QScrollArea { background: transparent; border: 0; }
QToolButton {
    background: transparent; border: 1px solid transparent; border-radius: 7px;
    padding: 4px; color: #F1F4FC;
}
QToolButton:hover, QToolButton:focus { background: #29233F; border-color: #67529C; }
QToolButton:pressed { background: #4B3B70; }
QPushButton:checked, QToolButton:checked { background: #393054; border-color: #A78BFA; }
QToolButton:disabled { color: #687186; }
QToolButton#saveButton, QPushButton#primary {
    background: #393054; border: 1px solid #A78BFA; color: #F1F4FC;
}
QToolButton#saveButton:hover, QPushButton#primary:hover { background: #4B3B70; }
QToolButton#saveButton:disabled, QPushButton#primary:disabled {
    background: #202532; border-color: #262D3D; color: #687186;
}
QToolButton#closeButton:hover { border-color: #F87171; background: #492832; }
QCheckBox { spacing: 7px; }
QFrame#captureEmblem { background: #171C29; border: 1px solid #67529C; border-radius: 15px; }
QFrame#captureTile, QFrame#historyFilters, QFrame#workspaceFooter {
    background: #171C29; border: 1px solid #262D3D; border-radius: 12px;
}
QFrame#captureTile:hover { border-color: #67529C; }
QFrame#historyEmpty { background: #171C29; border: 1px dashed #262D3D; border-radius: 12px; }
QPushButton#capturePrimary {
    background: #393054; border: 1px solid #A78BFA; color: #F1F4FC;
    padding: 10px 14px; border-radius: 8px;
}
QPushButton#capturePrimary:hover { background: #4B3B70; }
QPushButton#capturePrimary:pressed { background: #29233F; }
QPushButton#captureSecondary {
    background: transparent; border: 1px solid #262D3D; color: #F1F4FC;
    padding: 5px 10px; border-radius: 7px;
}
QPushButton#captureSecondary:hover, QPushButton#captureSecondary:focus {
    background: #29233F; border-color: #A78BFA;
}
QPushButton#captureSecondary:pressed { background: #393054; }
QPushButton#captureSecondary:disabled { color: #687186; }
QListWidget#settingsNavigation { border-radius: 12px; padding: 6px; }
QListWidget#settingsNavigation::item { padding: 8px 7px; }
QLabel#settingsCategory { font-size: 19px; font-weight: 650; }

QLabel#subtitle {
    color: #98A3B9;
    font-size: 14px;
}

QLabel#muted {
    color: #98A3B9;
    font-size: 12px;
}

QLabel#cardTitle {
    font-size: 20px;
    font-weight: bold;
}

QPushButton {
    background: #29233F;
    color: #C4B5FD;
    border: 1px solid #3B3155;
    border-radius: 9px;
    padding: 11px 16px;
    font-weight: bold;
}

QPushButton:hover {
    background: #393054;
    border-color: #A78BFA;
}

QPushButton:pressed {
    background: #4B3B70;
}

QPushButton:disabled {
    background: #202532;
    border-color: #262D3D;
    color: #687186;
}

QPushButton#navigation {
    background: transparent;
    border: none;
    color: #98A3B9;
    text-align: left;
    padding: 13px 18px;
}

QPushButton#navigation:hover {
    background: transparent;
    color: #F1F4FC;
}

QPushButton#navigation:disabled {
    background: transparent;
    color: #687186;
}

QPushButton#activeNavigation, QPushButton#navigation:checked {
    background: transparent;
    border: none;
    color: #A78BFA;
    text-align: left;
    padding: 13px 18px;
}

QPushButton#activeNavigation:hover {
    background: #393054;
}

QPushButton#navigation:pressed,
QPushButton#activeNavigation:pressed {
    background: transparent;
}

QPushButton#navigation:focus {
    border: 1px solid #A78BFA;
    padding: 12px 17px;
}

QMessageBox {
    background: #171C29;
}

QToolTip {
    background: #171C29;
    color: #F1F4FC;
    border: 1px solid #262D3D;
    padding: 5px;
}
"""
