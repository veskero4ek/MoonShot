import math

from PySide6.QtCore import Qt, QPointF, QRectF

from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPen,
    QPixmap,
    QCursor,
    QTextOption
)

from PySide6.QtWidgets import QTextEdit

from ui.presentation import ui_color
from ui.inline_annotations import InlineAnnotationsMixin


ACCENT = "#A78BFA"

TEXT_FLAGS = (
    Qt.AlignmentFlag.AlignLeft.value
    | Qt.AlignmentFlag.AlignTop.value
    | Qt.TextFlag.TextWordWrap.value
    | Qt.TextFlag.TextWrapAnywhere.value
)


def clamp(value, minimum, maximum):

    return max(minimum, min(value, maximum))


class TransformTextEdit(QTextEdit):

    def __init__(self, owner):

        super().__init__(owner)

        self.owner = owner

        self.setAcceptRichText(False)

        self.setWordWrapMode(
            QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere
        )

        self.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.document().setDocumentMargin(3)

    def keyPressEvent(self, event):

        key = event.key()

        modifiers = event.modifiers()

        shift = bool(
            modifiers & Qt.KeyboardModifier.ShiftModifier
        )

        ctrl = bool(
            modifiers & Qt.KeyboardModifier.ControlModifier
        )

        if key == Qt.Key.Key_Escape:

            self.owner.finish_text(False)

            self.owner.set_tool("select")

            return

        if key in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter
        ) and not shift:

            self.owner.finish_text()

            self.owner.set_tool("select")

            return

        if ctrl and key == Qt.Key.Key_S:

            self.owner.export("save")

            return

        super().keyPressEvent(event)


class TransformAnnotationsMixin(InlineAnnotationsMixin):

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self._selected = None
        self._transform = None

    # ------------------------------------------------
    # SIZE AND FONT
    # ------------------------------------------------

    def annotation_size(self, mark):

        if mark["tool"] == "text":

            default = max(
                14, mark["width"] * 5
            )

        else:

            default = max(
                24, mark["width"] * 14
            )

        return int(
            mark.get("size_px", default)
        )

    def annotation_font(self, mark):

        font = super().annotation_font(mark)

        font.setPixelSize(
            self.annotation_size(mark)
        )

        return font

    def text_width(self, mark):

        if "box_width" in mark:

            return float(mark["box_width"])

        metrics = QFontMetricsF(
            self.annotation_font(mark)
        )

        lines = mark["text"].split("\n")

        width = max(
            metrics.horizontalAdvance(line)
            for line in lines
        )

        return max(40.0, width + 8)

    def annotation_bounds(self, mark):

        point = mark["points"][0]

        if mark["tool"] == "text":

            font = self.annotation_font(mark)

            metrics = QFontMetricsF(font)

            width = self.text_width(mark)

            measured = metrics.boundingRect(
                QRectF(0, 0, width, 100000),
                TEXT_FLAGS,
                mark["text"] or " "
            )

            height = max(
                metrics.height(),
                measured.height()
            ) + 4

            return QRectF(
                point.x(),
                point.y(),
                width,
                height
            )

        if (
            mark["tool"] == "sticker"
            and mark["kind"] == "image"
        ):

            image = mark["image"]

            size = self.annotation_size(mark)

            ratio = size / max(
                image.width(),
                image.height()
            )

            return QRectF(
                point.x(),
                point.y(),
                image.width() * ratio,
                image.height() * ratio
            )

        return super().annotation_bounds(mark)

    # ------------------------------------------------
    # MULTILINE INLINE TEXT
    # ------------------------------------------------

    def begin_text(self, point, index=None):

        self.finish_text()

        if index is None:

            available = max(
                40,
                self.selection.width() - point.x()
            )

            mark = {
                "tool": "text",
                "points": [QPointF(point)],
                "text": "",
                "color": QColor(self.color),
                "width": self.thickness,
                "size_px": max(
                    14, self.thickness * 5
                ),
                "box_width": min(
                    240, available
                )
            }

        else:

            mark = dict(self.marks[index])

            mark["box_width"] = self.text_width(mark)

        editor = TransformTextEdit(self)

        self._inline = editor

        self._edit_data = (
            index, mark
        )

        editor.setFont(
            self.annotation_font(mark)
        )

        editor.setPlaceholderText(
            "Type here..."
        )

        editor.setPlainText(
            mark["text"]
        )

        editor.setStyleSheet(f"""
            QTextEdit {{
                background: #161A24;
                color: {mark["color"].name()};
                border: 1px solid #A78BFA;
                border-radius: 4px;
                selection-background-color: #67529C;
                selection-color: white;
                padding: 2px;
            }}
        """)

        editor.textChanged.connect(
            self.position_text_editor
        )

        self.position_text_editor()

        editor.show()
        editor.raise_()
        editor.setFocus()

        if index is not None:

            editor.selectAll()

    def position_text_editor(self, *args):

        if self._inline is None:
            return

        editor = self._inline

        _, mark = self._edit_data

        preview = dict(mark)

        preview["text"] = editor.toPlainText()

        bounds = self.annotation_bounds(
            preview
        )

        width = min(
            max(100, int(bounds.width()) + 12),
            self.width()
        )

        height = min(
            max(36, int(bounds.height()) + 12),
            self.height()
        )

        point = mark["points"][0]

        x = self.selection.x() + point.x()

        y = self.selection.y() + point.y()

        x = clamp(
            int(x) - 5,
            0,
            self.width() - width
        )

        y = clamp(
            int(y) - 5,
            0,
            self.height() - height
        )

        editor.setGeometry(
            x, y, width, height
        )

    def finish_text(self, save=True):

        if self._inline is None:
            return

        editor = self._inline

        index, mark = self._edit_data

        text = editor.toPlainText()

        self._inline = None
        self._edit_data = None

        editor.hide()
        editor.deleteLater()

        if save and text.strip():

            mark = dict(mark)

            mark["text"] = text

            marks = list(self.marks)

            if index is None:

                marks.append(mark)

                self._selected = len(marks) - 1

            else:

                marks[index] = mark

                self._selected = index

            self.commit(marks)

        self.setFocus()
        self.update()

    # ------------------------------------------------
    # SELECTED OBJECT
    # ------------------------------------------------

    def selected_mark(self):

        index = self._selected

        if index is None:
            return None

        if not 0 <= index < len(self.marks):
            return None

        mark = self.marks[index]

        if mark["tool"] not in (
            "text", "sticker"
        ):

            return None

        return mark

    def selected_bounds(self):

        mark = self.selected_mark()

        if mark is None:
            return None

        return self.annotation_bounds(mark)

    def transform_handles(self):

        bounds = self.selected_bounds()

        if bounds is None:
            return {}

        handles = {
            "scale": bounds.bottomRight()
        }

        mark = self.selected_mark()

        if mark["tool"] == "text":

            handles["width"] = QPointF(
                bounds.right(),
                bounds.center().y()
            )

        return handles

    def hit_transform_handle(self, point):

        if self.tool != "select":
            return None

        local = self.local_point(point)

        for name, handle in self.transform_handles().items():

            if (
                abs(local.x() - handle.x()) <= 8
                and
                abs(local.y() - handle.y()) <= 8
            ):

                return name

        return None

    # ------------------------------------------------
    # MOUSE PRESS
    # ------------------------------------------------

    def mousePressEvent(self, event):

        if (
            self._inline is None
            and event.button() == Qt.MouseButton.LeftButton
            and self.tool == "select"
            and not self.selection.isEmpty()
        ):

            point = event.position().toPoint()

            handle = self.hit_transform_handle(
                point
            )

            if handle is not None:

                mark = self.selected_mark()

                self._transform = {
                    "index": self._selected,
                    "handle": handle,
                    "before": list(self.marks),
                    "mark": dict(mark),
                    "bounds": self.annotation_bounds(mark),
                    "origin": self.local_point(point)
                }

                self.setCursor(
                    Qt.CursorShape.SizeHorCursor
                    if handle == "width"
                    else Qt.CursorShape.SizeFDiagCursor
                )

                return

            if (
                self.selection.contains(point)
                and not self.hit_corner(point)
            ):

                self._selected = self.hit_annotation(
                    self.local_point(point)
                )

            else:

                self._selected = None

            self.update()

        previous_count = len(self.marks)

        super().mousePressEvent(event)

        if (
            self.tool == "sticker"
            and len(self.marks) > previous_count
        ):

            self._selected = len(self.marks) - 1

    # ------------------------------------------------
    # RESIZE
    # ------------------------------------------------

    def update_transform(self, point):

        state = self._transform

        mark = dict(state["mark"])

        bounds = state["bounds"]

        position = mark["points"][0]

        delta = (
            self.local_point(point)
            - state["origin"]
        )

        max_width = max(
            20,
            self.selection.width() - position.x()
        )

        max_height = max(
            20,
            self.selection.height() - position.y()
        )

        if state["handle"] == "width":

            width = bounds.width() + delta.x()

            mark["box_width"] = clamp(
                width,
                min(30, max_width),
                max_width
            )

        else:

            old_width = max(
                1.0, bounds.width()
            )

            old_height = max(
                1.0, bounds.height()
            )

            # Масштаб с сохранением пропорций
            factor = 1 + (
                delta.x() * old_width
                + delta.y() * old_height
            ) / (
                old_width ** 2
                + old_height ** 2
            )

            original_size = self.annotation_size(
                mark
            )

            max_factor = min(
                max_width / old_width,
                max_height / old_height,
                800 / max(1, original_size)
            )

            minimum = min(
                8 / max(1, original_size),
                max_factor
            )

            factor = clamp(
                factor,
                minimum,
                max_factor
            )

            mark["size_px"] = max(
                8,
                round(original_size * factor)
            )

            if mark["tool"] == "text":

                mark["box_width"] = max(
                    20,
                    self.text_width(state["mark"])
                    * factor
                )

        marks = list(state["before"])

        marks[state["index"]] = mark

        self.marks = marks

        self.invalidate()

    def mouseMoveEvent(self, event):

        point = event.position().toPoint()

        if self._transform is not None:

            self.update_transform(point)

            return

        super().mouseMoveEvent(event)

        if (
            self.tool == "select"
            and self.mode is None
            and self._moving is None
        ):

            handle = self.hit_transform_handle(
                point
            )

            if handle == "width":

                self.setCursor(
                    Qt.CursorShape.SizeHorCursor
                )

            elif handle == "scale":

                self.setCursor(
                    Qt.CursorShape.SizeFDiagCursor
                )

            elif (
                self.selection.contains(point)
                and self.hit_annotation(
                    self.local_point(point)
                ) is not None
            ):

                self.setCursor(
                    Qt.CursorShape.SizeAllCursor
                )

    def mouseReleaseEvent(self, event):

        if (
            self._transform is not None
            and event.button() == Qt.MouseButton.LeftButton
        ):

            self.update_transform(
                event.position().toPoint()
            )

            state = self._transform

            self._transform = None

            original = state["mark"]

            current = self.marks[
                state["index"]
            ]

            if (
                original.get("size_px")
                != current.get("size_px")
                or
                original.get("box_width")
                != current.get("box_width")
            ):

                self.undo_stack.append(
                    state["before"]
                )

                self.redo_stack.clear()

            self.invalidate()

            return

        super().mouseReleaseEvent(event)

    # ------------------------------------------------
    # STICKER CURSOR
    # ------------------------------------------------

    def update_sticker_cursor(self):

        if self._sticker is None:
            return

        kind, content = self._sticker

        pixmap = QPixmap(48, 48)

        pixmap.fill(
            Qt.GlobalColor.transparent
        )

        painter = QPainter(pixmap)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform
        )

        if kind == "image":

            ratio = 44 / max(
                content.width(),
                content.height()
            )

            target = QRectF(
                1,
                1,
                content.width() * ratio,
                content.height() * ratio
            )

            painter.drawImage(
                target,
                content,
                QRectF(content.rect())
            )

        else:

            font = QFont("Segoe UI Emoji")

            font.setPixelSize(36)

            painter.setFont(font)

            painter.setPen(
                QColor("#FFFFFF")
            )

            painter.drawText(
                pixmap.rect(),
                Qt.AlignmentFlag.AlignCenter.value,
                content
            )

        painter.end()

        # Верхний левый угол курсора
        # является точкой вставки.
        self.setCursor(
            QCursor(pixmap, 0, 0)
        )

    def set_tool(self, tool):

        super().set_tool(tool)

        if tool == "sticker":

            self.update_sticker_cursor()

        elif tool != "select":

            self._selected = None

        self.update()

    # ------------------------------------------------
    # RENDER TEXT
    # ------------------------------------------------

    def draw_mark(self, painter, mark):

        if mark["tool"] != "text":

            super().draw_mark(
                painter, mark
            )

            return

        painter.save()

        painter.setFont(
            self.annotation_font(mark)
        )

        painter.setPen(
            mark["color"]
        )

        painter.drawText(
            self.annotation_bounds(mark),
            TEXT_FLAGS,
            mark["text"]
        )

        painter.restore()

    # ------------------------------------------------
    # SELECTION OUTLINE
    # ------------------------------------------------

    def paintEvent(self, event):

        super().paintEvent(event)

        if (
            self.tool != "select"
            or self._inline is not None
        ):

            return

        bounds = self.selected_bounds()

        if bounds is None:
            return

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.translate(
            self.selection.x(),
            self.selection.y()
        )

        pen = QPen(
            QColor(ui_color(ACCENT))
        )

        pen.setWidthF(1.3)

        painter.setPen(pen)

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

        painter.drawRect(bounds)

        painter.setBrush(
            QColor(ui_color("#C4B5FD"))
        )

        painter.setPen(
            QColor(ui_color("#171C29"))
        )

        for name, point in self.transform_handles().items():

            if name == "width":

                rect = QRectF(
                    point.x() - 4,
                    point.y() - 7,
                    8,
                    14
                )

            else:

                rect = QRectF(
                    point.x() - 5,
                    point.y() - 5,
                    10,
                    10
                )

            painter.drawRoundedRect(
                rect, 2, 2
            )

        painter.end()

    # ------------------------------------------------
    # UNDO / REDO / ERASE
    # ------------------------------------------------

    def undo(self):

        super().undo()

        self._selected = None
        self._transform = None

        self.update()

    def redo(self):

        super().redo()

        self._selected = None
        self._transform = None

        self.update()

    def erase_mark(self, point):

        super().erase_mark(point)

        self._selected = None

        self.update()

    def reset_selection(self):

        self._selected = None

        self._transform = None

        super().reset_selection()
