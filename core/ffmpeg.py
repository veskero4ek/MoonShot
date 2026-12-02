import shutil
import subprocess
from functools import lru_cache

from core.preferences import ROOT


@lru_cache(maxsize=1)
def locate_ffmpeg():
    candidates = [str(ROOT / "bin" / "ffmpeg.exe"), str(ROOT / "ffmpeg.exe")]
    try:
        from imageio_ffmpeg import get_ffmpeg_exe

        candidates.append(get_ffmpeg_exe())
    except (ImportError, RuntimeError):
        pass
    system = shutil.which("ffmpeg")
    if system:
        candidates.append(system)
    for candidate in dict.fromkeys(candidates):
        try:
            subprocess.run(
                [candidate, "-version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                timeout=3,
                check=True,
            )
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        return candidate
    return None
