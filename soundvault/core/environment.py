"""Runtime environment helpers: FFmpeg, JS runtime, shared yt-dlp options, OS helpers."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .config import APP_DIR

BIN_DIR = APP_DIR / "bin"
_ffmpeg_cache: str | None = None


def ffmpeg_dir() -> str | None:
    """Directory containing a correctly-named `ffmpeg` binary.

    yt-dlp expects the executable to be called `ffmpeg`; the imageio-ffmpeg
    binary has a versioned name, so it is copied to ~/.soundvault/bin first.
    """
    global _ffmpeg_cache
    if _ffmpeg_cache:
        return _ffmpeg_cache

    system = shutil.which("ffmpeg")
    if system:
        _ffmpeg_cache = str(Path(system).parent)
        return _ffmpeg_cache
    try:
        import imageio_ffmpeg

        src = Path(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        return None

    BIN_DIR.mkdir(parents=True, exist_ok=True)
    dst = BIN_DIR / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if not dst.exists() or dst.stat().st_size != src.stat().st_size:
        shutil.copy2(src, dst)
        dst.chmod(0o755)
    _ffmpeg_cache = str(BIN_DIR)
    return _ffmpeg_cache


def base_ydl_opts(cookies_browser: str = "None") -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "socket_timeout": 20,
        "retries": 5,
        # Lets yt-dlp fetch the YouTube challenge solver if it isn't bundled.
        "remote_components": ["ejs:github"],
    }
    # NOTE: an empty dict would *disable* JS runtimes, so only set when found.
    runtimes = {n: {} for n in ("deno", "node", "bun") if shutil.which(n)}
    if runtimes:
        opts["js_runtimes"] = runtimes
    if cookies_browser and cookies_browser != "None":
        opts["cookiesfrombrowser"] = (cookies_browser.lower(),)
    return opts


def reveal_in_folder(path: str | None, fallback_dir: str | None = None) -> None:
    p = Path(path) if path else None
    try:
        if sys.platform == "win32":
            if p and p.exists():
                subprocess.Popen(["explorer", f"/select,{p}"])
            else:
                os.startfile(fallback_dir or str(p.parent))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(p)] if p and p.exists() else ["open", fallback_dir or str(p.parent)])
        else:
            subprocess.Popen(["xdg-open", str(p.parent if p else fallback_dir)])
    except Exception:
        pass
