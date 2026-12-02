
import re
import os
import sqlite3
from tempfile import TemporaryDirectory
import mss

from pathlib import Path
from datetime import datetime

from PySide6.QtCore import (
    Qt, QTimer, QProcess,
    QElapsedTimer, QSignalBlocker, QStandardPaths, QUrl
)

from PySide6.QtGui import QDesktopServices

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QGridLayout, QFrame, QLabel,
    QComboBox, QCheckBox, QFileDialog, QSpinBox, QProgressBar,
    QMessageBox
)

from ui.presentation import tool_header
from ui.color_picker import (
    make_button, label, tool_icon
)
from core.preferences import data_directory, preference, save_directory, settings
from core.desktop_audio import DesktopAudio
from core.ffmpeg import locate_ffmpeg
from ui.localization import display_item, display_text, set_source_text, tr


class ScreenRecorder(QDialog):

    def __init__(self, owner):

        super().__init__()

        self.owner = owner

        self.setWindowTitle(
            "MoonShot | Screen Recorder"
        )

        self.setWindowIcon(
            tool_icon("video")
        )

        self.setMinimumWidth(480)

        self.ffmpeg = None
        self.job = None
        self.output = None
        self.last_video = None
        self.desktop_audio = None
        self.recorded_seconds = 0.0
        self.audio_failed = ""
        self.buffer = None
        self.replay_snapshot = None
        self.log = ""
        self.return_main = False
        self.return_recorder = True
        self.stop_requested = False

        # FFmpeg process

        self.process = QProcess(self)

        self.process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )

        self.process.readyReadStandardOutput.connect(
            self.read_output
        )

        self.process.started.connect(
            self.process_started
        )

        self.process.finished.connect(
            self.process_finished
        )

        self.process.errorOccurred.connect(
            self.process_error
        )
        self.replay_process = QProcess(self)
        self.replay_process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.replay_process.finished.connect(self.replay_finished)
        self.replay_process.errorOccurred.connect(self.replay_error)
        self.replay_target = None

        # Separate audio device scanner

        self.audio_process = QProcess(self)

        self.audio_process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )

        self.audio_process.finished.connect(
            self.audio_devices_found
        )

        self.audio_process.errorOccurred.connect(
            self.audio_scan_error
        )

        # Recording clock

        self.clock = QElapsedTimer()

        self.timer = QTimer(self)

        self.timer.setInterval(250)

        self.timer.timeout.connect(
            self.update_clock
        )

        self.start_timer = QTimer(self)

        self.start_timer.setSingleShot(True)

        self.start_timer.timeout.connect(
            self.launch_recording
        )

        self.stop_timer = QTimer(self, interval=15000, singleShot=True)
        self.stop_timer.timeout.connect(self.abort_recording)

        self.build_interface()

        self.apply_preferences()

        self.refresh_monitors()

        self.refresh_controls()

    # ==========================================
    # INTERFACE
    # ==========================================

    def build_interface(self):

        root = QVBoxLayout(self)

        root.setContentsMargins(
            20, 20, 20, 20
        )

        root.setSpacing(12)

        # Header

        header = QHBoxLayout()

        icon = QLabel()

        icon.setPixmap(
            tool_icon("video").pixmap(34, 34)
        )

        header.addWidget(icon)

        titles = QVBoxLayout()

        titles.addWidget(
            label("Screen Recorder", "title")
        )

        titles.addWidget(
            label(
                "Record. Share. Create.",
                "muted"
            )
        )

        header.addLayout(titles)

        header.addStretch()

        root.addWidget(tool_header(header))

        # Settings card

        card = QFrame()

        card.setObjectName("card")

        settings = QVBoxLayout(card)

        settings.setContentsMargins(
            14, 14, 14, 14
        )

        settings.setSpacing(12)

        settings.addWidget(
            label("CAPTURE SOURCE", "section")
        )

        row = QHBoxLayout()

        self.monitor_box = QComboBox()

        row.addWidget(self.monitor_box, 1)

        self.refresh_button = make_button(
            "Refresh",
            "new",
            self.refresh_monitors
        )

        row.addWidget(self.refresh_button)

        settings.addLayout(row)

        # FPS and quality

        grid = QGridLayout()

        grid.addWidget(
            label("FRAME RATE", "section"),
            0, 0
        )

        grid.addWidget(
            label("VIDEO QUALITY", "section"),
            0, 1
        )

        self.fps_box = QComboBox()

        for fps in (15, 30, 60):

            self.fps_box.addItem(
                f"{fps} FPS", fps
            )

        self.fps_box.setCurrentIndex(1)

        grid.addWidget(
            self.fps_box, 1, 0
        )

        self.quality_box = QComboBox()

        for title, crf in [
            ("Standard", 28),
            ("High", 23),
            ("Ultra", 18)
        ]:

            self.quality_box.addItem(
                title, crf
            )

        self.quality_box.setCurrentIndex(1)

        grid.addWidget(
            self.quality_box, 1, 1
        )

        settings.addLayout(grid)

        # Audio

        settings.addWidget(
            label("AUDIO INPUT", "section")
        )

        desktop_row = QHBoxLayout()
        self.desktop_box = QCheckBox("Desktop sound")
        self.desktop_box.setChecked(preference("recording/desktop_audio"))
        self.desktop_box.toggled.connect(
            lambda value: self.store_recording_choice("recording/desktop_audio", value)
        )
        desktop_row.addWidget(self.desktop_box)
        self.desktop_meter = QProgressBar()
        self.desktop_meter.setRange(0, 100)
        self.desktop_meter.setTextVisible(False)
        self.desktop_meter.setAccessibleName("Desktop audio level")
        desktop_row.addWidget(self.desktop_meter, 1)
        self.desktop_gain = self.gain_box("Desktop volume", "recording/desktop_gain")
        desktop_row.addWidget(self.desktop_gain)
        settings.addLayout(desktop_row)

        self.playback_box = QComboBox()
        self.playback_box.setProperty("localizedItemCount", 1)
        self.playback_box.setAccessibleName("Playback device")
        self.set_playback_devices(())
        self.playback_box.currentIndexChanged.connect(
            lambda _: self.store_recording_choice("recording/playback_device", self.playback_box.currentData() or "")
        )
        settings.addWidget(self.playback_box)

        row = QHBoxLayout()

        self.audio_box = QComboBox()
        self.audio_box.setProperty("localizedItemCount", 1)

        self.audio_box.addItem(
            "No microphone", None
        )
        microphone = preference("recording/microphone")
        if microphone:
            self.audio_box.addItem(microphone, microphone)
            self.audio_box.setCurrentIndex(1)
        self.audio_box.currentIndexChanged.connect(
            lambda _: self.store_recording_choice("recording/microphone", self.audio_box.currentData() or "")
        )

        row.addWidget(self.audio_box, 1)

        self.audio_scan_button = make_button(
            "Scan",
            "search",
            self.scan_audio_devices
        )

        row.addWidget(
            self.audio_scan_button
        )
        self.mic_gain = self.gain_box("Microphone volume", "recording/mic_gain")
        row.addWidget(self.mic_gain)

        settings.addLayout(row)

        settings.addWidget(
            label(
                "Scan to find playback devices and microphones.",
                "muted"
            )
        )

        self.cursor_box = QCheckBox(
            "Show mouse cursor"
        )

        self.cursor_box.setChecked(True)

        settings.addWidget(self.cursor_box)

        self.settings_card = card

        root.addWidget(card)

        # Recording indicator

        clock_card = QFrame()

        clock_card.setObjectName("recordingMonitor")

        clock_layout = QVBoxLayout(clock_card)

        self.time_label = QLabel("00:00:00")

        self.time_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.time_label.setStyleSheet("""
            color: #F1F4FC;
            font-size: 37px;
            font-weight: bold;
        """)

        clock_layout.addWidget(
            self.time_label
        )

        self.recording_label = QLabel(
            "Ready to record"
        )

        self.recording_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.recording_label.setStyleSheet(
            "color: #98A3B9;"
        )

        clock_layout.addWidget(
            self.recording_label
        )

        root.addWidget(clock_card)

        # Main controls

        row = QHBoxLayout()

        self.start_button = make_button(
            "Start recording",
            "video",
            self.start_recording
        )

        self.start_button.setObjectName(
            "primary"
        )

        row.addWidget(
            self.start_button, 1
        )

        self.stop_button = make_button(
            "Stop",
            "stop",
            self.stop_recording
        )

        self.stop_button.setStyleSheet("""
            QPushButton {
                color: #FCA5A5;
                background: #482531;
                border: 1px solid #75404E;
                border-radius: 8px;
                padding: 12px;
                font-weight: bold;
            }

            QPushButton:hover {
                background: #693344;
            }

            QPushButton:disabled {
                color: #626B80;
                background: #202534;
                border-color: #353B4C;
            }
        """)

        row.addWidget(self.stop_button)

        root.addLayout(row)

        # Export controls

        row = QHBoxLayout()

        self.gif_button = make_button(
            "Export GIF",
            "file_video",
            self.export_gif
        )

        row.addWidget(
            self.gif_button, 1
        )

        self.folder_button = make_button(
            "Open folder",
            "open_image",
            self.open_output_folder
        )

        row.addWidget(
            self.folder_button
        )

        root.addLayout(row)

        clips = QHBoxLayout()
        self.replay_button = make_button("Save replay", "history", self.save_replay)
        self.buffer_button = make_button("Start replay buffer", "record", self.toggle_replay_buffer)
        self.editor_button = make_button("Edit video", "pen", self.open_video_editor)
        clips.addWidget(self.replay_button)
        clips.addWidget(self.buffer_button)
        clips.addWidget(self.editor_button)
        root.addLayout(clips)

        self.status = label(
            "All recordings are stored locally.",
            "muted"
        )

        self.status.setWordWrap(True)

        root.addWidget(self.status)

    # ==========================================
    # FFMPEG
    # ==========================================

    def apply_preferences(self):
        if self.job is not None:
            return
        self.fps_box.setCurrentIndex(max(0, self.fps_box.findData(preference("recording/fps"))))
        self.quality_box.setCurrentIndex(max(0, self.quality_box.findData(preference("recording/quality"))))
        self.cursor_box.setChecked(preference("recording/cursor"))
        self.desktop_box.setChecked(preference("recording/desktop_audio"))
        self.desktop_gain.setValue(preference("recording/desktop_gain"))
        self.mic_gain.setValue(preference("recording/mic_gain"))
        if not preference("recording/playback_device"):
            self.playback_box.setCurrentIndex(0)
        if not preference("recording/microphone"):
            self.audio_box.setCurrentIndex(0)

    @staticmethod
    def store_recording_choice(key, value):
        settings().setValue(key, value)

    def gain_box(self, title, key):
        field = QSpinBox()
        field.setRange(0, 200)
        field.setValue(preference(key))
        field.setSuffix("%")
        field.setAccessibleName(title)
        field.setToolTip(title)
        field.valueChanged.connect(lambda value: self.store_recording_choice(key, value))
        return field

    def set_playback_devices(self, devices):
        selected = preference("recording/playback_device")
        with QSignalBlocker(self.playback_box):
            self.playback_box.clear()
            self.playback_box.addItem("Default Windows output", "")
            for name in dict.fromkeys([*devices, *([selected] if selected else [])]):
                self.playback_box.addItem(name, name)
            self.playback_box.setCurrentIndex(max(0, self.playback_box.findData(selected)))

    def find_ffmpeg(self):

        if self.ffmpeg:
            return True
        self.ffmpeg = locate_ffmpeg()
        if self.ffmpeg:
            return True
        locate_ffmpeg.cache_clear()

        QMessageBox.warning(
            self,
            tr("FFmpeg could not start"),
            tr("Install MoonShot's dependencies in the Python environment "
            "used to launch the app:\n\n"
            "python -m pip install -r requirements.txt\n\n"
            "Then reopen the recorder and try again.")
        )

        return False

    # ==========================================
    # MONITORS
    # ==========================================

    def refresh_monitors(self):

        if self.job is not None:
            return

        selected = self.monitor_box.currentData()
        self.monitor_box.clear()

        try:

            with mss.MSS() as session:

                monitors = [
                    dict(m)
                    for m in session.monitors
                ]

            for index, monitor in enumerate(monitors):

                width = monitor["width"]
                height = monitor["height"]

                source = ("All monitors · {width} × {height}" if index == 0
                          else "Monitor {number} · {width} × {height}")
                self.monitor_box.addItem("", monitor)
                display_item(self.monitor_box, index, source, number=index, width=width, height=height)

            if self.monitor_box.count() > 1:
                previous = self.monitor_box.findData(selected) if selected else -1
                self.monitor_box.setCurrentIndex(previous if previous >= 0 else 1)

        except Exception as error:

            set_source_text(self.status, str(error))

        self.refresh_controls()

    # ==========================================
    # AUDIO DEVICES
    # ==========================================

    def scan_audio_devices(self):

        if self.job is not None:
            return

        if (
            self.audio_process.state()
            != QProcess.ProcessState.NotRunning
        ):

            return

        if not self.find_ffmpeg():
            return

        try:
            self.set_playback_devices(DesktopAudio.playback_devices())
        except (ImportError, OSError, RuntimeError) as error:
            self.owner.tray_notify("MoonShot Recorder", str(error))

        self.audio_scan_button.setEnabled(False)

        set_source_text(self.status, 
            "Searching for audio devices..."
        )

        self.audio_process.start(
            self.ffmpeg,
            [
                "-hide_banner",
                "-list_devices", "true",
                "-f", "dshow",
                "-i", "dummy"
            ]
        )

    def audio_devices_found(self, *args):

        output = bytes(
            self.audio_process.readAllStandardOutput()
        ).decode(
            "utf-8", errors="replace"
        )

        devices = []

        for name in re.findall(
            r'"([^"\r\n]+)"\s+\(audio\)',
            output
        ):

            if name not in devices:

                devices.append(name)

        selected = self.audio_box.currentData()
        with QSignalBlocker(self.audio_box):
            self.audio_box.clear()
            self.audio_box.addItem("No microphone", None)
            for name in devices:
                self.audio_box.addItem(name, name)
            self.audio_box.setCurrentIndex(max(0, self.audio_box.findData(selected)))
        self.store_recording_choice("recording/microphone", self.audio_box.currentData() or "")
        self.audio_scan_button.setEnabled(True)

        display_text(self.status, "Found {count} audio device(s).", count=len(devices))

    def audio_scan_error(self, error):

        self.audio_scan_button.setEnabled(True)

        set_source_text(self.status, 
            self.audio_process.errorString()
        )

    # ==========================================
    # START RECORDING
    # ==========================================

    def toggle_replay_buffer(self):
        if self.buffer is not None:
            self.stop_recording()
        else:
            self.start_recording(quick=True, buffered=True)

    def start_recording(self, *, quick=False, buffered=False):

        if self.job is not None:
            return

        if not self.owner.capture_available():
            return

        if not self.find_ffmpeg():
            return

        monitor = self.monitor_box.currentData()

        if not monitor:

            QMessageBox.warning(
                self,
                tr("Recorder"),
                tr("Select a monitor first.")
            )

            return

        name = datetime.now().strftime("MoonShot_%Y-%m-%d_%H-%M-%S_%f.mp4")

        folder = save_directory("recording/folder", QStandardPaths.StandardLocation.MoviesLocation)

        path = str(folder / name)
        if not quick:
            path, _ = QFileDialog.getSaveFileName(
                self, tr("Save recording"), path, tr("MP4 video (*.mp4)")
            )

        if not path:
            return

        target = Path(path).with_suffix(".mp4")

        # Never overwrite an existing recording.

        if target.exists():

            QMessageBox.warning(
                self,
                tr("File exists"),
                tr("Choose a new filename.")
            )

            return

        if buffered:
            try:
                self.buffer = TemporaryDirectory(prefix="replay-buffer-", dir=data_directory(), ignore_cleanup_errors=True)
            except OSError as error:
                QMessageBox.warning(self, tr("Recorder"), str(error))
                return
            target = Path(self.buffer.name) / "buffer.m3u8"
        self.output = target

        self.selected_monitor = monitor
        self.recorded_seconds = 0.0
        self.audio_failed = ""

        self.job = "record"

        self.log = ""

        self.stop_requested = False

        self.owner.capture_busy = True

        self.return_main = (
            self.owner.isVisible()
            and not self.owner.isMinimized()
        )
        self.return_recorder = self.isVisible() or not quick

        self.owner.hide()

        tray = getattr(
            self.owner, "_tray", None
        )

        # Hide recorder only when tray controls exist.

        if tray is not None and tray.isVisible():

            self.hide()

        self.time_label.setText("00:00:00")

        self.recording_label.setText(
            "Starting recording..."
        )

        set_source_text(self.status, 
            "Preparing screen capture..."
        )

        self.refresh_controls()

        self.owner.update_recorder_tray(True)

        self.start_timer.start(700)

    def recording_arguments(
        self, monitor, target
    ):

        fps = self.fps_box.currentData()

        crf = self.quality_box.currentData()

        audio = self.audio_box.currentData()

        width = monitor["width"]
        height = monitor["height"]

        args = [
            "-hide_banner",
            "-n",
            "-loglevel", "warning",
            "-progress", "pipe:1", "-nostats",

            "-f", "gdigrab",

            "-framerate", str(fps),

            "-draw_mouse",
            "1" if self.cursor_box.isChecked()
            else "0",

            "-offset_x",
            str(monitor["left"]),

            "-offset_y",
            str(monitor["top"]),

            "-video_size",
            f"{width}x{height}",

            "-i", "desktop"
        ]

        sources = []
        if self.desktop_audio is not None:
            args += self.desktop_audio.input_arguments()
            sources.append(self.desktop_gain.value())

        if audio:

            args += [
                "-f", "dshow",
                "-i", f"audio={audio}"
            ]
            sources.append(self.mic_gain.value())

        args += [
            "-map", "0:v:0",

            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",

            "-c:v", "libx264",

            "-preset", "ultrafast",

            "-crf", str(crf),
            "-g", str(fps * 2),

            "-pix_fmt", "yuv420p"
        ]

        if sources:
            filters = [
                f"[{index}:a:0]aresample=48000:async=1,aformat=channel_layouts=stereo,volume={gain / 100}[a{index}]"
                for index, gain in enumerate(sources, 1)
            ]
            if len(sources) == 2:
                filters.append("[a1][a2]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95:level=0[mix]")
                audio_output = "[mix]"
            else:
                filters.append("[a1]alimiter=limit=0.95:level=0[audio]")
                audio_output = "[audio]"
            args += ["-filter_complex", ";".join(filters), "-map", audio_output, "-c:a", "aac", "-b:a", "192k"]
        else:

            args += ["-an"]

        if self.buffer is None:
            args += ["-movflags", "+frag_keyframe+empty_moov+default_base_moof", "-flush_packets", "1"]
        else:
            args += [
                "-sc_threshold", "0", "-f", "hls", "-hls_time", "2",
                "-hls_list_size", str((self.replay_limit() + 1) // 2 + 1),
                "-hls_flags", "delete_segments+temp_file+independent_segments",
                "-hls_segment_filename", str(target.parent / "part_%09d.ts"),
            ]
        args.append(str(target))

        return args

    def launch_recording(self):

        if self.job != "record":
            return

        if self.desktop_box.isChecked():
            try:
                self.desktop_audio = DesktopAudio(self.playback_box.currentData() or "")
                self.desktop_audio.start()
            except (ImportError, OSError, RuntimeError, ValueError) as error:
                self.desktop_audio = None
                self.finish_job(False, tr("Desktop sound could not start.") + "\n" + str(error))
                return
        self.process.start(
            self.ffmpeg,
            self.recording_arguments(self.selected_monitor, self.output)
        )

    # ==========================================
    # PROCESS LIFECYCLE
    # ==========================================

    def process_started(self):

        if self.job == "record":

            self.clock.start()

            self.timer.start()

            self.recording_label.setText("Replay buffer active" if self.buffer else "● RECORDING")

            self.recording_label.setStyleSheet(
                "color: #FF5252;"
                "font-weight: bold;"
            )

            self.owner.tray_notify(
                "MoonShot Recorder",
                "Replay buffer active" if self.buffer else "Recording started. Stop it from the tray menu."
            )

            if self.stop_requested:

                self.process.write(b"q\n")

    def read_output(self):

        chunk = bytes(
            self.process.readAllStandardOutput()
        ).decode(
            "utf-8",
            errors="replace"
        )

        self.log = (
            self.log + chunk
        )[-8000:]
        if self.job == "record":
            times = re.findall(r"^out_time_us=(\d+)\r?$", self.log, flags=re.MULTILINE)
            if times:
                self.recorded_seconds = int(times[-1]) / 1_000_000

    def process_error(self, error):

        if (
            error
            == QProcess.ProcessError.FailedToStart
            and self.job is not None
        ):

            message = self.process.errorString()

            self.ffmpeg = None
            locate_ffmpeg.cache_clear()

            self.finish_job(
                False, message
            )

    def process_finished(
        self, code, exit_status
    ):

        if self.job is None:
            return

        self.read_output()

        try:
            exists = self.output is not None and self.output.stat().st_size > 0
        except OSError:
            exists = False

        success = (
            code == 0
            and exit_status
            == QProcess.ExitStatus.NormalExit
            and (exists or self.buffer is not None)
        )

        if success:

            self.finish_job(True)

        else:

            self.finish_job(
                False,
                self.log.strip()
                or f"FFmpeg exit code: {code}"
            )

    def finish_job(
        self, success, error=""
    ):

        previous_job = self.job
        buffered = self.buffer is not None
        if buffered:
            self.buffer.cleanup()
            self.buffer = None
            self.output = None
        if self.desktop_audio is not None:
            self.audio_failed = self.desktop_audio.error or self.audio_failed
            self.desktop_audio.close()
            self.desktop_audio = None
        self.desktop_meter.reset()

        self.start_timer.stop()

        self.stop_timer.stop()

        self.timer.stop()

        self.job = None

        self.owner.capture_busy = False

        self.stop_requested = False

        self.owner.update_recorder_tray(False)

        if self.return_main:

            self.owner.show()

        self.return_main = False

        if self.return_recorder or error or self.audio_failed:
            self.show()
            self.raise_()
            self.activateWindow()

        self.recording_label.setStyleSheet(
            "color: #98A3B9;"
        )

        if success and buffered:
            self.recording_label.setText("Replay buffer stopped")
            set_source_text(self.status, "Replay buffer stopped")
        elif success:

            if previous_job == "record":

                self.last_video = self.output

                self.recording_label.setText(
                    "Recording saved"
                )

            else:

                self.recording_label.setText(
                    "GIF exported"
                )

            display_text(self.status, "Saved: {path}", path=str(self.output))

            self.owner.tray_notify(
                "MoonShot",
                "Your file has been saved."
            )
            self.owner.add_capture(path=self.output, kind="video" if previous_job == "record" else "gif")
            if previous_job == "record" and self.audio_failed:
                QMessageBox.warning(self, tr("Desktop sound could not continue."), self.audio_failed)

        else:

            self.recording_label.setText(
                "Operation stopped"
            )

            set_source_text(self.status, 
                "No successful export was confirmed."
            )

            if error:

                QMessageBox.warning(
                    self,
                    tr("FFmpeg"),
                    error[-3000:]
                )

        self.refresh_controls()

    # ==========================================
    # STOP RECORDING
    # ==========================================

    def stop_recording(self):

        if self.job != "record":
            return

        # Cancel before FFmpeg has started.

        if self.start_timer.isActive():

            self.start_timer.stop()

            self.finish_job(False)

            return

        if self.stop_requested:
            return

        self.stop_requested = True

        self.recording_label.setText(
            "Finishing recording..."
        )

        set_source_text(self.status, "Stopping replay buffer..." if self.buffer else "Finalizing the MP4 file.")

        self.refresh_controls()
        self.stop_timer.start()

        # Graceful shutdown using FFmpeg's q command.

        if (
            self.process.state()
            == QProcess.ProcessState.Running
        ):

            self.process.write(b"q\n")

    def abort_recording(self):
        if self.job == "record" and self.process.state() != QProcess.ProcessState.NotRunning:
            self.log += "\n" + tr("FFmpeg did not finish in time. The recording may be incomplete.")
            self.process.kill()

    def update_clock(self):

        if self.desktop_audio is not None:
            self.desktop_meter.setValue(self.desktop_audio.level)
            if self.desktop_audio.error and not self.audio_failed:
                self.audio_failed = self.desktop_audio.error
                self.owner.tray_notify("MoonShot Recorder", "Desktop sound could not continue.")
        if not self.clock.isValid():
            return

        seconds = self.clock.elapsed() // 1000

        hours, remainder = divmod(
            seconds, 3600
        )

        minutes, seconds = divmod(
            remainder, 60
        )

        self.time_label.setText(
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}"
        )

    def latest_video(self):
        if self.last_video is not None and self.last_video.is_file():
            return self.last_video
        try:
            rows = self.owner.history.query(kind="video")
        except sqlite3.Error:
            rows = ()
        for row in rows:
            path = Path(row["path"])
            if path.is_file():
                return path
        return None

    def open_video_editor(self):
        self.owner.open_video_editor(self.latest_video())

    @staticmethod
    def replay_limit():
        return max(5, min(300, preference("recording/replay_seconds")))

    def snapshot_buffer(self, seconds):
        segments = sorted(Path(self.buffer.name).glob("part_*.ts"))
        selected = segments[-((seconds + 1) // 2):]
        if not selected:
            return None
        snapshot = TemporaryDirectory(prefix="replay-clip-", dir=data_directory(), ignore_cleanup_errors=True)
        root = Path(snapshot.name)
        try:
            for segment in selected:
                os.link(segment, root / segment.name)
            playlist = root / "clip.ffconcat"
            playlist.write_text("ffconcat version 1.0\n" +
                                "".join(f"file '{segment.name}'\n" for segment in selected),
                                encoding="ascii")
        except OSError:
            snapshot.cleanup()
            raise
        self.replay_snapshot = snapshot
        return playlist, len(selected)

    def save_replay(self):
        if self.replay_target is not None or not self.find_ffmpeg():
            return
        limit = self.replay_limit()
        trim = []
        if self.buffer is not None:
            try:
                snapshot = self.snapshot_buffer(limit)
            except OSError as error:
                self.owner.tray_notify("MoonShot Recorder", str(error))
                return
            if snapshot is None:
                self.owner.tray_notify("MoonShot Recorder", "Wait for a few seconds of recording before saving a replay.")
                return
            source, segment_count = snapshot
            extra = max(0, segment_count * 2 - limit)
            if extra:
                trim = ["-ss", str(extra)]
            duration = limit
            seek = ["-f", "concat"]
        elif self.job == "record":
            end = self.recorded_seconds - 2.2
            source = self.output
            if end < 1 or not source.is_file():
                self.owner.tray_notify("MoonShot Recorder", "Wait for a few seconds of recording before saving a replay.")
                return
            duration = min(limit, end)
            seek = ["-ss", f"{end - duration:.3f}"]
        else:
            source = self.latest_video()
            if source is None:
                self.owner.tray_notify("MoonShot Recorder", "Record a video before saving a replay.")
                return
            duration = limit
            seek = ["-sseof", str(-limit)]
        folder = save_directory("recording/folder", QStandardPaths.StandardLocation.MoviesLocation)
        self.replay_target = folder / datetime.now().strftime("MoonShot_Replay_%Y-%m-%d_%H-%M-%S_%f.mp4")
        self.replay_button.setEnabled(False)
        self.replay_process.start(self.ffmpeg, [
            "-hide_banner", "-loglevel", "error", "-n", "-nostdin", *seek, "-i", str(source),
            *trim, "-t", f"{duration:.3f}", "-map", "0:v:0", "-map", "0:a:0?",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21", "-c:a", "aac",
            "-movflags", "+faststart", str(self.replay_target),
        ])

    def replay_finished(self, code, exit_status):
        target = self.replay_target
        if target is None:
            return
        self.replay_target = None
        if self.replay_snapshot is not None:
            self.replay_snapshot.cleanup()
            self.replay_snapshot = None
        self.replay_button.setEnabled(True)
        log = bytes(self.replay_process.readAllStandardOutput()).decode("utf-8", "replace")
        if code == 0 and exit_status == QProcess.ExitStatus.NormalExit and target.is_file() and target.stat().st_size:
            self.owner.add_capture(path=target, kind="video")
            display_text(self.status, "Saved: {path}", path=str(target))
            self.owner.tray_notify("MoonShot Recorder", "Replay saved")
        else:
            target.unlink(missing_ok=True)
            message = log.strip() or "Unable to save the replay."
            set_source_text(self.status, message)
            self.owner.tray_notify("MoonShot Recorder", message)

    def replay_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.replay_finished(1, QProcess.ExitStatus.CrashExit)

    # ==========================================
    # GIF EXPORT
    # ==========================================

    def export_gif(self):

        if self.job is not None:
            return

        if not self.owner.capture_available():
            return

        if not self.find_ffmpeg():
            return

        source = self.last_video

        if source is None or not source.is_file():

            path, _ = QFileDialog.getOpenFileName(
                self,
                tr("Choose a video"),
                "",
                tr("Videos (*.mp4 *.mkv *.webm *.avi *.mov)")
            )

            if not path:
                return

            source = Path(path)

        target, _ = QFileDialog.getSaveFileName(
            self,
            tr("Export GIF"),
            str(source.with_suffix(".gif")),
            tr("GIF animation (*.gif)")
        )

        if not target:
            return

        target = Path(target).with_suffix(".gif")

        if target.exists():

            QMessageBox.warning(
                self,
                tr("File exists"),
                tr("Choose a new filename.")
            )

            return

        self.job = "gif"

        self.output = target

        self.log = ""

        self.owner.capture_busy = True

        self.recording_label.setText(
            "Exporting GIF..."
        )

        set_source_text(self.status, 
            "Converting the first 15 seconds "
            "of the selected video."
        )

        self.refresh_controls()

        filters = (
            "[0:v]fps=12,"
            "scale='min(800,iw)':-1:"
            "flags=lanczos,"
            "split[a][b];"
            "[a]palettegen[p];"
            "[b][p]paletteuse"
        )

        self.process.start(
            self.ffmpeg,
            [
                "-hide_banner",
                "-n",
                "-loglevel", "warning",
                "-t", "15",
                "-i", str(source),
                "-filter_complex", filters,
                "-an",
                "-loop", "0",
                str(target)
            ]
        )

    # ==========================================
    # UTILITIES
    # ==========================================

    def open_output_folder(self):

        if self.output is not None:

            folder = self.output.parent

        else:

            folder = save_directory("recording/folder", QStandardPaths.StandardLocation.MoviesLocation)

        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(folder))
        )

    def refresh_controls(self):

        idle = self.job is None

        self.settings_card.setEnabled(idle)

        self.start_button.setEnabled(
            idle
            and self.monitor_box.count() > 0
        )

        self.stop_button.setEnabled(
            self.job == "record"
            and not self.stop_requested
        )

        self.gif_button.setEnabled(idle)
        self.editor_button.setEnabled(idle)
        self.buffer_button.setText("Stop replay buffer" if self.buffer else "Start replay buffer")
        self.buffer_button.setEnabled(idle or self.buffer is not None and not self.stop_requested)

    def closeEvent(self, event):

        if self.job is not None:

            event.ignore()

            set_source_text(self.status, 
                "Finish the current operation first."
            )

            return

        if (
            self.audio_process.state()
            != QProcess.ProcessState.NotRunning
        ):

            self.audio_process.kill()

        event.accept()
