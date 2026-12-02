from ui.presentation import tool_header
from ui.localization import tr
from PySide6.QtCore import Qt, QRectF, QPointF, QSize

from PySide6.QtGui import (
    QColor, QPen, QFont, QPainter,
    QTextDocument, QTextOption,
    QTextCursor, QTextCharFormat,
    QTextBlockFormat
)

from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout,
    QLabel, QToolButton, QPushButton,
    QFontComboBox, QSpinBox, QSlider,
    QColorDialog, QAbstractSpinBox
)

from ui.icons import icon_label, set_button_icon
from ui.quick_toolbar import (
    icon_button, color_icon,
    separator
)

from ui.rotation_annotations import (
    RotationAnnotationsMixin
)


TEXT_COLORS = [
    "#FFFFFF",
    "#FF5252",
    "#FBBF24",
    "#58D6A0",
    "#48C9E8",
    "#A78BFA",
    "#000000"
]


ALIGNMENTS = {
    "left": Qt.AlignmentFlag.AlignLeft,
    "center": Qt.AlignmentFlag.AlignHCenter,
    "right": Qt.AlignmentFlag.AlignRight
}



class SmartTextMixin(RotationAnnotationsMixin):

    def __init__(self, *args, **kwargs):

        self._text_panel = None
        self._syncing_text = False
        self._opacity_before = None

        self._text_defaults = {
            "font_family": "Segoe UI",
            "size_px": 24,
            "bold": True,
            "italic": False,
            "underline": False,
            "alignment": "left",
            "outline": False,
            "shadow": False,
            "opacity": 100
        }

        super().__init__(*args, **kwargs)

    # ------------------------------------------
    # MODERN TEXT PANEL
    # ------------------------------------------

    def build_toolbar(self):

        super().build_toolbar()

        self.build_text_panel()

    def build_text_panel(self):

        panel = QFrame(self)

        panel.setObjectName("smartTextPanel")
        panel.setProperty("animatedPanel", True)
        self._text_panel = panel

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(7)

        # Header

        header = QHBoxLayout()

        title = QLabel("Text properties")
        title.setObjectName("panelTitle")

        header.addWidget(icon_label(title, "text"))
        header.addStretch()

        caption = QLabel("SMART TEXT")

        caption.setStyleSheet(
            "color: #A78BFA;"
            "font-size: 10px;"
            "font-weight: bold;"
        )

        header.addWidget(caption)

        reset = icon_button(
            "reset_text",
            "Reset text formatting",
            self.reset_text_format
        )

        reset.setFixedSize(26, 26)

        header.addWidget(reset)

        layout.addWidget(tool_header(header))
        layout.addWidget(separator(False))

        # Font, size and styles

        row = QHBoxLayout()
        row.setSpacing(5)

        self.text_font_box = QFontComboBox()

        self.text_font_box.setFixedWidth(185)
        self.text_font_box.setToolTip(
            "Font family"
        )

        self.text_font_box.currentFontChanged.connect(
            lambda font: self.change_text_style(
                "font_family", font.family()
            )
        )

        row.addWidget(self.text_font_box)

        self.text_size_box = QSpinBox()

        self.text_size_box.setRange(8, 800)
        self.text_size_box.setSuffix(" px")
        self.text_size_box.setFixedWidth(78)
        self.text_size_box.setKeyboardTracking(False)

        self.text_size_box.setButtonSymbols(
            QAbstractSpinBox.ButtonSymbols.NoButtons
        )

        self.text_size_box.valueChanged.connect(
            lambda value: self.change_text_style(
                "size_px", value
            )
        )

        row.addWidget(self.text_size_box)
        row.addWidget(separator())

        self.text_style_buttons = {}

        for name, tooltip in [
            ("bold", "Bold"),
            ("italic", "Italic"),
            ("underline", "Underline")
        ]:

            button = icon_button(
                name,
                tooltip,
                lambda n=name: self.toggle_text_style(n),
                checkable=True
            )

            self.text_style_buttons[name] = button
            row.addWidget(button)

        row.addStretch()

        layout.addLayout(row)

        # Alignment and colors

        row = QHBoxLayout()
        row.setSpacing(4)

        self.text_align_buttons = {}

        for alignment in ALIGNMENTS:

            button = icon_button(
                f"align_{alignment}",
                {"left": "Align left", "center": "Align center", "right": "Align right"}[alignment],
                lambda a=alignment:
                    self.change_text_style(
                        "alignment", a
                    ),
                checkable=True
            )

            self.text_align_buttons[alignment] = button
            row.addWidget(button)

        row.addWidget(separator())

        self.text_color_buttons = {}

        for color in TEXT_COLORS:

            button = QToolButton()

            button.setIcon(color_icon(color))
            button.setIconSize(QSize(19, 19))
            button.setFixedSize(27, 29)

            button.setCheckable(True)
            button.setToolTip(color)

            button.setFocusPolicy(
                Qt.FocusPolicy.NoFocus
            )

            button.clicked.connect(
                lambda checked=False, c=color:
                    self.change_text_style(
                        "color", QColor(c)
                    )
            )

            self.text_color_buttons[color] = button

            row.addWidget(button)

        self.text_custom_color = icon_button(
            "palette",
            "Custom text color",
            self.choose_text_color
        )

        row.addWidget(self.text_custom_color)
        row.addStretch()

        layout.addLayout(row)
        layout.addWidget(separator(False))

        # Effects and opacity

        row = QHBoxLayout()
        row.setSpacing(6)

        for name, title in [
            ("outline", "Outline"),
            ("shadow", "Shadow")
        ]:

            button = QPushButton(title)
            set_button_icon(button, name)

            button.setCheckable(True)
            button.setFixedHeight(29)

            button.setFocusPolicy(
                Qt.FocusPolicy.NoFocus
            )

            button.clicked.connect(
                lambda checked=False, n=name:
                    self.toggle_text_style(n)
            )

            self.text_style_buttons[name] = button

            row.addWidget(button)

        row.addStretch()
        row.addWidget(separator())
        row.addWidget(icon_label("Opacity", "contrast", size=14))

        self.text_opacity_slider = QSlider(
            Qt.Orientation.Horizontal
        )

        self.text_opacity_slider.setRange(10, 100)
        self.text_opacity_slider.setFixedWidth(90)

        self.text_opacity_slider.sliderPressed.connect(
            self.begin_opacity_change
        )

        self.text_opacity_slider.sliderReleased.connect(
            self.end_opacity_change
        )

        self.text_opacity_slider.valueChanged.connect(
            self.change_opacity
        )

        row.addWidget(self.text_opacity_slider)

        self.text_opacity_label = QLabel("100%")
        self.text_opacity_label.setFixedWidth(35)

        row.addWidget(self.text_opacity_label)

        layout.addLayout(row)

        panel.adjustSize()
        panel.hide()

    # ------------------------------------------
    # ACTIVE TEXT OBJECT
    # ------------------------------------------

    def active_text(self):

        if self._inline is not None:

            return self._edit_data[1]

        if self.tool == "select":

            mark = self.selected_mark()

            if mark and mark["tool"] == "text":

                return mark

        if self.tool == "text":

            return {
                **self._text_defaults,
                "tool": "text",
                "width": self.thickness,
                "color": QColor(self.color)
            }

        return None

    def toggle_text_style(self, name):

        mark = self.active_text()

        if mark is None:
            return

        default = self._text_defaults.get(name, False)

        self.change_text_style(
            name,
            not mark.get(name, default)
        )

    def change_text_style(
        self, name, value, preview=False
    ):

        if self._syncing_text:
            return

        mark = self.active_text()

        if mark is None:
            return

        if self._inline is not None:

            index, current = self._edit_data

            current = dict(current)
            current[name] = value

            self._edit_data = (index, current)

            self.apply_inline_format()
            self.position_text_editor()

        elif self.tool == "select":

            index = self._selected

            current = dict(self.marks[index])

            if current.get(name) == value:
                return

            current[name] = value

            marks = list(self.marks)
            marks[index] = current

            if preview:

                self.marks = marks
                self.invalidate()

            else:

                self.commit(marks)

        elif self.tool == "text":

            if name == "color":

                self.color = QColor(value)
                self.update_color_button()

            else:

                self._text_defaults[name] = value

        self.refresh_text_panel()

    def choose_text_color(self):

        mark = self.active_text()

        if mark is None:
            return

        color = QColorDialog.getColor(
            QColor(mark["color"]),
            self._text_panel,
            tr("Choose text color")
        )

        if color.isValid():

            self.change_text_style(
                "color", color
            )

    # ------------------------------------------
    # OPACITY AND HISTORY
    # ------------------------------------------

    def begin_opacity_change(self):

        self._opacity_before = None

        if (
            self._inline is None
            and self.tool == "select"
            and self.active_text() is not None
        ):

            self._opacity_before = (
                self._selected,
                list(self.marks)
            )

    def change_opacity(self, value):

        self.text_opacity_label.setText(
            f"{value}%"
        )

        self.change_text_style(
            "opacity",
            value,
            preview=self._opacity_before is not None
        )

    def end_opacity_change(self):

        state = self._opacity_before

        self._opacity_before = None

        if state is None:
            return

        index, before = state

        if index != self._selected:
            return

        old = before[index].get("opacity", 100)
        new = self.marks[index].get("opacity", 100)

        if old != new:

            self.undo_stack.append(before)
            self.redo_stack.clear()

    def reset_text_format(self):

        defaults = {
            "font_family": "Segoe UI",
            "size_px": 24,
            "bold": True,
            "italic": False,
            "underline": False,
            "alignment": "left",
            "outline": False,
            "shadow": False,
            "opacity": 100
        }

        if self.active_text() is None:
            return

        if self._inline is not None:

            index, mark = self._edit_data

            mark = dict(mark)
            mark.update(defaults)

            self._edit_data = (index, mark)

            self.apply_inline_format()
            self.position_text_editor()

        elif self.tool == "select":

            marks = list(self.marks)

            mark = dict(marks[self._selected])

            mark.update(defaults)

            marks[self._selected] = mark

            self.commit(marks)

        else:

            self._text_defaults.update(defaults)

        self.refresh_text_panel()

    # ------------------------------------------
    # FONT AND TEXT DOCUMENT
    # ------------------------------------------

    def annotation_font(self, mark):

        if mark["tool"] != "text":

            return super().annotation_font(mark)

        font = QFont()

        font.setFamilies([
            mark.get("font_family", "Segoe UI"),
            "Segoe UI Emoji"
        ])

        font.setPixelSize(
            self.annotation_size(mark)
        )

        font.setBold(
            mark.get("bold", True)
        )

        font.setItalic(
            mark.get("italic", False)
        )

        font.setUnderline(
            mark.get("underline", False)
        )

        return font

    def make_text_document(self, mark, shadow=False):

        document = QTextDocument()

        document.setDocumentMargin(0)

        document.setDefaultFont(
            self.annotation_font(mark)
        )

        option = QTextOption()

        option.setWrapMode(
            QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere
        )

        option.setAlignment(
            ALIGNMENTS.get(
                mark.get("alignment", "left"),
                Qt.AlignmentFlag.AlignLeft
            )
        )

        document.setDefaultTextOption(option)

        document.setPlainText(
            mark["text"]
        )

        document.setTextWidth(
            max(20, self.text_width(mark))
        )

        cursor = QTextCursor(document)

        cursor.select(
            QTextCursor.SelectionType.Document
        )

        char_format = QTextCharFormat()

        char_format.setFont(
            self.annotation_font(mark)
        )

        if shadow:

            char_format.setForeground(
                QColor(0, 0, 0, 165)
            )

        else:

            char_format.setForeground(
                QColor(mark["color"])
            )

            if mark.get("outline", False):

                pen = QPen(QColor("#000000"))

                pen.setWidthF(
                    max(
                        1.0,
                        self.annotation_size(mark) / 20
                    )
                )

                pen.setJoinStyle(
                    Qt.PenJoinStyle.RoundJoin
                )

                char_format.setTextOutline(pen)

        cursor.mergeCharFormat(
            char_format
        )

        block_format = QTextBlockFormat()

        block_format.setAlignment(
            option.alignment()
        )

        cursor.mergeBlockFormat(
            block_format
        )

        return document

    def annotation_bounds(self, mark):

        if mark["tool"] != "text":

            return super().annotation_bounds(mark)

        document = self.make_text_document(mark)

        point = mark["points"][0]

        return QRectF(
            point.x(),
            point.y(),
            max(20, self.text_width(mark)),
            max(
                12,
                document.size().height() + 2
            )
        )

    # ------------------------------------------
    # INLINE EDITOR
    # ------------------------------------------

    def begin_text(self, point, index=None):

        super().begin_text(point, index)

        if self._inline is None:
            return

        current_index, mark = self._edit_data

        mark = dict(mark)

        if index is None:

            mark.update(self._text_defaults)

        self._edit_data = (
            current_index, mark
        )

        self.apply_inline_format()
        self.position_text_editor()
        self.invalidate()
        self.refresh_text_panel()

    def apply_inline_format(self):

        editor = self._inline

        if editor is None:
            return

        _, mark = self._edit_data

        font = self.annotation_font(mark)

        color = QColor(mark["color"])

        previous_cursor = editor.textCursor()

        previous_signals = editor.blockSignals(True)

        try:

            editor.setFont(font)

            editor.document().setDefaultFont(font)

            cursor = QTextCursor(
                editor.document()
            )

            cursor.select(
                QTextCursor.SelectionType.Document
            )

            char_format = QTextCharFormat()

            char_format.setFont(font)
            char_format.setForeground(color)

            cursor.mergeCharFormat(char_format)

            block_format = QTextBlockFormat()

            block_format.setAlignment(
                ALIGNMENTS.get(
                    mark.get("alignment", "left"),
                    Qt.AlignmentFlag.AlignLeft
                )
            )

            cursor.mergeBlockFormat(block_format)

            editor.setTextCursor(
                previous_cursor
            )

            if not previous_cursor.hasSelection():

                editor.setCurrentCharFormat(
                    char_format
                )

            editor.setStyleSheet(f"""
                QTextEdit {{
                    background: #161A24;
                    color: {color.name()};
                    border: 1px solid #A78BFA;
                    border-radius: 4px;
                    padding: 2px;
                    selection-background-color: #67529C;
                    selection-color: white;
                }}
            """)

        finally:

            editor.blockSignals(
                previous_signals
            )

    def finish_text(self, save=True):

        editing = self._inline is not None

        super().finish_text(save)

        if editing:

            self.invalidate()

        self.refresh_text_panel()

    # ------------------------------------------
    # FINAL TEXT RENDERING
    # ------------------------------------------

    def draw_mark(self, painter, mark):

        if mark["tool"] != "text":

            super().draw_mark(
                painter, mark
            )

            return

        # Не показываем старый текст под полем
        # во время его редактирования.

        if self._inline is not None:

            index, _ = self._edit_data

            if (
                index is not None
                and 0 <= index < len(self.marks)
                and self.marks[index] is mark
            ):

                return

        bounds = self.annotation_bounds(mark)

        center = bounds.center()

        painter.save()

        try:

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            painter.setRenderHint(
                QPainter.RenderHint.TextAntialiasing
            )

            painter.setOpacity(
                painter.opacity()
                * mark.get("opacity", 100) / 100
            )

            # Сохраняем вращение текста.

            painter.translate(center)

            painter.rotate(
                self.rotation_angle(mark)
            )

            painter.translate(
                -center.x(),
                -center.y()
            )

            painter.translate(
                bounds.topLeft()
            )

            if mark.get("shadow", False):

                shadow = self.make_text_document(
                    mark, shadow=True
                )

                offset = max(
                    2,
                    self.annotation_size(mark) / 12
                )

                painter.save()

                painter.translate(offset, offset)

                shadow.drawContents(painter)

                painter.restore()

            document = self.make_text_document(mark)

            document.drawContents(painter)

        finally:

            painter.restore()

    # ------------------------------------------
    # PANEL POSITION AND SYNCHRONIZATION
    # ------------------------------------------

    def refresh_text_panel(self):

        panel = self._text_panel

        if panel is None:
            return

        if self._syncing_text:
            return

        mark = self.active_text()

        if (
            mark is None
            or self.selection.isEmpty()
            or not self.toolbar.isVisible()
            or self.mode is not None
            or self._moving is not None
            or self._transform is not None
            or self._rotation_drag is not None
        ):

            panel.hide()
            return

        self._syncing_text = True

        try:

            self.text_font_box.setCurrentFont(
                QFont(
                    mark.get(
                        "font_family",
                        "Segoe UI"
                    )
                )
            )

            self.text_size_box.setValue(
                self.annotation_size(mark)
            )

            for name, button in self.text_style_buttons.items():

                button.setChecked(
                    mark.get(
                        name,
                        name == "bold"
                    )
                )

            for name, button in self.text_align_buttons.items():

                button.setChecked(
                    mark.get(
                        "alignment", "left"
                    ) == name
                )

            selected_color = QColor(
                mark["color"]
            ).name().lower()

            for color, button in self.text_color_buttons.items():

                button.setChecked(
                    color.lower() == selected_color
                )

            self.text_custom_color.setIcon(
                color_icon(selected_color)
            )

            opacity = int(
                mark.get("opacity", 100)
            )

            self.text_opacity_slider.setValue(opacity)

            self.text_opacity_label.setText(
                f"{opacity}%"
            )

        finally:

            self._syncing_text = False

        panel.adjustSize()

        width = panel.width()
        height = panel.height()

        toolbar_rect = self.toolbar.geometry()

        x = max(
            4,
            min(
                toolbar_rect.right() - width + 1,
                self.width() - width - 4
            )
        )

        candidates = [
            toolbar_rect.bottom() + 8,
            self.selection.top() - height - 8,
            toolbar_rect.top() - height - 8
        ]

        y = None

        for candidate in candidates:

            if (
                candidate >= 4
                and candidate + height
                <= self.height() - 4
            ):

                y = candidate
                break

        if y is None:

            y = max(
                4,
                min(
                    toolbar_rect.top() - height - 8,
                    self.height() - height - 4
                )
            )

        panel.move(x, y)

        panel.show()
        panel.raise_()

        if self._inline is not None:

            self._inline.raise_()

    # ------------------------------------------
    # EXISTING TOOLS INTEGRATION
    # ------------------------------------------

    def position_toolbar(self):

        super().position_toolbar()

        self.refresh_text_panel()

    def set_tool(self, tool):

        super().set_tool(tool)

        self.refresh_text_panel()

    def mousePressEvent(self, event):

        super().mousePressEvent(event)

        self.refresh_text_panel()

    def mouseReleaseEvent(self, event):

        super().mouseReleaseEvent(event)

        self.refresh_text_panel()

    def undo(self):

        super().undo()

        self.refresh_text_panel()

    def redo(self):

        super().redo()

        self.refresh_text_panel()

    def reset_selection(self):

        super().reset_selection()

        if self._text_panel is not None:

            self._text_panel.hide()
