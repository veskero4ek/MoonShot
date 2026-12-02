from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor

from PySide6.QtWidgets import (
    QFrame,
    QToolButton,
    QHBoxLayout,
    QVBoxLayout,
    QSlider,
    QLabel
)


from ui.icons import color_icon, icon_label, make_icon


PRESET_COLORS = [
    "#FF5252",
    "#FBBF24",
    "#58D6A0",
    "#48C9E8",
    "#A78BFA",
    "#FFFFFF",
    "#000000"
]



def separator(vertical=True):

    line = QFrame()

    line.setStyleSheet(
        "background: #303747;"
        "border: none;"
    )

    if vertical:
        line.setFixedSize(1, 23)
    else:
        line.setFixedHeight(1)

    return line


def icon_button(
    name,
    tooltip,
    callback,
    checkable=False,
    color="#B9C2D3"
):

    button = QToolButton()

    button.setIcon(make_icon(name, color))
    button.setIconSize(QSize(19, 19))
    button.setFixedSize(34, 34)

    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)

    button.setCheckable(checkable)

    button.setCursor(
        Qt.CursorShape.PointingHandCursor
    )

    button.setFocusPolicy(
        Qt.FocusPolicy.NoFocus
    )

    button.clicked.connect(
        lambda checked=False: callback()
    )

    return button


def update_colors(owner):

    selected = owner.color.name().lower()

    for color, button in owner.color_presets.items():

        button.setChecked(
            color.lower() == selected
        )

    owner.color_button.setIcon(
        color_icon(selected)
    )

    owner.color_button.setToolTip(
        f"Custom color: {selected.upper()}"
    )


def set_color(owner, color):

    owner.color = QColor(color)

    update_colors(owner)

    owner.setFocus()


def build_modern_toolbar(owner):

    owner.toolbar = QFrame(owner)

    owner.toolbar.setObjectName(
        "quickToolbar"
    )

    layout = QVBoxLayout(owner.toolbar)

    layout.setContentsMargins(8, 7, 8, 7)
    layout.setSpacing(6)

    title = QLabel("Quick Editor")
    title.setObjectName("panelTitle")
    layout.addWidget(icon_label(title, "pen"))

    first_row = QHBoxLayout()
    second_row = QHBoxLayout()
    owner.toolbar_tools_layout = first_row

    first_row.setSpacing(3)
    second_row.setSpacing(4)

    owner.tool_buttons = {}
    owner.color_presets = {}

    tools = [
        ("select", "Move or resize selection"),
        ("pen", "Freehand drawing"),
        ("line", "Straight line"),
        ("arrow", "Arrow"),
        ("rect", "Rectangle"),
        ("ellipse", "Ellipse"),
        ("text", "Add text"),
        ("marker", "Highlighter"),
        ("erase", "Erase annotation"),
        ("blur", "Blur area"),
        ("pixelate", "Pixelate area"),
        ("redact", "Opaque privacy mask")
    ]

    for index, (name, tooltip) in enumerate(tools):

        if index in (1, 6, 9):
            first_row.addWidget(separator())

        button = icon_button(
            name,
            tooltip,
            lambda t=name: owner.set_tool(t),
            checkable=True
        )

        owner.tool_buttons[name] = button

        first_row.addWidget(button)

    owner.tool_buttons["select"].setChecked(True)

    # Быстрый выбор цвета

    for color in PRESET_COLORS:

        button = QToolButton()

        button.setIcon(color_icon(color))
        button.setIconSize(QSize(19, 19))
        button.setFixedSize(25, 27)

        button.setCheckable(True)
        button.setToolTip(color)
        button.setAccessibleName(
            f"Color {color}"
        )

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        button.clicked.connect(
            lambda checked=False, c=color:
            set_color(owner, c)
        )

        owner.color_presets[color] = button

        second_row.addWidget(button)

    # Пользовательский цвет

    owner.color_button = icon_button(
        "palette",
        "Choose custom color",
        owner.choose_color
    )

    owner.color_button.setFixedSize(28, 30)

    second_row.addWidget(
        owner.color_button
    )

    second_row.addWidget(separator())

    # Толщина рисования

    owner.width_box = QSlider(
        Qt.Orientation.Horizontal
    )

    owner.width_box.setRange(1, 30)

    owner.width_box.setValue(
        owner.thickness
    )

    owner.width_box.setFixedWidth(65)

    owner.width_box.setToolTip(
        "Annotation thickness"
    )

    owner.width_box.setAccessibleName(
        "Annotation thickness"
    )

    owner.width_box.setFocusPolicy(
        Qt.FocusPolicy.NoFocus
    )

    width_label = QLabel(
        f"{owner.thickness} px"
    )

    width_label.setFixedWidth(32)

    def thickness_changed(value):

        owner.change_thickness(value)

        width_label.setText(
            f"{value} px"
        )

    owner.width_box.valueChanged.connect(
        thickness_changed
    )

    second_row.addWidget(owner.width_box)
    second_row.addWidget(width_label)

    second_row.addWidget(separator())

    # Управление изображением

    actions = [
        ("undo", "Undo - Ctrl+Z", owner.undo),
        ("redo", "Redo - Ctrl+Y", owner.redo),
        ("new", "New selection", owner.reset_selection),

        (
            "copy",
            "Copy image - Ctrl+C",
            lambda: owner.export("copy")
        ),

        (
            "save",
            "Save image - Ctrl+S",
            lambda: owner.export("save")
        ),

        (
            "close",
            "Cancel - Escape",
            lambda: owner.complete(None)
        )
    ]

    for name, tooltip, command in actions:

        color = "#B9C2D3"

        if name == "save":
            color = "#161322"

        elif name == "close":
            color = "#F87171"

        button = icon_button(
            name,
            tooltip,
            command,
            color=color
        )

        button.setFixedSize(30, 32)

        if name == "save":
            button.setObjectName("saveButton")

        elif name == "close":
            button.setObjectName("closeButton")

        second_row.addWidget(button)

    layout.addLayout(first_row)
    layout.addWidget(separator(False))
    layout.addLayout(second_row)

    update_colors(owner)

    owner.toolbar.adjustSize()
    owner.toolbar.hide()
