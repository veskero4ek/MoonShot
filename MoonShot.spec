import re
import sysconfig
from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct,
    VSVersionInfo,
)


root = Path(SPECPATH)
if sysconfig.get_platform() != "win-amd64":
    raise SystemExit("Build MoonShot with 64-bit x86 Windows Python.")
version = re.search(r'^VERSION = "([^"]+)"', (root / "core/preferences.py").read_text(),
                    re.MULTILINE).group(1)
version_tuple = (*map(int, version.split(".")), 0)
windows_version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=version_tuple, prodvers=version_tuple, mask=0x3F,
                      flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("FileDescription", "MoonShot"),
            StringStruct("FileVersion", version),
            StringStruct("OriginalFilename", "MoonShot.exe"),
            StringStruct("ProductName", "MoonShot"),
            StringStruct("ProductVersion", version),
        ])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)

qt = Path(find_spec("PySide6").origin).parent
ffmpeg_dir = Path(find_spec("imageio_ffmpeg").origin).parent / "binaries"
ffmpeg = ffmpeg_dir / "ffmpeg-win-x86_64-v9.0.2.exe"
if not ffmpeg.is_file():
    raise SystemExit("Install the Windows x64 imageio-ffmpeg wheel from requirements.txt.")

data = [(str(root / name), destination) for name, destination in (
    ("assets", "assets"), ("locales", "locales"), ("licenses", "licenses"),
    ("THIRD_PARTY_NOTICES.md", "licenses"),
)]
for folder in (qt / "translations", qt / "Qt" / "translations"):
    data.extend((str(file), "locales") for file in folder.glob("qtbase_*.qm")
                if file.stem in ("qtbase_ru", "qtbase_fr"))

for project in ("PySide6", "PySide6_Addons", "PySide6_Essentials", "shiboken6",
                "Pillow", "mss", "imageio-ffmpeg", "PyAudioWPatch", "PyInstaller"):
    package = distribution(project)
    for relative in package.files or ():
        relative = Path(relative)
        if "licenses" in relative.parts or relative.name.upper().startswith(("LICENSE", "COPYING")):
            path = Path(package.locate_file(relative))
            if path.is_file():
                data.append((str(path), str(Path("licenses") / project / relative.parent)))

analysis = Analysis(
    [str(root / "app.py")], pathex=[str(root)],
    binaries=[(str(ffmpeg), "imageio_ffmpeg/binaries")], datas=data,
    hiddenimports=["PySide6.QtSvg", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
                   "imageio_ffmpeg.binaries", "mss.windows"],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz, analysis.scripts, [], exclude_binaries=True, name="MoonShot",
    console=False, upx=False, icon=str(root / "assets" / "moonshot.ico"),
    version=windows_version,
)
collection = COLLECT(
    exe, analysis.binaries, analysis.datas, name="MoonShot", upx=False
)
