import math

from PySide6.QtCore import Qt, QPointF, QRectF

from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QFont,
    QPolygonF
)

from ui.presentation import ui_color
from ui.transform_annotations import (
    TransformAnnotationsMixin
)


ACCENT = "#A78BFA"


def normalize_angle(angle):

    return (angle + 180) % 360 - 180


def rotate_point(point, center, angle):

    radians = math.radians(angle)

    cosine = math.cos(radians)
    sine = math.sin(radians)

    dx = point.x() - center.x()
    dy = point.y() - center.y()

    return QPointF(
        center.x() + dx * cosine - dy * sine,
        center.y() + dx * sine + dy * cosine
    )


class RotationAnnotationsMixin(
    TransformAnnotationsMixin
):

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self._rotation_drag = None

    # -----------------------------------------
    # GEOMETRY
    # -----------------------------------------

    def rotation_angle(self, mark):

        return float(
            mark.get("rotation", 0)
        )

    def rotated_point(self, mark, point):

        bounds = self.annotation_bounds(mark)

        return rotate_point(
            point,
            bounds.center(),
            self.rotation_angle(mark)
        )

    def rotated_polygon(self, mark):

        bounds = self.annotation_bounds(mark)

        points = [
            bounds.topLeft(),
            bounds.topRight(),
            bounds.bottomRight(),
            bounds.bottomLeft()
        ]

        return QPolygonF([
            self.rotated_point(mark, point)
            for point in points
        ])

    # -----------------------------------------
    # HIT TESTING
    # -----------------------------------------

    def hit_annotation(self, point):

        for index in range(
            len(self.marks) - 1, -1, -1
        ):

            mark = self.marks[index]

            if mark["tool"] not in (
                "text", "sticker"
            ):

                continue

            bounds = self.annotation_bounds(mark)

            local = rotate_point(
                point,
                bounds.center(),
                -self.rotation_angle(mark)
            )

            expanded = bounds.adjusted(
                -5, -5, 5, 5
            )

            if expanded.contains(local):

                return index

        return None

    # -----------------------------------------
    # TRANSFORM HANDLES
    # -----------------------------------------

    def transform_handles(self):

        mark = self.selected_mark()

        if mark is None:
            return {}

        bounds = self.annotation_bounds(mark)

        handles = super().transform_handles()

        handles["rotate"] = QPointF(
            bounds.center().x(),
            bounds.top() - 34
        )

        return {
            name: self.rotated_point(mark, point)
            for name, point in handles.items()
        }

    # -----------------------------------------
    # MOUSE PRESS
    # -----------------------------------------

    def mousePressEvent(self, event):

        if (
            self._inline is None
            and self.tool == "select"
            and event.button()
            == Qt.MouseButton.LeftButton
        ):

            point = event.position().toPoint()

            handle = self.hit_transform_handle(
                point
            )

            if handle == "rotate":

                mark = self.selected_mark()

                if mark is None:
                    return

                bounds = self.annotation_bounds(
                    mark
                )

                center = bounds.center()

                local = self.local_point(point)

                start_angle = math.degrees(
                    math.atan2(
                        local.y() - center.y(),
                        local.x() - center.x()
                    )
                )

                self._rotation_drag = {
                    "index": self._selected,
                    "before": list(self.marks),
                    "mark": dict(mark),
                    "center": center,
                    "start_angle": start_angle,
                    "original_angle":
                        self.rotation_angle(mark)
                }

                self.setCursor(
                    Qt.CursorShape.ClosedHandCursor
                )

                self.setFocus()
                self.update()

                return

        super().mousePressEvent(event)

    # -----------------------------------------
    # ROTATION
    # -----------------------------------------

    def update_rotation(self, event):

        state = self._rotation_drag

        if state is None:
            return

        point = self.local_point(
            event.position().toPoint()
        )

        center = state["center"]

        dx = point.x() - center.x()
        dy = point.y() - center.y()

        if math.hypot(dx, dy) < 3:
            return

        current_angle = math.degrees(
            math.atan2(dy, dx)
        )

        delta = normalize_angle(
            current_angle - state["start_angle"]
        )

        angle = (
            state["original_angle"] + delta
        )

        # Shift: привязка к шагу 15 градусов.

        if (
            event.modifiers()
            & Qt.KeyboardModifier.ShiftModifier
        ):

            angle = round(angle / 15) * 15

        angle = round(
            normalize_angle(angle), 1
        )

        mark = dict(state["mark"])

        mark["rotation"] = angle

        marks = list(state["before"])

        marks[state["index"]] = mark

        self.marks = marks

        self.invalidate()

    # -----------------------------------------
    # RESIZE ROTATED OBJECTS
    # -----------------------------------------

    def update_transform(self, point):

        state = self._transform

        if state is None:
            return

        original = state["mark"]

        angle = self.rotation_angle(original)

        if abs(angle) < 0.001:

            super().update_transform(point)

            return

        local = self.local_point(point)

        origin = state["origin"]

        adjusted = rotate_point(
            local,
            origin,
            -angle
        )

        widget_point = (
            adjusted
            + QPointF(self.selection.topLeft())
        ).toPoint()

        # Используем существующий механизм
        # масштабирования в координатах объекта.

        super().update_transform(widget_point)

        current = dict(
            self.marks[state["index"]]
        )

        old_bounds = state["bounds"]

        new_bounds = self.annotation_bounds(
            current
        )

        old_anchor = rotate_point(
            old_bounds.topLeft(),
            old_bounds.center(),
            angle
        )

        new_anchor = rotate_point(
            new_bounds.topLeft(),
            new_bounds.center(),
            angle
        )

        offset = old_anchor - new_anchor

        current["points"] = [
            p + offset
            for p in current["points"]
        ]

        marks = list(self.marks)

        marks[state["index"]] = current

        self.marks = marks

        self.invalidate()

    # -----------------------------------------
    # MOVE ROTATED OBJECTS
    # -----------------------------------------

    def move_rotated_annotation(self, event):

        state = self._moving

        if state is None:
            return

        index = state["index"]

        original = state["before"][index]

        local = self.local_point(
            event.position().toPoint()
        )

        delta = local - state["origin"]

        bounds = self.rotated_polygon(
            original
        ).boundingRect()

        dx = delta.x()
        dy = delta.y()

        if bounds.width() <= self.selection.width():

            dx = max(
                -bounds.left(),
                min(
                    dx,
                    self.selection.width()
                    - bounds.right()
                )
            )

        if bounds.height() <= self.selection.height():

            dy = max(
                -bounds.top(),
                min(
                    dy,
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

    # -----------------------------------------
    # MOUSE MOVE
    # -----------------------------------------

    def mouseMoveEvent(self, event):

        if self._rotation_drag is not None:

            self.update_rotation(event)

            return

        if self._moving is not None:

            self.move_rotated_annotation(event)

            return

        super().mouseMoveEvent(event)

        if (
            self.tool == "select"
            and self._transform is None
            and self.mode is None
        ):

            handle = self.hit_transform_handle(
                event.position().toPoint()
            )

            if handle == "rotate":

                self.setCursor(
                    Qt.CursorShape.OpenHandCursor
                )

    # -----------------------------------------
    # MOUSE RELEASE
    # -----------------------------------------

    def mouseReleaseEvent(self, event):

        if (
            self._rotation_drag is not None
            and event.button()
            == Qt.MouseButton.LeftButton
        ):

            self.update_rotation(event)

            state = self._rotation_drag

            self._rotation_drag = None

            current = self.marks[
                state["index"]
            ]

            difference = normalize_angle(
                self.rotation_angle(current)
                - state["original_angle"]
            )

            if abs(difference) > 0.01:

                self.undo_stack.append(
                    state["before"]
                )

                self.redo_stack.clear()

            else:

                self.marks = state["before"]

            self.setCursor(
                Qt.CursorShape.OpenHandCursor
            )

            self.invalidate()

            return

        super().mouseReleaseEvent(event)

    # -----------------------------------------
    # RENDER ROTATED OBJECT
    # -----------------------------------------

    def draw_mark(self, painter, mark):

        if mark["tool"] not in (
            "text", "sticker"
        ):

            super().draw_mark(
                painter, mark
            )

            return

        angle = self.rotation_angle(mark)

        if abs(angle) < 0.001:

            super().draw_mark(
                painter, mark
            )

            return

        bounds = self.annotation_bounds(mark)

        center = bounds.center()

        painter.save()

        try:

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            painter.setRenderHint(
                QPainter.RenderHint.SmoothPixmapTransform
            )

            painter.translate(center)

            painter.rotate(angle)

            painter.translate(
                -center.x(),
                -center.y()
            )

            super().draw_mark(
                painter, mark
            )

        finally:

            painter.restore()

    # -----------------------------------------
    # DRAW ROTATED SELECTION FRAME
    # -----------------------------------------

    def paintEvent(self, event):

        # Отключаем старую прямоугольную рамку,
        # но сохраняем обычную отрисовку захвата.

        selected = self._selected

        self._selected = None

        try:

            super().paintEvent(event)

        finally:

            self._selected = selected

        if (
            self.tool != "select"
            or self._inline is not None
        ):

            return

        mark = self.selected_mark()

        if mark is None:
            return

        bounds = self.annotation_bounds(mark)

        handles = self.transform_handles()

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.translate(
            self.selection.x(),
            self.selection.y()
        )

        # Рамка вокруг повёрнутого объекта.

        pen = QPen(QColor(ui_color(ACCENT)))

        pen.setWidthF(1.3)

        painter.setPen(pen)

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

        painter.drawPolygon(
            self.rotated_polygon(mark)
        )

        # Линия к маркеру вращения.

        top = self.rotated_point(
            mark,
            QPointF(
                bounds.center().x(),
                bounds.top()
            )
        )

        rotate_handle = handles["rotate"]

        painter.drawLine(
            top, rotate_handle
        )

        # Круглый маркер вращения.

        painter.setBrush(
            QColor(ui_color("#C4B5FD"))
        )

        painter.setPen(
            QColor(ui_color("#171C29"))
        )

        painter.drawEllipse(
            rotate_handle, 8, 8
        )

        # Маркеры ширины и масштаба.

        for name, point in handles.items():

            if name == "rotate":
                continue

            painter.save()

            painter.translate(point)

            painter.rotate(
                self.rotation_angle(mark)
            )

            if name == "width":

                rect = QRectF(
                    -4, -7, 8, 14
                )

            else:

                rect = QRectF(
                    -5, -5, 10, 10
                )

            painter.drawRoundedRect(
                rect, 2, 2
            )

            painter.restore()

        # Отображение угла вращения.

        if self._rotation_drag is not None:

            angle = self.rotation_angle(mark)

            text = f"{angle:.0f}°"

            painter.setFont(
                QFont("Segoe UI", 10)
            )

            label_width = max(
                55,
                painter.fontMetrics()
                .horizontalAdvance(text) + 18
            )

            label = QRectF(
                rotate_handle.x() + 14,
                rotate_handle.y() - 12,
                label_width,
                24
            )

            painter.setPen(
                Qt.PenStyle.NoPen
            )

            painter.setBrush(
                QColor(ui_color("#171C29"))
            )

            painter.drawRoundedRect(
                label, 5, 5
            )

            painter.setPen(
                QColor(ui_color("#C4B5FD"))
            )

            painter.drawText(
                label,
                Qt.AlignmentFlag.AlignCenter.value,
                text
            )

        painter.end()

    # -----------------------------------------
    # RESET TRANSFORM STATE
    # -----------------------------------------

    def undo(self):

        self._rotation_drag = None

        super().undo()

    def redo(self):

        self._rotation_drag = None

        super().redo()

    def reset_selection(self):

        self._rotation_drag = None

        super().reset_selection()
