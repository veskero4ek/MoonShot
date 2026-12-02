import socket
from array import array
from queue import Empty, Full, Queue
from threading import Event, Thread
from time import monotonic


class DesktopAudio:
    """Send WASAPI loopback PCM to the recorder over a local socket."""

    def __init__(self, device_name=""):
        import pyaudiowpatch as pyaudio

        self.api = pyaudio
        self.audio = pyaudio.PyAudio()
        self.listener = None
        try:
            if device_name:
                output = next((item for item in self.audio.get_loopback_device_info_generator()
                               if item["name"] == device_name), None)
                if output is None:
                    raise OSError("The selected playback device is no longer available.")
            else:
                output = self.audio.get_default_wasapi_loopback()
            self.channels = int(output["maxInputChannels"])
            self.rate = int(output["defaultSampleRate"])
            self.device = int(output["index"])
            if self.channels < 1 or self.rate < 1:
                raise OSError("No usable Windows playback device was found.")
            self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.listener.bind(("127.0.0.1", 0))
            self.listener.listen(1)
            self.listener.settimeout(.25)
            self.port = self.listener.getsockname()[1]
        except Exception:
            if self.listener is not None:
                self.listener.close()
            self.audio.terminate()
            raise
        self.stopped = Event()
        self.blocks = Queue(maxsize=24)
        self.frames = max(1, self.rate // 50)
        self.level = 0
        self.error = ""

    def start(self):
        Thread(target=self.run, name="MoonShot WASAPI", daemon=True).start()

    @staticmethod
    def playback_devices():
        import pyaudiowpatch as pyaudio

        with pyaudio.PyAudio() as audio:
            return [item["name"] for item in audio.get_loopback_device_info_generator()]

    def close(self):
        self.stopped.set()

    def input_arguments(self):
        return [
            "-f", "s16le", "-ar", str(self.rate), "-ac", str(self.channels),
            "-probesize", "32", "-analyzeduration", "1",
            "-rw_timeout", "5000000", "-i", f"tcp://127.0.0.1:{self.port}",
        ]

    def capture(self, samples, frame_count, time_info, flags):
        if samples:
            try:
                self.blocks.put_nowait(samples)
            except Full:
                pass
        return None, self.api.paContinue

    def run(self):
        stream = None
        try:
            with self.listener:
                until = monotonic() + 15
                while not self.stopped.is_set():
                    try:
                        connection, _ = self.listener.accept()
                        break
                    except TimeoutError:
                        if monotonic() >= until:
                            raise OSError("FFmpeg did not connect to desktop audio.")
                else:
                    return
                with connection:
                    connection.settimeout(4)
                    stream = self.audio.open(
                        format=self.api.paInt16, channels=self.channels, rate=self.rate,
                        input=True, input_device_index=self.device,
                        frames_per_buffer=self.frames, stream_callback=self.capture,
                    )
                    silence = bytes(self.frames * self.channels * 2)
                    period = self.frames / self.rate
                    deadline = monotonic() + period
                    while not self.stopped.is_set():
                        if self.stopped.wait(max(0, deadline - monotonic())):
                            break
                        deadline = max(deadline + period, monotonic())
                        try:
                            block = self.blocks.get_nowait()
                        except Empty:
                            block = silence
                        connection.sendall(block)
                        self.level = min(100, max(map(abs, array("h", block)), default=0) * 100 // 32768)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as error:
            if not self.stopped.is_set():
                self.error = str(error)
        finally:
            self.level = 0
            try:
                if stream is not None:
                    stream.close()
            finally:
                self.audio.terminate()
