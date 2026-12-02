from ui.localization import tr
import math

from PIL import Image, ImageFilter

from PySide6.QtCore import (
    Qt, QRect, QRectF, QPoint, QPointF, Signal
)

from PySide6.QtGui import (
    QPainter, QColor, QPen, QFont,
    QPixmap, QImage, QPolygonF
)

from PySide6.QtWidgets import (
    QWidget, QFrame, QPushButton,
    QHBoxLayout, QVBoxLayout, QSpinBox,
    QLabel, QColorDialog, QInputDialog
)
from ui.presentation import ui_color


class BaseRegionSelector(QWidget):

    finished = Signal(object)

    def __init__(self, screenshot, screen):

        super().__init__()

        self.screenshot = QPixmap(screenshot)
        self.screenshot.setDevicePixelRatio(1)

        self.selection = QRect()
        self.start = QPoint()
        self.original_rect = QRect()

        self.mode = None
        self.anchor = None
        self.completed = False

        self.tool = "select"
        self.color = QColor("#FF5252")
        self.thickness = 3

        self.marks = []
        self.undo_stack = []
        self.redo_stack = []

        self.draft = None
        self.cached_image = None

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )

        self.setGeometry(screen.geometry())
        self.setMouseTracking(True)

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self.setCursor(
            Qt.CursorShape.CrossCursor
        )

        self.build_toolbar()

    # ------------------------------------------------
    # Панель инструментов
    # ------------------------------------------------

    def build_toolbar(self):

        from ui.quick_toolbar import build_modern_toolbar

        build_modern_toolbar(self)

    def add_tool_button(
        self, layout, title, tool
    ):

        button = QPushButton(title)

        button.setCheckable(True)

        button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        button.clicked.connect(
            lambda checked=False, t=tool:
            self.set_tool(t)
        )

        self.tool_buttons[tool] = button

        layout.addWidget(button)

    def set_tool(self, tool):

        self.tool = tool

        for name, button in self.tool_buttons.items():

            button.setChecked(name == tool)

        self.setCursor(
            Qt.CursorShape.ArrowCursor
            if tool == "select"
            else Qt.CursorShape.CrossCursor
        )

        self.setFocus()

    def change_thickness(self, value):

        self.thickness = value

    def choose_color(self):

        color = QColorDialog.getColor(
            self.color,
            self,
            tr("Choose annotation color")
        )

        if color.isValid():

            self.color = color
            self.update_color_button()

        self.setFocus()

    def update_color_button(self):

        from ui.quick_toolbar import update_colors

        update_colors(self)

    def position_toolbar(self):

        if self.selection.isEmpty():
            self.toolbar.hide()
            return

        self.toolbar.adjustSize()

        width = self.toolbar.width()
        height = self.toolbar.height()

        x = self.selection.right() - width + 1

        x = max(
            4,
            min(x, self.width() - width - 4)
        )

        y = self.selection.bottom() + 10

        if y + height > self.height():

            y = self.selection.top() - height - 10

        if y < 0:

            y = max(
                4,
                self.height() - height - 4
            )

        self.toolbar.move(x, y)
        self.toolbar.show()
        self.toolbar.raise_()

    # ------------------------------------------------
    # Выделение и координаты
    # ------------------------------------------------

    def invalidate(self):

        self.cached_image = None
        self.update()

    def pixel_rect(self):

        rect = self.selection

        if rect.isEmpty():
            return QRect()

        sx = (
            self.screenshot.width()
            / max(1, self.width())
        )

        sy = (
            self.screenshot.height()
            / max(1, self.height())
        )

        x1 = math.floor(rect.x() * sx)
        y1 = math.floor(rect.y() * sy)

        x2 = math.ceil(
            (rect.x() + rect.width()) * sx
        )

        y2 = math.ceil(
            (rect.y() + rect.height()) * sy
        )

        return QRect(
            x1, y1, x2 - x1, y2 - y1
        ).intersected(self.screenshot.rect())

    def local_point(self, point):

        return QPointF(
            point - self.selection.topLeft()
        )

    def corners(self):

        r = self.selection

        return {
            "tl": r.topLeft(),
            "tr": r.topRight(),
            "bl": r.bottomLeft(),
            "br": r.bottomRight()
        }

    def hit_corner(self, point):

        if self.selection.isEmpty():
            return None

        for name, corner in self.corners().items():

            if (
                abs(point.x() - corner.x()) <= 10
                and
                abs(point.y() - corner.y()) <= 10
            ):

                return name

        return None

    def reset_selection(self):

        self.selection = QRect()

        self.mode = None
        self.draft = None

        self.marks = []
        self.undo_stack = []
        self.redo_stack = []

        self.toolbar.hide()

        self.set_tool("select")

        self.setCursor(
            Qt.CursorShape.CrossCursor
        )

        self.invalidate()

    # ------------------------------------------------
    # Управление мышью
    # ------------------------------------------------

    def mousePressEvent(self, event):

        if self.completed:
            return

        if event.button() == Qt.MouseButton.RightButton:

            self.complete(None)
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        point = event.position().toPoint()

        self.setFocus()

        if self.selection.isEmpty():

            self.start = point
            self.mode = "new"

            self.selection = QRect(point, point)

            self.toolbar.hide()
            self.invalidate()

            return

        if self.tool == "select":

            corner = self.hit_corner(point)

            if corner:

                opposite = {
                    "tl": "br",
                    "tr": "bl",
                    "bl": "tr",
                    "br": "tl"
                }

                self.anchor = self.corners()[
                    opposite[corner]
                ]

                self.mode = "resize"
                self.toolbar.hide()

            elif self.selection.contains(point):

                self.start = point

                self.original_rect = QRect(
                    self.selection
                )

                self.mode = "move"
                self.toolbar.hide()

            return

        if not self.selection.contains(point):
            return

        local = self.local_point(point)

        if self.tool == "text":

            text, accepted = QInputDialog.getText(
                self,
                tr("Add text"),
                tr("Text:")
            )

            if accepted and text.strip():

                mark = {
                    "tool": "text",
                    "points": [local],
                    "text": text,
                    "color": QColor(self.color),
                    "width": self.thickness
                }

                self.commit(
                    self.marks + [mark]
                )

            self.setFocus()
            return

        if self.tool == "erase":

            self.erase_mark(local)
            return

        self.mode = "draw"

        self.draft = {
            "tool": self.tool,
            "points": [local, local],
            "color": QColor(self.color),
            "width": self.thickness
        }

        self.update()

    def mouseMoveEvent(self, event):

        point = event.position().toPoint()

        if self.mode == "new":

            self.selection = QRect(
                self.start, point
            ).normalized().intersected(self.rect())

            self.invalidate()

        elif self.mode == "resize":

            rect = QRect(
                self.anchor, point
            ).normalized().intersected(self.rect())

            if rect.width() >= 5 and rect.height() >= 5:

                self.selection = rect
                self.invalidate()

        elif self.mode == "move":

            delta = point - self.start

            rect = QRect(self.original_rect)
            rect.translate(delta)

            x = max(
                0,
                min(
                    rect.x(),
                    self.width() - rect.width()
                )
            )

            y = max(
                0,
                min(
                    rect.y(),
                    self.height() - rect.height()
                )
            )

            rect.moveTo(x, y)

            self.selection = rect
            self.invalidate()

        elif self.mode == "draw":

            if self.draft is None:
                return

            local = self.local_point(point)

            local.setX(
                max(
                    0,
                    min(
                        local.x(),
                        self.selection.width() - 1
                    )
                )
            )

            local.setY(
                max(
                    0,
                    min(
                        local.y(),
                        self.selection.height() - 1
                    )
                )
            )

            if self.tool in ("pen", "marker"):

                self.draft["points"].append(local)

            else:

                self.draft["points"][-1] = local

            self.update()

        elif self.tool == "select":

            corner = self.hit_corner(point)

            if corner in ("tl", "br"):

                cursor = Qt.CursorShape.SizeFDiagCursor

            elif corner in ("tr", "bl"):

                cursor = Qt.CursorShape.SizeBDiagCursor

            elif self.selection.contains(point):

                cursor = Qt.CursorShape.SizeAllCursor

            else:

                cursor = Qt.CursorShape.CrossCursor

            self.setCursor(cursor)

    def mouseReleaseEvent(self, event):

        if event.button() != Qt.MouseButton.LeftButton:
            return

        if self.mode in ("new", "resize", "move"):

            if (
                self.selection.width() < 5
                or self.selection.height() < 5
            ):

                self.reset_selection()

            else:

                self.position_toolbar()

        elif self.mode == "draw":

            if self.draft is not None:

                self.commit(
                    self.marks + [self.draft]
                )

            self.draft = None

        self.mode = None
        self.update()

    # ------------------------------------------------
    # История аннотаций
    # ------------------------------------------------

    def commit(self, marks):

        self.undo_stack.append(
            list(self.marks)
        )
        if len(self.undo_stack) > 60:
            del self.undo_stack[0]

        self.marks = marks

        self.redo_stack.clear()

        self.invalidate()

    def undo(self):

        if not self.undo_stack:
            return

        self.redo_stack.append(
            list(self.marks)
        )

        self.marks = self.undo_stack.pop()

        self.invalidate()

    def redo(self):

        if not self.redo_stack:
            return

        self.undo_stack.append(
            list(self.marks)
        )

        self.marks = self.redo_stack.pop()

        self.invalidate()

    def erase_mark(self, point):

        for index in range(
            len(self.marks) - 1, -1, -1
        ):

            mark = self.marks[index]
            points = mark["points"]

            xs = [p.x() for p in points]
            ys = [p.y() for p in points]

            rect = QRectF(
                min(xs),
                min(ys),
                max(xs) - min(xs),
                max(ys) - min(ys)
            )

            if mark["tool"] == "text":

                size = max(
                    14, mark["width"] * 5
                )

                rect = QRectF(
                    points[0].x(),
                    points[0].y() - size,
                    len(mark["text"]) * size,
                    size * 1.5
                )

            padding = max(
                8, mark["width"] * 3
            )

            rect.adjust(
                -padding, -padding,
                padding, padding
            )

            if rect.contains(point):

                marks = list(self.marks)
                marks.pop(index)

                self.commit(marks)
                return

    # ------------------------------------------------
    # Отрисовка аннотаций
    # ------------------------------------------------

    def draw_mark(self, painter, mark):

        tool = mark["tool"]
        points = mark["points"]

        color = QColor(mark["color"])
        width = mark["width"]

        if tool == "marker":

            color.setAlpha(100)
            width *= 5

        pen = QPen(color)

        pen.setWidthF(float(width))

        pen.setCapStyle(
            Qt.PenCapStyle.RoundCap
        )

        pen.setJoinStyle(
            Qt.PenJoinStyle.RoundJoin
        )

        painter.setPen(pen)

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

        start = points[0]
        end = points[-1]

        rect = QRectF(
            start, end
        ).normalized()

        if tool in ("pen", "marker"):

            if start == end and len(points) <= 2:

                painter.drawPoint(start)

            else:

                painter.drawPolyline(
                    QPolygonF(points)
                )

        elif tool == "line":

            painter.drawLine(start, end)

        elif tool == "arrow":

            painter.drawLine(start, end)

            dx = end.x() - start.x()
            dy = end.y() - start.y()

            angle = math.atan2(dy, dx)

            size = max(12, width * 4)

            first = QPointF(
                end.x() - size * math.cos(angle - 0.5),
                end.y() - size * math.sin(angle - 0.5)
            )

            second = QPointF(
                end.x() - size * math.cos(angle + 0.5),
                end.y() - size * math.sin(angle + 0.5)
            )

            painter.drawLine(end, first)
            painter.drawLine(end, second)

        elif tool == "rect":

            painter.drawRect(rect)

        elif tool == "ellipse":

            painter.drawEllipse(rect)

        elif tool == "text":

            font = QFont("Segoe UI")

            font.setPixelSize(
                max(14, width * 5)
            )

            font.setBold(True)

            painter.setFont(font)

            painter.drawText(
                start,
                mark["text"]
            )

        elif tool == "redact":

            painter.fillRect(
                rect, QColor("#000000")
            )

        elif tool in ("blur", "pixelate"):

            preview_color = QColor(ui_color("#A78BFA"))
            preview_color.setAlpha(45)
            painter.fillRect(rect, preview_color)

            preview_pen = QPen(
                QColor(ui_color("#A78BFA"))
            )

            preview_pen.setStyle(
                Qt.PenStyle.DashLine
            )

            painter.setPen(preview_pen)
            painter.drawRect(rect)

    # ------------------------------------------------
    # Размытие и пикселизация
    # ------------------------------------------------

    def apply_effect(self, result, mark, sx, sy):

        points = mark["points"]

        rect = QRectF(
            points[0], points[-1]
        ).normalized()

        x1 = math.floor(rect.left() * sx)
        y1 = math.floor(rect.top() * sy)

        x2 = math.ceil(rect.right() * sx)
        y2 = math.ceil(rect.bottom() * sy)

        area = QRect(
            x1, y1, x2 - x1, y2 - y1
        ).intersected(result.rect())

        if area.isEmpty():
            return

        patch = result.copy(area)

        w = patch.width()
        h = patch.height()

        if mark["tool"] == "pixelate":

            patch = patch.scaled(
                max(1, w // 12),
                max(1, h // 12),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation
            ).scaled(
                w, h,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation
            )

        else:

            image = patch.toImage().convertToFormat(
                QImage.Format.Format_RGBA8888
            )

            pil_image = Image.frombytes(
                "RGBA",
                (w, h),
                bytes(image.constBits()),
                "raw",
                "RGBA",
                image.bytesPerLine(),
                1
            )

            pil_image = pil_image.filter(
                ImageFilter.GaussianBlur(radius=12)
            )

            raw = pil_image.tobytes()

            blurred = QImage(
                raw,
                w,
                h,
                w * 4,
                QImage.Format.Format_RGBA8888
            ).copy()

            patch = QPixmap.fromImage(blurred)

        painter = QPainter(result)

        painter.drawPixmap(
            area.topLeft(),
            patch
        )

        painter.end()

    # ------------------------------------------------
    # Готовое изображение
    # ------------------------------------------------

    def render_selection(self):

        if self.cached_image is not None:

            return self.cached_image

        rect = self.pixel_rect()

        if rect.isEmpty():
            return QPixmap()

        result = self.screenshot.copy(rect)

        result.setDevicePixelRatio(1)

        sx = (
            result.width()
            / max(1, self.selection.width())
        )

        sy = (
            result.height()
            / max(1, self.selection.height())
        )

        for mark in self.marks:

            if mark["tool"] in ("blur", "pixelate"):

                self.apply_effect(
                    result, mark, sx, sy
                )

            else:

                painter = QPainter(result)

                painter.setRenderHint(
                    QPainter.RenderHint.Antialiasing
                )

                painter.scale(sx, sy)

                self.draw_mark(painter, mark)

                painter.end()

        self.cached_image = result

        return result

    # ------------------------------------------------
    # Интерфейс захвата
    # ------------------------------------------------

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.drawPixmap(
            self.rect(),
            self.screenshot,
            self.screenshot.rect()
        )

        painter.fillRect(
            self.rect(),
            QColor(0, 0, 0, 155)
        )

        if not self.selection.isEmpty():

            rect = self.selection

            image = self.render_selection()

            if not image.isNull():

                painter.drawPixmap(
                    rect,
                    image,
                    image.rect()
                )

            if self.draft is not None:

                painter.save()

                painter.translate(
                    rect.x(), rect.y()
                )

                painter.setClipRect(
                    QRect(
                        0, 0,
                        rect.width(),
                        rect.height()
                    )
                )

                painter.setRenderHint(
                    QPainter.RenderHint.Antialiasing
                )

                self.draw_mark(
                    painter, self.draft
                )

                painter.restore()

            pen = QPen(
                QColor(ui_color("#A78BFA"))
            )

            pen.setWidth(2)

            painter.setPen(pen)

            painter.setBrush(
                Qt.BrushStyle.NoBrush
            )

            painter.drawRect(
                rect.adjusted(0, 0, -1, -1)
            )

            if self.tool == "select":

                painter.setPen(
                    Qt.PenStyle.NoPen
                )

                painter.setBrush(
                    QColor(ui_color("#A78BFA"))
                )

                for corner in self.corners().values():

                    painter.drawRect(
                        QRect(
                            corner.x() - 4,
                            corner.y() - 4,
                            9, 9
                        )
                    )

            pixels = self.pixel_rect()

            text = (
                f"{pixels.width()} × "
                f"{pixels.height()} px"
            )

            painter.setFont(
                QFont(
                    "Segoe UI",
                    10,
                    QFont.Weight.Bold
                )
            )

            width = (
                painter.fontMetrics()
                .horizontalAdvance(text) + 22
            )

            x = max(
                0,
                min(
                    rect.x(),
                    self.width() - width
                )
            )

            y = max(0, rect.y() - 32)

            label = QRect(
                x, y, width, 28
            )

            painter.setPen(
                Qt.PenStyle.NoPen
            )

            painter.setBrush(
                QColor(ui_color("#A78BFA"))
            )

            painter.drawRoundedRect(
                label, 5, 5
            )

            painter.setPen(
                QColor("#101018")
            )

            painter.drawText(
                label,
                Qt.AlignmentFlag.AlignCenter,
                text
            )

        else:

            painter.setPen(
                QColor("#FFFFFF")
            )

            painter.setFont(
                QFont("Segoe UI", 13)
            )

            painter.drawText(
                QRect(
                    0,
                    self.height() - 70,
                    self.width(),
                    50
                ),
                Qt.AlignmentFlag.AlignCenter,
                tr("Drag to select | ESC to cancel")
            )

        painter.end()

    # ------------------------------------------------
    # Горячие клавиши и экспорт
    # ------------------------------------------------

    def keyPressEvent(self, event):

        key = event.key()

        ctrl = bool(
            event.modifiers()
            & Qt.KeyboardModifier.ControlModifier
        )

        if key == Qt.Key.Key_Escape:

            self.complete(None)

        elif ctrl and key == Qt.Key.Key_Z:

            self.undo()

        elif ctrl and key == Qt.Key.Key_Y:

            self.redo()

        elif ctrl and key == Qt.Key.Key_C:

            self.export("copy")

        elif ctrl and key == Qt.Key.Key_S:

            self.export("save")

        elif key in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter
        ):

            self.export("copy")

        else:

            super().keyPressEvent(event)

    def export(self, action):

        if self.selection.isEmpty():
            return

        image = self.render_selection()

        if image.isNull():
            return

        self.complete(
            (QPixmap(image), action)
        )

    def complete(self, result):

        if self.completed:
            return

        self.completed = True

        self.hide()

        self.finished.emit(result)

        self.deleteLater()

    def closeEvent(self, event):

        event.accept()

        if not self.completed:

            self.complete(None)


from ui.smart_objects import SmartObjectsMixin


class RegionSelector(
    SmartObjectsMixin,
    BaseRegionSelector
):
    pass
