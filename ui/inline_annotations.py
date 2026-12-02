from ui.localization import tr
from PySide6.QtCore import Qt, QPointF, QRectF, QSize

from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImageReader
)

from PySide6.QtWidgets import (
    QLineEdit,
    QToolButton,
    QMenu,
    QFileDialog,
    QMessageBox
)

from ui.icons import make_icon


STICKERS = [
    ("😂", "Laugh"),
    ("🔥", "Fire"),
    ("❤️", "Heart"),
    ("👍", "Like"),
    ("😎", "Cool"),
    ("💀", "Skull"),
    ("🚀", "Rocket"),
    ("🎯", "Target"),
    ("👀", "Eyes"),
    ("🤡", "Clown"),
    ("✅", "Check"),
    ("❌", "Cross"),
    ("⚠️", "Warning"),
    ("⭐", "Star"),
    ("💯", "Perfect"),
    ("🤔", "Thinking"),
    ("💜", "Purple heart"),
    ("✨", "Sparkles"),
    ("😡", "Angry"),
    ("🎉", "Party"),
    ("🌙", "Moon"),
    ("🐇", "Rabbit"),
    ("💩", "Poop"),
    ("🗿", "Moai")
]


class InlineTextEdit(QLineEdit):

    def __init__(self, owner):

        super().__init__(owner)

        self.owner = owner

    def keyPressEvent(self, event):

        key = event.key()

        ctrl = bool(
            event.modifiers()
            & Qt.KeyboardModifier.ControlModifier
        )

        if key == Qt.Key.Key_Escape:

            self.owner.finish_text(False)

            return

        if key in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter
        ):

            self.owner.finish_text()

            return

        if ctrl and key == Qt.Key.Key_S:

            self.owner.export("save")

            return

        super().keyPressEvent(event)


class InlineAnnotationsMixin:

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self._inline = None
        self._edit_data = None
        self._moving = None
        self._sticker = None

    # ---------------------------------------------
    # STICKER TOOLBAR
    # ---------------------------------------------

    def build_toolbar(self):

        super().build_toolbar()

        button = QToolButton(self.toolbar)

        button.setIcon(make_icon("sticker"))
        button.setIconSize(QSize(19, 19))
        button.setFixedSize(34, 34)
        button.setCheckable(True)

        button.setToolTip(
            "Emoji and stickers"
        )

        button.setAccessibleName(
            "Emoji and stickers"
        )

        button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )

        button.setStyleSheet("""
            QToolButton::menu-indicator {
                image: none;
                width: 0px;
            }
        """)

        menu = QMenu(button)

        for emoji, name in STICKERS:

            action = menu.addAction(
                f"{emoji}  {name}"
            )

            action.triggered.connect(
                lambda checked=False, e=emoji:
                self.choose_emoji(e)
            )

        menu.addSeparator()

        action = menu.addAction(
            make_icon("upload"), "Import PNG sticker..."
        )

        action.triggered.connect(
            self.import_sticker
        )

        button.setMenu(menu)

        self.tool_buttons["sticker"] = button

        first_row = self.toolbar_tools_layout

        index = first_row.indexOf(
            self.tool_buttons["text"]
        )

        first_row.insertWidget(
            index + 1,
            button
        )

        self.toolbar.adjustSize()

    # ---------------------------------------------
    # CHOOSE STICKER
    # ---------------------------------------------

    def choose_emoji(self, emoji):

        self._sticker = ("emoji", emoji)

        self.set_tool("sticker")

    def import_sticker(self):

        self.finish_text()

        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Import sticker"),
            "",
            tr("PNG images (*.png)")
        )

        if not path:
            return

        reader = QImageReader(path)

        reader.setAutoTransform(True)

        size = reader.size()

        if (
            not size.isValid()
            or size.width() > 4096
            or size.height() > 4096
        ):

            QMessageBox.warning(
                self,
                tr("Invalid sticker"),
                tr("Use a PNG up to 4096 x 4096 pixels.")
            )

            return

        image = reader.read()

        if image.isNull():

            QMessageBox.warning(
                self,
                tr("Sticker error"),
                reader.errorString()
            )

            return

        if max(
            image.width(),
            image.height()
        ) > 512:

            image = image.scaled(
                512,
                512,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

        self._sticker = ("image", image)

        self.set_tool("sticker")

    # ---------------------------------------------
    # FONT AND BOUNDS
    # ---------------------------------------------

    def annotation_font(self, mark):

        if mark["tool"] == "sticker":

            font = QFont("Segoe UI Emoji")

            font.setPixelSize(
                max(24, mark["width"] * 14)
            )

        else:

            font = QFont()

            font.setFamilies([
                "Segoe UI",
                "Segoe UI Emoji"
            ])

            font.setPixelSize(
                max(14, mark["width"] * 5)
            )

            font.setBold(True)

        return font

    def annotation_bounds(self, mark):

        point = mark["points"][0]

        if (
            mark["tool"] == "sticker"
            and mark["kind"] == "image"
        ):

            image = mark["image"]

            size = max(
                24, mark["width"] * 14
            )

            scale = size / max(
                image.width(),
                image.height()
            )

            return QRectF(
                point.x(),
                point.y(),
                image.width() * scale,
                image.height() * scale
            )

        font = self.annotation_font(mark)

        metrics = QFontMetricsF(font)

        text = mark["text"]

        return QRectF(
            point.x(),
            point.y(),
            max(
                1,
                metrics.horizontalAdvance(text)
            ) + 4,
            metrics.height() + 2
        )

    def hit_annotation(self, point):

        for index in range(
            len(self.marks) - 1,
            -1,
            -1
        ):

            mark = self.marks[index]

            if mark["tool"] not in (
                "text",
                "sticker"
            ):

                continue

            bounds = self.annotation_bounds(mark)

            bounds.adjust(-5, -5, 5, 5)

            if bounds.contains(point):

                return index

        return None

    # ---------------------------------------------
    # INLINE TEXT EDITOR
    # ---------------------------------------------

    def begin_text(self, point, index=None):

        self.finish_text()

        if index is None:

            mark = {
                "tool": "text",
                "points": [QPointF(point)],
                "text": "",
                "color": QColor(self.color),
                "width": self.thickness
            }

        else:

            mark = dict(self.marks[index])

        edit = InlineTextEdit(self)

        self._inline = edit

        self._edit_data = (
            index,
            mark
        )

        edit.setFont(
            self.annotation_font(mark)
        )

        edit.setMaxLength(500)

        edit.setPlaceholderText(
            "Type here..."
        )

        edit.setText(mark["text"])

        edit.setStyleSheet(f"""
            QLineEdit {{
                background: #161A24;
                color: {mark["color"].name()};
                border: 1px solid #A78BFA;
                border-radius: 4px;
                padding: 3px 5px;
                selection-background-color: #67529C;
                selection-color: white;
            }}
        """)

        edit.textChanged.connect(
            self.position_text_editor
        )

        self.position_text_editor()

        edit.show()
        edit.raise_()
        edit.setFocus()

        if index is not None:

            edit.selectAll()

    def position_text_editor(self, *args):

        if self._inline is None:
            return

        edit = self._inline

        _, mark = self._edit_data

        point = mark["points"][0]

        metrics = QFontMetricsF(
            edit.font()
        )

        desired_width = max(
            140,
            int(
                metrics.horizontalAdvance(
                    edit.text()
                )
            ) + 24
        )

        width = min(
            desired_width,
            self.width()
        )

        height = int(
            metrics.height()
        ) + 12

        x = (
            self.selection.x()
            + int(point.x())
            - 5
        )

        y = (
            self.selection.y()
            + int(point.y())
            - 5
        )

        x = max(
            0,
            min(x, self.width() - width)
        )

        y = max(
            0,
            min(y, self.height() - height)
        )

        edit.setGeometry(
            x, y, width, height
        )

    def finish_text(self, save=True):

        if self._inline is None:
            return

        edit = self._inline

        index, mark = self._edit_data

        text = edit.text()

        self._inline = None
        self._edit_data = None

        edit.hide()
        edit.deleteLater()

        if save and text.strip():

            mark = dict(mark)

            mark["text"] = text

            marks = list(self.marks)

            if index is None:

                marks.append(mark)

            else:

                marks[index] = mark

            self.commit(marks)

        self.setFocus()

    # ---------------------------------------------
    # MOUSE INTERACTION
    # ---------------------------------------------

    def mousePressEvent(self, event):

        if self._inline is not None:

            if (
                event.button()
                == Qt.MouseButton.RightButton
            ):

                self.finish_text(False)

            else:

                self.finish_text()

                return

        if (
            event.button()
            == Qt.MouseButton.LeftButton
            and not self.selection.isEmpty()
        ):

            point = event.position().toPoint()

            if self.selection.contains(point):

                local = self.local_point(point)

                if self.tool == "text":

                    self.begin_text(local)

                    return

                if self.tool == "sticker":

                    if self._sticker is None:
                        return

                    kind, content = self._sticker

                    mark = {
                        "tool": "sticker",
                        "kind": kind,
                        "points": [QPointF(local)],
                        "color": QColor(self.color),
                        "width": self.thickness
                    }

                    if kind == "image":

                        mark["image"] = content

                    else:

                        mark["text"] = content

                    self.commit(
                        self.marks + [mark]
                    )

                    return

                if (
                    self.tool == "select"
                    and not self.hit_corner(point)
                ):

                    index = self.hit_annotation(
                        local
                    )

                    if index is not None:

                        self._moving = {
                            "index": index,
                            "origin": QPointF(local),
                            "before": list(self.marks)
                        }

                        self.setCursor(
                            Qt.CursorShape.SizeAllCursor
                        )

                        return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):

        if self._moving is None:

            super().mouseMoveEvent(event)

            return

        local = self.local_point(
            event.position().toPoint()
        )

        state = self._moving

        index = state["index"]

        original = state["before"][index]

        delta = local - state["origin"]

        bounds = self.annotation_bounds(
            original
        )

        dx = max(
            -bounds.left(),
            min(
                delta.x(),
                self.selection.width()
                - bounds.right()
            )
        )

        dy = max(
            -bounds.top(),
            min(
                delta.y(),
                self.selection.height()
                - bounds.bottom()
            )
        )

        mark = dict(original)

        mark["points"] = [
            p + QPointF(dx, dy)
            for p in original["points"]
        ]

        marks = list(state["before"])

        marks[index] = mark

        self.marks = marks

        self.invalidate()

    def mouseReleaseEvent(self, event):

        if (
            self._moving is not None
            and event.button()
            == Qt.MouseButton.LeftButton
        ):

            self.mouseMoveEvent(event)

            state = self._moving

            self._moving = None

            index = state["index"]

            original = state["before"][index]

            current = self.marks[index]

            if (
                original["points"]
                != current["points"]
            ):

                self.undo_stack.append(
                    state["before"]
                )

                self.redo_stack.clear()

            self.invalidate()

            return

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):

        if (
            self.tool == "select"
            and event.button()
            == Qt.MouseButton.LeftButton
        ):

            point = self.local_point(
                event.position().toPoint()
            )

            index = self.hit_annotation(point)

            if index is not None:

                mark = self.marks[index]

                if mark["tool"] == "text":

                    self._moving = None

                    self.begin_text(
                        mark["points"][0],
                        index
                    )

                    return

        super().mouseDoubleClickEvent(event)

    # ---------------------------------------------
    # RENDERING
    # ---------------------------------------------

    def draw_mark(self, painter, mark):

        if mark["tool"] not in (
            "text",
            "sticker"
        ):

            super().draw_mark(
                painter, mark
            )

            return

        painter.save()

        bounds = self.annotation_bounds(mark)

        if (
            mark["tool"] == "sticker"
            and mark["kind"] == "image"
        ):

            painter.drawImage(
                bounds,
                mark["image"],
                QRectF(mark["image"].rect())
            )

        else:

            font = self.annotation_font(mark)

            painter.setFont(font)

            painter.setPen(
                mark["color"]
            )

            metrics = QFontMetricsF(font)

            point = QPointF(
                bounds.x(),
                bounds.y() + metrics.ascent()
            )

            painter.drawText(
                point,
                mark["text"]
            )

        painter.restore()

    # ---------------------------------------------
    # EXISTING TOOLS INTEGRATION
    # ---------------------------------------------

    def erase_mark(self, point):

        index = self.hit_annotation(point)

        if index is not None:

            marks = list(self.marks)

            marks.pop(index)

            self.commit(marks)

            return

        super().erase_mark(point)

    def set_tool(self, tool):

        self.finish_text()

        super().set_tool(tool)

    def choose_color(self):

        self.finish_text()

        super().choose_color()

    def undo(self):

        self.finish_text()

        super().undo()

    def redo(self):

        self.finish_text()

        super().redo()

    def reset_selection(self):

        self.finish_text(False)

        self._moving = None

        super().reset_selection()

    def export(self, action):

        self.finish_text()

        super().export(action)

    def complete(self, result):

        self.finish_text(False)

        super().complete(result)
