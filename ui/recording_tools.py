
from PySide6.QtGui import QAction

from pages.screen_recorder import (
    ScreenRecorder
)

from ui.color_picker import tool_icon


class RecordingToolsMixin:

    def __init__(self, *args, **kwargs):

        self._recorder = None

        self._recorder_stop_action = None
        self._video_editor = None

        super().__init__(*args, **kwargs)

    # ======================================
    # OPEN RECORDER
    # ======================================

    def open_screen_recorder(
        self, checked=False
    ):

        active = (
            self._recorder is not None
            and self._recorder.job is not None
        )

        if not active:

            if not self.capture_available():
                return

        recorder = self.screen_recorder()
        recorder.show()

        self._recorder.raise_()

        self._recorder.activateWindow()

    def screen_recorder(self):
        if self._recorder is None:
            self._recorder = ScreenRecorder(self)
        return self._recorder

    def toggle_screen_recording(self):
        if self._recorder is not None and self._recorder.job == "record":
            self._recorder.stop_recording()
        elif self.capture_available():
            self.screen_recorder().start_recording(quick=True)

    def save_screen_replay(self):
        self.screen_recorder().save_replay()

    def toggle_screen_replay_buffer(self):
        self.screen_recorder().toggle_replay_buffer()

    def open_video_editor(self, path=None):
        if not self.capture_available():
            return
        if self._video_editor is None:
            from pages.video_editor import VideoEditor

            self._video_editor = VideoEditor(self)
        if path is not None:
            self._video_editor.open_path(path)
        self._video_editor.show()
        self._video_editor.raise_()
        self._video_editor.activateWindow()

    # ======================================
    # TRAY MENU
    # ======================================

    def setup_system_tray(self):

        super().setup_system_tray()

        if self._tray is None:
            return

        menu = self._tray_menu

        actions = menu.actions()

        anchor = actions[-1] if actions else None

        if (
            len(actions) >= 2
            and actions[-2].isSeparator()
        ):

            anchor = actions[-2]

        menu.insertSeparator(anchor)

        open_action = QAction(
            tool_icon("video"),
            "Screen Recorder",
            menu
        )

        open_action.triggered.connect(
            self.open_screen_recorder
        )

        menu.insertAction(
            anchor,
            open_action
        )

        self._recorder_stop_action = QAction(
            tool_icon("stop"),
            "Stop recording",
            menu
        )

        self._recorder_stop_action.setEnabled(False)

        self._recorder_stop_action.triggered.connect(
            self.stop_screen_recording
        )

        menu.insertAction(
            anchor,
            self._recorder_stop_action
        )
        self._record_hotkey_action = QAction(tool_icon("record"), "Start or stop recording", menu)
        self._record_hotkey_action.triggered.connect(self.toggle_screen_recording)
        menu.insertAction(anchor, self._record_hotkey_action)
        self._replay_hotkey_action = QAction(tool_icon("history"), "Save replay", menu)
        self._replay_hotkey_action.triggered.connect(self.save_screen_replay)
        menu.insertAction(anchor, self._replay_hotkey_action)
        self._buffer_hotkey_action = QAction(tool_icon("history"), "Start or stop replay buffer", menu)
        self._buffer_hotkey_action.triggered.connect(self.toggle_screen_replay_buffer)
        menu.insertAction(anchor, self._buffer_hotkey_action)
        edit_action = QAction(tool_icon("video"), "Video Editor", menu)
        edit_action.triggered.connect(lambda _: self.open_video_editor())
        menu.insertAction(anchor, edit_action)

    def stop_screen_recording(
        self, checked=False
    ):

        if self._recorder is not None:

            self._recorder.stop_recording()

    def update_recorder_tray(self, recording):

        if self._recorder_stop_action is not None:

            self._recorder_stop_action.setEnabled(
                recording
            )

        if self._tray is None:
            return

        if recording:

            self._tray.setToolTip(
                "MoonShot | Recording screen"
            )

        else:

            self._tray.setToolTip(
                "MoonShot | Capture. Edit. Create."
            )

    # ======================================
    # APPLICATION EXIT
    # ======================================

    def closeEvent(self, event):

        if (
            self._recorder is not None
            and (self._recorder.job is not None or self._recorder.replay_target is not None)
            or self._video_editor is not None and self._video_editor.output is not None
        ):

            event.ignore()

            self.tray_notify(
                "MoonShot Recorder",
                "Finish recording or export first."
            )

            return

        super().closeEvent(event)

        if event.isAccepted():

            if self._recorder is not None:

                self._recorder.close()
            if self._video_editor is not None:
                self._video_editor.close()
