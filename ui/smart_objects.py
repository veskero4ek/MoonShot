from ui.presentation import tool_header
from ui.localization import tr
import math

from PySide6.QtCore import Qt, QPointF, QRectF, QSize

from PySide6.QtGui import (
    QColor, QPen, QPainter
)

from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout,
    QLabel, QToolButton, QPushButton,
    QSpinBox, QColorDialog, QMenu,
    QAbstractSpinBox
)

from ui.icons import icon_label, make_icon, set_button_icon
from ui.quick_toolbar import (
    icon_button, color_icon, separator
)

from ui.rotation_annotations import rotate_point

from ui.smart_stickers import SmartStickersMixin


SHAPES = {
    "pen",
    "line",
    "arrow",
    "rect",
    "ellipse",
    "marker"
}

COLORS = [
    "#FF5252",
    "#FBBF24",
    "#58D6A0",
    "#48C9E8",
    "#A78BFA",
    "#FFFFFF",
    "#000000"
]

class SmartObjectsMixin(SmartStickersMixin):

    def __init__(self, *args, **kwargs):

        self._object_panel = None
        self._syncing_objects = False

        super().__init__(*args, **kwargs)

    # ----------------------------------------
    # OBJECT GEOMETRY
    # ----------------------------------------

    def selected_mark(self):

        index = getattr(
            self, "_selected", None
        )

        if index is None:
            return None

        if not 0 <= index < len(self.marks):
            return None

        mark = self.marks[index]

        if mark["tool"] in SHAPES:

            return mark

        return super().selected_mark()

    def annotation_bounds(self, mark):

        if mark["tool"] not in SHAPES:

            return super().annotation_bounds(mark)

        points = mark["points"]

        xs = [p.x() for p in points]
        ys = [p.y() for p in points]

        bounds = QRectF(
            min(xs),
            min(ys),
            max(xs) - min(xs),
            max(ys) - min(ys)
        )

        width = mark["width"]

        if mark["tool"] == "marker":

            padding = max(5, width * 2.5)

        elif mark["tool"] == "arrow":

            padding = max(12, width * 4)

        else:

            padding = max(5, width / 2 + 3)

        return bounds.adjusted(
            -padding,
            -padding,
            padding,
            padding
        )

    # ----------------------------------------
    # HIT TESTING
    # ----------------------------------------

    def segment_distance(self, point, a, b):

        dx = b.x() - a.x()
        dy = b.y() - a.y()

        length = dx * dx + dy * dy

        if length == 0:

            return math.hypot(
                point.x() - a.x(),
                point.y() - a.y()
            )

        t = (
            (point.x() - a.x()) * dx
            + (point.y() - a.y()) * dy
        ) / length

        t = max(0, min(1, t))

        x = a.x() + t * dx
        y = a.y() + t * dy

        return math.hypot(
            point.x() - x,
            point.y() - y
        )

    def hit_annotation(self, point):

        for index in range(
            len(self.marks) - 1, -1, -1
        ):

            mark = self.marks[index]
            tool = mark["tool"]

            if (
                tool not in SHAPES
                and tool not in ("text", "sticker")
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

            if not expanded.contains(local):
                continue

            if tool in (
                "text",
                "sticker",
                "rect",
                "ellipse"
            ):

                return index

            points = mark["points"]

            tolerance = max(
                8,
                mark["width"] / 2 + 5
            )

            if tool == "marker":

                tolerance = max(
                    8,
                    mark["width"] * 2.5 + 5
                )

            if len(points) == 1:

                if self.segment_distance(
                    local, points[0], points[0]
                ) <= tolerance:

                    return index

            for a, b in zip(
                points, points[1:]
            ):

                if self.segment_distance(
                    local, a, b
                ) <= tolerance:

                    return index

            if tool == "arrow":

                end = points[-1]

                if math.hypot(
                    local.x() - end.x(),
                    local.y() - end.y()
                ) <= max(14, mark["width"] * 4):

                    return index

        return None

    # ----------------------------------------
    # RESIZE SHAPES
    # ----------------------------------------

    def update_transform(self, point):

        state = self._transform

        if state is None:
            return

        original = state["mark"]

        if original["tool"] not in SHAPES:

            super().update_transform(point)

            return

        bounds = state["bounds"]

        local = self.local_point(point)

        origin = state["origin"]

        angle = self.rotation_angle(
            original
        )

        adjusted = rotate_point(
            local,
            origin,
            -angle
        )

        delta = adjusted - origin

        w = max(1.0, bounds.width())
        h = max(1.0, bounds.height())

        factor = 1 + (
            delta.x() * w
            + delta.y() * h
        ) / (w * w + h * h)

        factor = max(
            0.08,
            min(20.0, factor)
        )

        anchor = bounds.topLeft()

        mark = dict(original)

        mark["points"] = [
            anchor + (p - anchor) * factor
            for p in original["points"]
        ]

        mark["width"] = max(
            1,
            min(
                100,
                round(original["width"] * factor)
            )
        )

        new_bounds = self.annotation_bounds(mark)

        old_anchor = rotate_point(
            bounds.topLeft(),
            bounds.center(),
            angle
        )

        new_anchor = rotate_point(
            new_bounds.topLeft(),
            new_bounds.center(),
            angle
        )

        offset = old_anchor - new_anchor

        mark["points"] = [
            p + offset
            for p in mark["points"]
        ]

        marks = list(state["before"])

        marks[state["index"]] = mark

        self.marks = marks

        self.invalidate()

    # ----------------------------------------
    # RENDER SHAPES
    # ----------------------------------------

    def draw_mark(self, painter, mark):

        tool = mark["tool"]

        if tool not in SHAPES:

            super().draw_mark(painter, mark)

            return

        painter.save()

        try:

            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            opacity = mark.get(
                "opacity", 100
            )

            painter.setOpacity(
                painter.opacity()
                * opacity / 100
            )

            bounds = self.annotation_bounds(
                mark
            )

            center = bounds.center()

            painter.translate(center)

            painter.rotate(
                self.rotation_angle(mark)
            )

            painter.translate(
                -center.x(),
                -center.y()
            )

            # Полупрозрачная заливка фигур.

            if (
                mark.get("fill", False)
                and tool in ("rect", "ellipse")
            ):

                color = QColor(
                    mark["color"]
                )

                color.setAlpha(80)

                rect = QRectF(
                    mark["points"][0],
                    mark["points"][-1]
                ).normalized()

                painter.setPen(
                    Qt.PenStyle.NoPen
                )

                painter.setBrush(color)

                if tool == "rect":

                    painter.drawRect(rect)

                else:

                    painter.drawEllipse(rect)

            # Используем существующую
            # отрисовку карандаша и фигур.

            super().draw_mark(
                painter, mark
            )

        finally:

            painter.restore()

    # ----------------------------------------
    # OBJECT PROPERTIES PANEL
    # ----------------------------------------

    def build_toolbar(self):

        super().build_toolbar()

        self.build_object_panel()

    def build_object_panel(self):

        panel = QFrame(self)

        panel.setObjectName(
            "smartObjectPanel"
        )
        panel.setProperty("animatedPanel", True)

        self._object_panel = panel

        layout = QVBoxLayout(panel)

        layout.setContentsMargins(
            10, 8, 10, 8
        )

        layout.setSpacing(7)

        # Header

        header = QHBoxLayout()

        self.object_title = QLabel(
            "Object properties"
        )

        self.object_title.setObjectName(
            "panelTitle"
        )

        header.addWidget(icon_label(self.object_title, "layers"))

        header.addStretch()

        caption = QLabel(
            "SMART OBJECTS"
        )

        caption.setStyleSheet(
            "color: #A78BFA;"
            "font-size: 10px;"
            "font-weight: bold;"
        )

        header.addWidget(caption)

        layout.addWidget(tool_header(header))

        layout.addWidget(separator(False))

        # Colors

        row = QHBoxLayout()
        row.setSpacing(4)

        self.object_color_buttons = {}

        for color in COLORS:

            button = QToolButton()

            button.setIcon(color_icon(color))
            button.setIconSize(QSize(19, 19))
            button.setFixedSize(26, 29)

            button.setCheckable(True)
            button.setToolTip(color)

            button.setFocusPolicy(
                Qt.FocusPolicy.NoFocus
            )

            button.clicked.connect(
                lambda checked=False, c=color:
                    self.change_object_style(
                        "color", QColor(c)
                    )
            )

            self.object_color_buttons[
                color
            ] = button

            row.addWidget(button)

        self.object_custom_color = icon_button(
            "palette",
            "Custom object color",
            self.choose_object_color
        )

        row.addWidget(
            self.object_custom_color
        )

        row.addWidget(separator())

        self.object_width = QSpinBox()

        self.object_width.setRange(1, 100)
        self.object_width.setSuffix(" px")
        self.object_width.setFixedWidth(72)
        self.object_width.setKeyboardTracking(False)

        self.object_width.setButtonSymbols(
            QAbstractSpinBox.ButtonSymbols.NoButtons
        )

        self.object_width.valueChanged.connect(
            lambda value:
                self.change_object_style(
                    "width", value
                )
        )

        row.addWidget(self.object_width)

        layout.addLayout(row)

        # Fill and opacity

        row = QHBoxLayout()

        self.object_fill = QPushButton("Fill")
        set_button_icon(self.object_fill, "fill")

        self.object_fill.setCheckable(True)
        self.object_fill.setFixedHeight(29)

        self.object_fill.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        self.object_fill.clicked.connect(
            lambda checked:
                self.change_object_style(
                    "fill", checked
                )
        )

        row.addWidget(self.object_fill)

        row.addStretch()

        row.addWidget(icon_label("Opacity", "contrast", size=14))

        self.object_opacity = QSpinBox()

        self.object_opacity.setRange(10, 100)
        self.object_opacity.setSuffix("%")
        self.object_opacity.setFixedWidth(75)
        self.object_opacity.setKeyboardTracking(False)

        self.object_opacity.valueChanged.connect(
            lambda value:
                self.change_object_style(
                    "opacity", value
                )
        )

        row.addWidget(
            self.object_opacity
        )

        layout.addLayout(row)

        layout.addWidget(separator(False))

        # Layer controls

        row = QHBoxLayout()
        row.setSpacing(4)

        actions = [
            (
                "layer_front",
                "Bring to front",
                lambda: self.change_layer("front")
            ),

            (
                "layer_up",
                "Bring forward",
                lambda: self.change_layer("up")
            ),

            (
                "layer_down",
                "Send backward",
                lambda: self.change_layer("down")
            ),

            (
                "layer_back",
                "Send to back",
                lambda: self.change_layer("back")
            ),

            (
                "copy",
                "Duplicate - Ctrl+D",
                self.duplicate_object
            ),

            (
                "delete_object",
                "Delete - Del",
                self.delete_object
            )
        ]

        for name, tooltip, callback in actions:

            if name == "copy":

                row.addStretch()
                row.addWidget(separator())

            color = (
                "#F87171"
                if name == "delete_object"
                else "#B9C2D3"
            )

            button = icon_button(
                name,
                tooltip,
                callback,
                color=color
            )

            row.addWidget(button)

        layout.addLayout(row)

        panel.adjustSize()
        panel.hide()

    # ----------------------------------------
    # CHANGE OBJECT STYLE
    # ----------------------------------------

    def change_object_style(
        self, name, value
    ):

        if self._syncing_objects:
            return

        mark = self.selected_mark()

        if (
            mark is None
            or mark["tool"] not in SHAPES
        ):

            return

        if mark.get(name) == value:
            return

        updated = dict(mark)

        updated[name] = value

        marks = list(self.marks)

        marks[self._selected] = updated

        self.commit(marks)

        self.refresh_object_panel()

    def choose_object_color(self):

        mark = self.selected_mark()

        if mark is None:
            return

        color = QColorDialog.getColor(
            QColor(mark["color"]),
            self,
            tr("Choose object color")
        )

        if color.isValid():

            self.change_object_style(
                "color", color
            )

        self.setFocus()

    # ----------------------------------------
    # DUPLICATE AND DELETE
    # ----------------------------------------

    def duplicate_object(self):

        mark = self.selected_mark()

        if mark is None:
            return

        duplicate = dict(mark)

        duplicate["points"] = [
            p + QPointF(15, 15)
            for p in mark["points"]
        ]

        marks = list(self.marks)

        marks.insert(
            self._selected + 1,
            duplicate
        )

        self._selected += 1

        self.commit(marks)

        self.refresh_text_panel()
        self.refresh_object_panel()

        self.setFocus()

    def delete_object(self):

        if self.selected_mark() is None:
            return

        marks = list(self.marks)

        marks.pop(self._selected)

        self._selected = None

        self.commit(marks)

        self.refresh_text_panel()
        self.refresh_object_panel()

        self.setFocus()

    # ----------------------------------------
    # LAYER MANAGEMENT
    # ----------------------------------------

    def change_layer(self, direction):

        if self.selected_mark() is None:
            return

        index = self._selected

        last = len(self.marks) - 1

        destinations = {
            "front": last,
            "up": min(last, index + 1),
            "down": max(0, index - 1),
            "back": 0
        }

        target = destinations[direction]

        if target == index:
            return

        marks = list(self.marks)

        mark = marks.pop(index)

        marks.insert(target, mark)

        self._selected = target

        self.commit(marks)

        self.refresh_object_panel()

        self.setFocus()

    # ----------------------------------------
    # CONTEXT MENU
    # ----------------------------------------

    def open_object_menu(self, event):

        menu = QMenu(self)

        options = [
            ("Duplicate", "copy", self.duplicate_object),
            ("Bring to front", "layer_front",
             lambda: self.change_layer("front")),
            ("Bring forward", "layer_up",
             lambda: self.change_layer("up")),
            ("Send backward", "layer_down",
             lambda: self.change_layer("down")),
            ("Send to back", "layer_back",
             lambda: self.change_layer("back"))
        ]

        actions = []

        for title, icon, callback in options:

            action = menu.addAction(make_icon(icon), title)

            actions.append(
                (action, callback)
            )

        menu.addSeparator()

        reset = menu.addAction(
            make_icon("new"), "Reset rotation"
        )

        actions.append(
            (reset, self.reset_object_rotation)
        )

        delete = menu.addAction(make_icon("delete_object"), "Delete")

        actions.append(
            (delete, self.delete_object)
        )

        chosen = menu.exec(
            event.globalPosition().toPoint()
        )

        for action, callback in actions:

            if chosen == action:

                callback()
                break

        self.setFocus()

    def reset_object_rotation(self):

        mark = self.selected_mark()

        if mark is None:
            return

        updated = dict(mark)

        updated["rotation"] = 0

        marks = list(self.marks)

        marks[self._selected] = updated

        self.commit(marks)

        self.refresh_object_panel()

    # ----------------------------------------
    # PANEL SYNCHRONIZATION
    # ----------------------------------------

    def refresh_object_panel(self):

        panel = self._object_panel

        if (
            panel is None
            or self._syncing_objects
        ):

            return

        mark = self.selected_mark()

        if (
            mark is None
            or mark["tool"] not in SHAPES
            or self.tool != "select"
            or self.selection.isEmpty()
            or not self.toolbar.isVisible()
            or self.mode is not None
            or self._moving is not None
            or self._transform is not None
            or self._rotation_drag is not None
            or self._inline is not None
            or (
                self._gallery is not None
                and self._gallery.isVisible()
            )
        ):

            panel.hide()
            return

        self._syncing_objects = True

        try:

            names = {
                "pen": "Freehand drawing",
                "line": "Line properties",
                "arrow": "Arrow properties",
                "rect": "Rectangle properties",
                "ellipse": "Ellipse properties",
                "marker": "Highlighter properties"
            }

            self.object_title.setText(
                names[mark["tool"]]
            )

            selected_color = QColor(
                mark["color"]
            ).name().lower()

            for color, button in (
                self.object_color_buttons.items()
            ):

                button.setChecked(
                    color.lower()
                    == selected_color
                )

            self.object_custom_color.setIcon(
                color_icon(selected_color)
            )

            self.object_width.setValue(
                mark["width"]
            )

            self.object_opacity.setValue(
                mark.get("opacity", 100)
            )

            self.object_fill.setEnabled(
                mark["tool"] in (
                    "rect", "ellipse"
                )
            )

            self.object_fill.setChecked(
                mark.get("fill", False)
            )

        finally:

            self._syncing_objects = False

        panel.adjustSize()

        width = panel.width()
        height = panel.height()

        toolbar = self.toolbar.geometry()

        x = max(
            4,
            min(
                toolbar.right() - width + 1,
                self.width() - width - 4
            )
        )

        candidates = [
            toolbar.bottom() + 8,
            self.selection.top() - height - 8,
            toolbar.top() - height - 8
        ]

        y = next(
            (
                value for value in candidates
                if value >= 4
                and value + height
                <= self.height() - 4
            ),
            max(
                4,
                min(
                    toolbar.top() - height - 8,
                    self.height() - height - 4
                )
            )
        )

        panel.move(x, y)

        panel.show()
        panel.raise_()

    # ----------------------------------------
    # MOUSE AND KEYBOARD INTEGRATION
    # ----------------------------------------

    def mousePressEvent(self, event):

        if (
            self.tool == "select"
            and self._inline is None
            and event.button()
            == Qt.MouseButton.RightButton
            and not self.selection.isEmpty()
            and not (
                self._gallery is not None
                and self._gallery.isVisible()
            )
        ):

            point = self.local_point(
                event.position().toPoint()
            )

            index = self.hit_annotation(point)

            if index is not None:

                self._selected = index

                self.update()

                self.refresh_text_panel()
                self.refresh_object_panel()

                self.open_object_menu(event)

                return

        super().mousePressEvent(event)

        self.refresh_object_panel()

    def mouseReleaseEvent(self, event):

        state = self._transform

        if (
            state is not None
            and state["mark"]["tool"] in SHAPES
            and event.button()
            == Qt.MouseButton.LeftButton
        ):

            self.update_transform(
                event.position().toPoint()
            )

            self._transform = None

            original = state["mark"]

            current = self.marks[
                state["index"]
            ]

            if (
                original["points"]
                != current["points"]
                or original["width"]
                != current["width"]
            ):

                self.undo_stack.append(
                    state["before"]
                )

                self.redo_stack.clear()

            self.invalidate()

            self.refresh_object_panel()

            return

        super().mouseReleaseEvent(event)

        self.refresh_object_panel()

    def keyPressEvent(self, event):

        key = event.key()

        ctrl = bool(
            event.modifiers()
            & Qt.KeyboardModifier.ControlModifier
        )

        if (
            self.tool == "select"
            and self.selected_mark() is not None
            and self._inline is None
            and self._moving is None
            and self._transform is None
            and self._rotation_drag is None
            and not self._gallery.isVisible()
        ):

            if key == Qt.Key.Key_Delete:

                self.delete_object()

                return

            if ctrl and key == Qt.Key.Key_D:

                self.duplicate_object()

                return

        super().keyPressEvent(event)

    # ----------------------------------------
    # EXISTING TOOLS
    # ----------------------------------------

    def position_toolbar(self):

        super().position_toolbar()

        self.refresh_object_panel()

    def set_tool(self, tool):

        super().set_tool(tool)

        self.refresh_object_panel()

    def toggle_sticker_gallery(
        self, checked=False
    ):

        super().toggle_sticker_gallery(checked)

        self.refresh_object_panel()

    def close_sticker_gallery(self):
        super().close_sticker_gallery(after=self.refresh_object_panel)

    def undo(self):

        super().undo()

        self.refresh_object_panel()

    def redo(self):

        super().redo()

        self.refresh_object_panel()

    def reset_selection(self):

        super().reset_selection()

        if self._object_panel is not None:

            self._object_panel.hide()
