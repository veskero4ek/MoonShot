import re
import shutil
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QByteArray, QRunnable, QSize, Qt, QThreadPool, QUrl, Signal, QObject, QTimer, QMimeData
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QImageReader, QMovie, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
    QPushButton, QSlider, QVBoxLayout, QWidget,
)

from core.ffmpeg import locate_ffmpeg
from ui.icons import make_icon, set_button_icon
from ui.localization import tr
from ui.presentation import fade_in


class ThumbnailSignals(QObject):
    ready = Signal(object, QImage, int, int, object)


class Thumbnail(QRunnable):
    def __init__(self, row):
        super().__init__()
        self.row = row
        self.signals = ThumbnailSignals()

    def run(self):
        row = self.row
        width, height, duration = row["width"], row["height"], row["duration"]
        image = QImage()
        try:
            if row["kind"] == "video":
                ffmpeg = locate_ffmpeg()
                if ffmpeg is None:
                    return
                result = subprocess.run(
                    [ffmpeg, "-hide_banner", "-nostdin", "-i", row["path"],
                     "-map", "0:v:0", "-frames:v", "1", "-vf", "scale=240:140:force_original_aspect_ratio=decrease",
                     "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
                    capture_output=True, timeout=12, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                )
                image = QImage.fromData(QByteArray(result.stdout))
                info = result.stderr.decode("utf-8", "replace")
                dimensions = re.search(r"Stream .*Video:.*?\b(\d{2,5})x(\d{2,5})\b", info)
                if dimensions:
                    width, height = map(int, dimensions.groups())
                length = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", info)
                if length:
                    hours, minutes, seconds = map(float, length.groups())
                    duration = hours * 3600 + minutes * 60 + seconds
            else:
                reader = QImageReader(row["path"])
                reader.setAutoTransform(True)
                size = reader.size()
                if size.isValid():
                    width, height = size.width(), size.height()
                    reader.setScaledSize(size.scaled(QSize(240, 140), Qt.AspectRatioMode.KeepAspectRatio))
                    image = reader.read()
        except (OSError, RuntimeError, ImportError, subprocess.SubprocessError):
            pass
        finally:
            self.signals.ready.emit(row, image, width, height, duration)


class CapturePreview(QDialog):
    def __init__(self, row, parent):
        super().__init__(parent)
        self.setProperty("literalWindowTitle", True)
        self.setWindowTitle(row["name"])
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(820, 540)
        layout = QVBoxLayout(self)
        path = row["path"]
        if row["kind"] == "video":
            video = QVideoWidget()
            layout.addWidget(video, 1)
            self.player = QMediaPlayer(self)
            self.audio = QAudioOutput(self)
            self.player.setAudioOutput(self.audio)
            self.player.setVideoOutput(video)
            seek = QSlider(Qt.Orientation.Horizontal)
            self.player.durationChanged.connect(lambda value: seek.setRange(0, value))
            self.player.positionChanged.connect(seek.setValue)
            seek.sliderMoved.connect(self.player.setPosition)
            layout.addWidget(seek)
            controls = QHBoxLayout()
            for title, action in (("Play", self.player.play), ("Pause", self.player.pause)):
                button = QPushButton(title)
                button.clicked.connect(action)
                controls.addWidget(button)
            layout.addLayout(controls)
            self.error = QLabel()
            self.error.setWordWrap(True)
            layout.addWidget(self.error)
            self.player.errorOccurred.connect(lambda _, message: self.error.setText(message))
            self.finished.connect(self.player.stop)
            self.player.setSource(QUrl.fromLocalFile(path))
            self.player.play()
        else:
            self.preview = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
            self.preview.setMinimumSize(1, 1)
            layout.addWidget(self.preview, 1)
            self.image = QPixmap()
            if row["kind"] == "gif":
                self.gif_size = QImageReader(path).size()
                self.movie = QMovie(path, parent=self)
                self.preview.setMovie(self.movie)
                self.finished.connect(self.movie.stop)
                self.movie.error.connect(lambda _: self.preview.setText(tr("Unable to load this image.")))
                self.movie.start()
            else:
                reader = QImageReader(path)
                reader.setAutoTransform(True)
                self.image = QPixmap.fromImage(reader.read())
                if self.image.isNull():
                    self.preview.setText(tr("Unable to load this image."))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "image") and not self.image.isNull():
            self.preview.setPixmap(self.image.scaled(
                self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))
        if hasattr(self, "gif_size") and self.gif_size.isValid():
            self.movie.setScaledSize(self.gif_size.scaled(
                self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio
            ))


class HistoryPage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.store = owner.history
        self.cache = {}
        self.pending = set()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        QApplication.instance().aboutToQuit.connect(self.pool.clear)
        self.items = {}
        self.entries = {}
        self.refresh_timer = QTimer(self, interval=150, singleShot=True)
        self.refresh_timer.timeout.connect(self.refresh)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        title = QLabel("Capture History")
        title.setObjectName("heading")
        layout.addWidget(title)
        filters = QFrame()
        filters.setObjectName("historyFilters")
        filter_layout = QVBoxLayout(filters)
        filter_layout.setContentsMargins(12, 10, 12, 10)
        self.search = QLineEdit(placeholderText="Search by filename")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(make_icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.search.textChanged.connect(lambda: self.refresh_timer.start())
        filter_layout.addWidget(self.search)
        controls = QHBoxLayout()
        self.kind = self.combo(controls, (
            ("All types", ""), ("Screenshots", "image"), ("Videos", "video"), ("GIFs", "gif")))
        self.date = self.combo(controls, (
            ("Any date", 0), ("Last 24 hours", 1), ("Last 7 days", 7), ("Last 30 days", 30)))
        self.sort = self.combo(controls, (
            ("Newest first", "date"), ("Filename", "name"), ("Largest first", "size")))
        self.view = self.combo(controls, (("Grid", True), ("List", False)))
        self.favorites = QCheckBox("Favorites only")
        self.favorites.toggled.connect(self.refresh)
        controls.addWidget(self.favorites)
        controls.addStretch()
        filter_layout.addLayout(controls)
        layout.addWidget(filters)
        self.gallery = QListWidget()
        self.gallery.setUniformItemSizes(True)
        self.gallery.setWordWrap(True)
        self.gallery.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.gallery.itemSelectionChanged.connect(self.update_selection)
        self.gallery.itemDoubleClicked.connect(lambda _: self.act("preview"))
        self.gallery.verticalScrollBar().valueChanged.connect(lambda _: self.queue_visible())
        layout.addWidget(self.gallery, 1)
        self.empty = QFrame()
        self.empty.setObjectName("historyEmpty")
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.addStretch()
        glyph = QLabel()
        glyph._refresh_theme_icon = lambda: glyph.setPixmap(make_icon("history", "#A78BFA").pixmap(34, 34))
        glyph._refresh_theme_icon()
        empty_layout.addWidget(glyph, alignment=Qt.AlignmentFlag.AlignHCenter)
        empty_text = QLabel("No captures match these filters.")
        empty_text.setObjectName("muted")
        empty_text.setWordWrap(True)
        empty_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(empty_text)
        empty_layout.addStretch()
        layout.addWidget(self.empty, 1)
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setObjectName("muted")
        layout.addWidget(self.details)
        self.buttons = {}
        actions = (
            ("preview", "Preview", "eye"), ("favorite", "Favorite", "star"),
            ("copy", "Copy", "copy"), ("save", "Save a copy", "save"),
            ("rename", "Rename", "pen"), ("folder", "Open folder", "folder"),
            ("studio", "Open in Studio", "image"), ("pin", "Pin image", "pin"),
            ("edit", "Edit video", "video"),
            ("delete", "Delete", "trash"), ("clear", "Clear history", "history"),
        )
        for start in range(0, len(actions), 4):
            bar = QHBoxLayout()
            for key, title, icon in actions[start:start + 4]:
                button = QPushButton(title)
                if key != "preview":
                    button.setObjectName("captureSecondary")
                set_button_icon(button, icon)
                button.clicked.connect(lambda checked=False, name=key: self.act(name))
                self.buttons[key] = button
                bar.addWidget(button)
            bar.addStretch()
            layout.addLayout(bar)
        self.gallery.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.gallery.customContextMenuRequested.connect(self.context_menu)
        self.update_selection()

    def combo(self, layout, values):
        widget = QComboBox()
        for title, value in values:
            widget.addItem(title, value)
        layout.addWidget(widget)
        widget.currentIndexChanged.connect(self.refresh)
        return widget

    def refresh(self):
        selected = self.gallery.currentItem()
        identifier = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        days = self.date.currentData()
        since = datetime.now().timestamp() - days * 86400 if days else None
        try:
            rows = self.store.query(self.search.text(), self.kind.currentData(), since,
                                    self.sort.currentData(), self.favorites.isChecked())
        except (OSError, sqlite3.Error) as error:
            QMessageBox.warning(self, tr("Capture History"), tr(str(error)))
            return
        grid = self.view.currentData()
        self.gallery.setViewMode(QListWidget.ViewMode.IconMode if grid else QListWidget.ViewMode.ListMode)
        self.gallery.setFlow(QListWidget.Flow.LeftToRight if grid else QListWidget.Flow.TopToBottom)
        self.gallery.setWrapping(grid)
        self.gallery.setMovement(QListWidget.Movement.Static)
        self.gallery.setIconSize(QSize(148, 88) if grid else QSize(64, 42))
        self.gallery.setGridSize(QSize(174, 124) if grid else QSize())
        self.gallery.clear()
        self.entries = {row["id"]: row for row in rows}
        self.items.clear()
        for row in rows:
            item = QListWidgetItem(row["name"])
            item.setData(Qt.ItemDataRole.UserRole, row["id"])
            item.setToolTip(row["path"])
            if row["favorite"]:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            image = self.cache.get(self.cache_key(row))
            item.setIcon(QIcon(QPixmap.fromImage(image)) if image is not None and not image.isNull()
                         else make_icon("video" if row["kind"] == "video" else "image"))
            self.gallery.addItem(item)
            self.items[row["id"]] = item
        if identifier in self.items:
            self.gallery.setCurrentItem(self.items[identifier])
        self.empty.setVisible(not rows)
        self.gallery.setVisible(bool(rows))
        self.update_selection()
        if rows and self.isVisible():
            fade_in(self.gallery)
            QTimer.singleShot(0, self.queue_visible)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    @staticmethod
    def cache_key(row):
        return row["path"], row["created"]

    def queue_visible(self):
        if not self.gallery.isVisible():
            return
        bounds = self.gallery.viewport().rect().adjusted(0, -120, 0, 120)
        for identifier, item in self.items.items():
            row = self.entries[identifier]
            key = self.cache_key(row)
            if key in self.cache or key in self.pending:
                continue
            if not self.gallery.visualItemRect(item).intersects(bounds):
                continue
            self.pending.add(key)
            task = Thumbnail(row)
            task.signals.ready.connect(self.thumbnail_ready, Qt.ConnectionType.QueuedConnection)
            self.pool.start(task)

    def thumbnail_ready(self, row, image, width, height, duration):
        key = self.cache_key(row)
        self.pending.discard(key)
        if len(self.cache) >= 180:
            self.cache.pop(next(iter(self.cache)))
        self.cache[key] = image
        current = self.entries.get(row["id"])
        if current is None or self.cache_key(current) != key:
            return
        if not image.isNull():
            self.items[row["id"]].setIcon(QIcon(QPixmap.fromImage(image)))
        if width and height:
            try:
                self.store.set_metadata(row, width, height, duration)
                self.entries[row["id"]] = dict(current, width=width, height=height, duration=duration)
            except sqlite3.Error:
                pass
        self.update_selection()

    def selection(self):
        item = self.gallery.currentItem()
        return self.entries.get(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def context_menu(self, position):
        item = self.gallery.itemAt(position)
        if item is None:
            return
        self.gallery.setCurrentItem(item)
        menu = QMenu(self.gallery)
        for key in ("preview", "favorite", "copy", "save", "rename", "folder", "studio", "pin", "edit", "delete"):
            button = self.buttons[key]
            action = menu.addAction(button.icon(), tr(button.text()))
            action.setEnabled(button.isEnabled())
            action.triggered.connect(lambda checked=False, name=key: self.act(name))
        menu.exec(self.gallery.mapToGlobal(position))
        menu.deleteLater()

    def update_selection(self):
        entry = self.selection()
        for key, button in self.buttons.items():
            button.setEnabled(bool(entry) or key == "clear")
        if entry is None:
            self.details.clear()
            return
        self.buttons["edit"].setEnabled(entry["kind"] == "video")
        plain_image = entry["kind"] == "image"
        self.buttons["studio"].setEnabled(plain_image)
        self.buttons["pin"].setEnabled(plain_image)
        self.buttons["favorite"].setText("Remove favorite" if entry["favorite"] else "Favorite")
        parts = [datetime.fromtimestamp(entry["created"]).strftime("%x %X"),
                 f'{entry["bytes"] / 1024:.1f} KiB']
        if entry["width"]:
            parts.append(f'{entry["width"]} × {entry["height"]}')
        if entry["duration"] is not None:
            parts.append(f'{entry["duration"]:.1f} s')
        self.details.setText("  ·  ".join(parts))

    def confirm(self, title, message):
        return QMessageBox.question(self, tr(title), tr(message),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                    QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def act(self, action):
        entry = self.selection()
        try:
            if action == "clear":
                if self.confirm("Clear history", "Clear all history entries and locally stored captures? Exported files are kept."):
                    self.store.clear()
                    self.refresh()
                return
            if entry is None:
                return
            path = Path(entry["path"])
            if action == "delete":
                if self.confirm("Delete capture", "Permanently delete the selected file and its history entry?"):
                    self.store.remove(entry, True)
                    self.refresh()
                return
            if action == "favorite":
                self.store.mark_favorite(entry)
                self.refresh()
                return
            if not path.is_file():
                raise FileNotFoundError(tr("This file is missing.") + "\n" + str(path))
            if action == "preview":
                CapturePreview(entry, self).show()
            elif action == "copy":
                mime = QMimeData()
                mime.setUrls([QUrl.fromLocalFile(str(path))])
                if entry["kind"] == "image":
                    image = QImage(str(path))
                    if not image.isNull():
                        mime.setImageData(image)
                QApplication.clipboard().setMimeData(mime)
            elif action == "save":
                destination, _ = QFileDialog.getSaveFileName(self, tr("Save a copy"), str(Path.home() / path.name))
                if destination and Path(destination).resolve() != path:
                    shutil.copy2(path, destination)
            elif action == "rename":
                name, accepted = QInputDialog.getText(self, tr("Rename"), tr("Filename"), text=path.stem)
                if accepted and name.strip():
                    name = name.strip()
                    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name in (".", "..") or name.endswith("."):
                        raise ValueError(tr("Enter a valid filename."))
                    self.store.rename(entry, name + path.suffix)
                    self.refresh()
            elif action == "folder":
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
            elif action == "studio":
                self.owner.open_image_editor()
                self.owner.image_editor.open_path(str(path))
            elif action == "pin":
                self.owner.create_pin(QPixmap(str(path)), path.name)
            elif action == "edit":
                self.owner.open_video_editor(path)
        except (OSError, ValueError, sqlite3.Error) as error:
            QMessageBox.warning(self, tr("Capture History"), tr(str(error)))
