from pathlib import Path

from PySide6.QtCore import QProcess, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from core.ffmpeg import locate_ffmpeg
from core.preferences import save_directory
from ui.icons import set_button_icon
from ui.localization import tr
from ui.presentation import tool_header


def timecode(milliseconds):
    seconds, fraction = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{fraction // 10:02}"


class VideoEditor(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.source = None
        self.output = None
        self.preview_end = None
        self.setWindowTitle("MoonShot Video Editor")
        self.resize(1040, 660)
        self.setMinimumSize(720, 480)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.durationChanged.connect(self.update_duration)
        self.player.positionChanged.connect(self.update_position)
        self.player.errorOccurred.connect(lambda _, message: self.status.setText(message))
        self.exporter = QProcess(self)
        self.exporter.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.exporter.readyReadStandardOutput.connect(self.read_export_log)
        self.exporter.finished.connect(self.finished_export)
        self.exporter.errorOccurred.connect(self.export_error)
        self.log = ""

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        title = QLabel("Video Editor")
        title.setObjectName("title")
        header.addWidget(title, 1)
        self.open_button = self.button(header, "Open video", "folder", self.open_file)
        self.export_button = self.button(header, "Export MP4", "save", self.export_video)
        self.export_button.setObjectName("primary")
        layout.addWidget(tool_header(header))

        body = QHBoxLayout()
        viewer = QVBoxLayout()
        video = QVideoWidget()
        self.player.setVideoOutput(video)
        viewer.addWidget(video, 1)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.sliderMoved.connect(self.seek_video)
        viewer.addWidget(self.seek)
        transport = QHBoxLayout()
        self.play_button = self.button(transport, "Play / pause", "video", self.toggle_playback)
        self.clock = QLabel()
        self.clock.setObjectName("muted")
        transport.addWidget(self.clock)
        transport.addStretch()
        viewer.addLayout(transport)
        body.addLayout(viewer, 3)

        inspector = QFrame()
        inspector.setObjectName("panel")
        controls = QVBoxLayout(inspector)
        self.source_name = QLabel()
        self.source_name.setProperty("literalText", True)
        self.source_name.setWordWrap(True)
        controls.addWidget(self.source_name)
        self.start = self.boundary(controls, "In point", "Set in at playhead")
        self.end = self.boundary(controls, "Out point", "Set out at playhead")
        ranges = QHBoxLayout()
        self.button(ranges, "Add range", "add", self.add_range)
        self.button(ranges, "Update range", "check", self.update_range)
        controls.addLayout(ranges)
        title = QLabel("Export order")
        title.setObjectName("section")
        controls.addWidget(title)
        self.clips = QListWidget()
        self.clips.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.clips.currentItemChanged.connect(self.select_range)
        controls.addWidget(self.clips, 1)
        edits = QHBoxLayout()
        self.button(edits, "Split", "crop_image", self.split_range)
        self.button(edits, "Delete", "trash", self.remove_range)
        controls.addLayout(edits)
        self.button(controls, "Preview range", "eye", self.preview_range)
        self.mute = QCheckBox("Mute audio on export")
        self.mute.toggled.connect(self.audio.setMuted)
        controls.addWidget(self.mute)
        body.addWidget(inspector, 2)
        layout.addLayout(body, 1)
        footer = QHBoxLayout()
        self.status = QLabel()
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        self.cancel_button = self.button(footer, "Cancel export", "stop", self.cancel_export)
        self.cancel_button.hide()
        layout.addLayout(footer)

        for key, action in (
            ("Space", self.toggle_playback), ("I", lambda: self.mark(self.start)),
            ("O", lambda: self.mark(self.end)), ("S", self.split_range),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
        self.update_duration(0)

    def button(self, layout, title, icon, callback):
        widget = QPushButton(title)
        set_button_icon(widget, icon)
        widget.clicked.connect(callback)
        layout.addWidget(widget)
        return widget

    def boundary(self, layout, title, action_title):
        layout.addWidget(QLabel(title))
        row = QHBoxLayout()
        box = QDoubleSpinBox()
        box.setDecimals(3)
        box.setRange(0, 0)
        box.setSuffix(" s")
        box.setAccessibleName(title)
        row.addWidget(box)
        self.button(row, action_title, "clock", lambda: self.mark(box))
        layout.addLayout(row)
        return box

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Open video"), "",
                                              tr("Videos (*.mp4 *.mkv *.webm *.avi *.mov)"))
        if path:
            self.open_path(path)

    def open_path(self, path):
        path = Path(path)
        if self.output is not None or path == self.source:
            return
        self.player.stop()
        self.preview_end = None
        self.clips.clear()
        self.source = path
        self.source_name.setText(self.source.name)
        self.status.clear()
        self.update_duration(0)
        self.player.setSource(QUrl.fromLocalFile(str(self.source)))

    def update_duration(self, duration):
        self.seek.setRange(0, duration)
        for field in (self.start, self.end):
            field.setMaximum(duration / 1000)
        self.start.setValue(0)
        self.end.setValue(duration / 1000)
        self.export_button.setEnabled(duration > 0 and self.output is None)
        self.play_button.setEnabled(duration > 0)
        self.update_position(self.player.position())

    def update_position(self, position):
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        self.clock.setText(f"{timecode(position)} / {timecode(self.player.duration())}")
        if self.preview_end is not None and position >= self.preview_end:
            self.player.pause()
            self.preview_end = None

    def seek_video(self, position):
        self.preview_end = None
        self.player.setPosition(position)

    def toggle_playback(self):
        if not self.player.duration():
            return
        self.preview_end = None
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def mark(self, field):
        field.setValue(self.player.position() / 1000)

    def current_range(self):
        start, end = round(self.start.value() * 1000), round(self.end.value() * 1000)
        if end - start < 100:
            self.status.setText(tr("Choose a range of at least 0.1 seconds."))
            return None
        return start, end

    @staticmethod
    def set_range(item, bounds):
        start, end = bounds
        item.setText(f"{timecode(start)}  —  {timecode(end)}")
        item.setData(Qt.ItemDataRole.UserRole, [start, end])

    def insert_range(self, row, bounds):
        item = QListWidgetItem()
        self.set_range(item, bounds)
        self.clips.insertItem(row, item)
        return item

    def add_range(self):
        bounds = self.current_range()
        if bounds:
            self.clips.setCurrentItem(self.insert_range(self.clips.count(), bounds))

    def update_range(self):
        item = self.clips.currentItem()
        if item is not None and (bounds := self.current_range()):
            self.set_range(item, bounds)

    def select_range(self, current, previous):
        if current:
            start, end = current.data(Qt.ItemDataRole.UserRole)
            self.start.setValue(start / 1000)
            self.end.setValue(end / 1000)

    def remove_range(self):
        row = self.clips.currentRow()
        if row >= 0:
            self.clips.takeItem(row)

    def split_range(self):
        bounds = self.current_range()
        if bounds is None:
            return
        start, end = bounds
        position = self.player.position()
        if not start + 100 <= position <= end - 100:
            self.status.setText(tr("Move the playhead inside the range before splitting."))
            return
        row = self.clips.currentRow()
        if row < 0:
            row = self.clips.count()
            self.insert_range(row, (start, position))
        else:
            self.set_range(self.clips.item(row), (start, position))
        self.clips.setCurrentItem(self.insert_range(row + 1, (position, end)))

    def preview_range(self):
        if bounds := self.current_range():
            start, end = bounds
            self.preview_end = None
            self.player.setPosition(start)
            self.preview_end = end
            self.player.play()

    def export_video(self):
        if self.source is None or self.output is not None:
            return
        ranges = [self.clips.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.clips.count())]
        if not ranges:
            bounds = self.current_range()
            if bounds is None:
                return
            ranges = [bounds]
        ffmpeg = locate_ffmpeg()
        if ffmpeg is None:
            self.status.setText(tr("FFmpeg could not start"))
            return
        folder = save_directory("recording/folder", QStandardPaths.StandardLocation.MoviesLocation)
        path, _ = QFileDialog.getSaveFileName(
            self, tr("Export MP4"), str(folder / (self.source.stem + "_edit.mp4")), tr("MP4 video (*.mp4)")
        )
        if not path:
            return
        output = Path(path).with_suffix(".mp4")
        if output.exists():
            QMessageBox.warning(self, tr("File exists"), tr("Choose a new filename."))
            return
        self.player.pause()
        self.output = output
        self.log = ""
        self.export_button.setEnabled(False)
        self.open_button.setEnabled(False)
        self.cancel_button.show()
        self.status.setText(tr("Exporting video..."))
        args = ["-hide_banner", "-loglevel", "error", "-n", "-nostdin"]
        filters = []
        audio = self.player.hasAudio() and not self.mute.isChecked()
        for index, (start, end) in enumerate(ranges):
            args += ["-ss", f"{start / 1000:.3f}", "-t", f"{(end - start) / 1000:.3f}", "-i", str(self.source)]
            filters.append(f"[{index}:v:0]setpts=PTS-STARTPTS,pad=ceil(iw/2)*2:ceil(ih/2)*2[v{index}]")
            if audio:
                filters.append(f"[{index}:a:0]aresample=48000,asetpts=PTS-STARTPTS[a{index}]")
        inputs = "".join(f"[v{i}]" + (f"[a{i}]" if audio else "") for i in range(len(ranges)))
        filters.append(f"{inputs}concat=n={len(ranges)}:v=1:a={int(audio)}[video]" + ("[audio]" if audio else ""))
        args += ["-filter_complex", ";".join(filters), "-map", "[video]"]
        if audio:
            args += ["-map", "[audio]", "-c:a", "aac", "-b:a", "192k"]
        args += ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-movflags", "+faststart", str(output)]
        self.exporter.start(ffmpeg, args)

    def read_export_log(self):
        self.log = (self.log + bytes(self.exporter.readAllStandardOutput()).decode("utf-8", "replace"))[-6000:]

    def finished_export(self, code, exit_status):
        if self.output is None:
            return
        self.read_export_log()
        output, self.output = self.output, None
        self.export_button.setEnabled(self.player.duration() > 0)
        self.open_button.setEnabled(True)
        self.cancel_button.hide()
        if code == 0 and exit_status == QProcess.ExitStatus.NormalExit and output.is_file():
            self.owner.add_capture(path=output, kind="video")
            self.status.setText(tr("Saved: {path}").format(path=str(output)))
        else:
            output.unlink(missing_ok=True)
            self.status.setText(self.log or tr("Video export stopped."))

    def export_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.log = self.exporter.errorString()
            self.finished_export(1, QProcess.ExitStatus.CrashExit)

    def cancel_export(self):
        self.exporter.kill()

    def done(self, result):
        if self.output is not None:
            self.status.setText(tr("Finish or cancel the export before closing the editor."))
            return
        self.player.pause()
        super().done(result)
