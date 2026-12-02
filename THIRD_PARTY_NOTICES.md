# MoonShot third-party components

MoonShot runs FFmpeg as a separate process. The Windows x64 distribution uses the
GPL-enabled Gyan essentials FFmpeg 9.0.2 build, including the libx264 encoder.

- [FFmpeg licensing](https://ffmpeg.org/legal.html)
- [Pinned FFmpeg executable and provenance in imageio-ffmpeg 0.8.2](https://github.com/imageio/imageio-ffmpeg/blob/v0.8.2/tools/ffmpeg-sources.json)
- [Gyan executable archive and release information](https://github.com/GyanD/codexffmpeg/releases/tag/9.0.2)
- [Build provider and source information](https://www.gyan.dev/ffmpeg/builds/)

Qt for Python and its Qt DLLs ship in the one-folder bundle as separate files.
The applicable license varies by module. The build copies whatever license
notices the wheel provides into the bundle.

- [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html)
- [Qt licensing obligations](https://www.qt.io/development/open-source-lgpl-obligations)
- [CPython license](https://docs.python.org/3/license.html)
- [Pillow license](https://github.com/python-pillow/Pillow/blob/main/LICENSE)
- [python-mss license](https://github.com/BoboTiG/python-mss/blob/main/LICENSE)
- [imageio-ffmpeg license](https://github.com/imageio/imageio-ffmpeg/blob/main/LICENSE)
- [PyAudioWPatch and PortAudio](https://github.com/s0d3s/PyAudioWPatch)
- [PyInstaller license and bootloader exception](https://pyinstaller.org/en/stable/license.html)

Before public redistribution, supply the corresponding source and build
information for the exact shipped FFmpeg, its bundled libraries and Qt components
under their applicable terms. The upstream links identify provenance. Include
the actual source delivery or offer with the published distribution and retain
the license files in the installer.
