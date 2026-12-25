from __future__ import annotations

import ctypes
import glob
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Callable

import imageio_ffmpeg
import yt_dlp
from PIL import Image

from .environment import base_ydl_opts, ffmpeg_dir
from .models import Track

if sys.platform == "win32":
    _winmm = ctypes.windll.winmm

    def _mci(cmd: str) -> str:
        buf = ctypes.create_unicode_buffer(256)
        _winmm.mciSendStringW(cmd, buf, 255, 0)
        return buf.value
else:
    def _mci(cmd: str) -> str:
        return ""


class PreviewPlayer:
    """Safe, non-blocking preview player that avoids reading incomplete .part streams."""

    ALIAS = "sv_preview_snd"
    VIDEO_W = 320
    VIDEO_H = 180
    FPS = 10

    def __init__(
        self,
        post_ui: Callable,
        on_state_change: Callable[[str | None, str, str, float, bool], None],
    ):
        self._post = post_ui
        self._on_state = on_state_change
        self._lock = threading.Lock()
        self._token = 0
        self._active_url: str | None = None
        self._active_title: str = ""
        self._state: str = "stopped"
        self._duration_sec: float = 0.0
        self._jpeg_frames: list[bytes] = []
        self._base_dir = tempfile.mkdtemp(prefix="sv_prev_")
        self._cache: dict[str, dict] = {}
        self._active_procs: list[subprocess.Popen] = []

    @property
    def active_url(self) -> str | None:
        return self._active_url

    @property
    def state(self) -> str:
        return self._state

    @property
    def duration_sec(self) -> float:
        return self._duration_sec

    @property
    def has_video(self) -> bool:
        return bool(self._jpeg_frames)

    def get_frame_at(self, pos_sec: float) -> Image.Image | None:
        frames = self._jpeg_frames
        if not frames:
            return None
        idx = min(max(0, int(pos_sec * self.FPS)), len(frames) - 1)
        try:
            return Image.open(io.BytesIO(frames[idx]))
        except Exception:
            return None

    def toggle_track(self, track: Track, cookies_browser: str = "None") -> None:
        with self._lock:
            is_same = self._active_url == track.url
            self._token += 1
            token = self._token

        self._kill_procs()
        self._mci_close()
        self._jpeg_frames = []

        if is_same:
            self._active_url = None
            self._active_title = ""
            self._state = "stopped"
            self._duration_sec = 0.0
            self._on_state(None, "stopped", "", 0.0, False)
            return

        self._active_url = track.url
        self._active_title = track.title
        self._duration_sec = 0.0

        cached = self._cache.get(track.url)
        if cached and os.path.exists(cached["wav"]):
            self._jpeg_frames = cached["frames"]
            self._start_audio_on_ui(token, cached["wav"], cached["dur"])
            return

        self._state = "loading"
        self._on_state(track.url, "loading", track.title, 0.0, False)

        threading.Thread(
            target=self._worker,
            args=(token, track, cookies_browser),
            daemon=True,
            name="sv-preview-worker",
        ).start()

    def toggle_play_pause(self) -> None:
        if sys.platform != "win32" or not self._active_url:
            return
        if self._state == "playing":
            _mci(f"pause {self.ALIAS}")
            self._state = "paused"
            self._on_state(self._active_url, "paused", self._active_title, self._duration_sec, self.has_video)
        elif self._state == "paused":
            _mci(f"resume {self.ALIAS}")
            self._state = "playing"
            self._on_state(self._active_url, "playing", self._active_title, self._duration_sec, self.has_video)

    def seek(self, target_sec: float) -> None:
        if sys.platform != "win32" or self._state not in ("playing", "paused"):
            return
        ms = max(0, min(int(target_sec * 1000), int(self._duration_sec * 1000)))
        if self._state == "playing":
            _mci(f"play {self.ALIAS} from {ms}")
        else:
            _mci(f"seek {self.ALIAS} to {ms}")

    def get_position_sec(self) -> float:
        if sys.platform != "win32" or self._state not in ("playing", "paused"):
            return 0.0
        raw = _mci(f"status {self.ALIAS} position")
        try:
            pos_sec = int(raw) / 1000.0
        except ValueError:
            return 0.0

        if self._state == "playing" and self._duration_sec > 0 and pos_sec >= self._duration_sec - 0.25:
            mode = _mci(f"status {self.ALIAS} mode")
            if mode == "stopped":
                self.stop()
                return 0.0
        return pos_sec

    def stop(self) -> None:
        with self._lock:
            self._token += 1

        self._kill_procs()
        self._mci_close()
        self._jpeg_frames = []

        if self._active_url is not None or self._state != "stopped":
            self._active_url = None
            self._active_title = ""
            self._state = "stopped"
            self._duration_sec = 0.0
            self._on_state(None, "stopped", "", 0.0, False)

    def cleanup_all(self) -> None:
        self.stop()
        self._cache.clear()
        if os.path.exists(self._base_dir):
            shutil.rmtree(self._base_dir, ignore_errors=True)

    def _kill_procs(self) -> None:
        for p in list(self._active_procs):
            try:
                p.kill()
            except Exception:
                pass
        self._active_procs.clear()

    def _mci_close(self) -> None:
        if sys.platform == "win32":
            _mci(f"stop {self.ALIAS}")
            _mci(f"close {self.ALIAS}")

    def _start_audio_on_ui(self, token: int, wav_path: str, known_dur: float) -> None:
        with self._lock:
            if self._token != token:
                return

        if sys.platform != "win32":
            self._state = "error"
            self._on_state(None, "error", "Playback requires Windows", 0.0, False)
            return

        self._mci_close()
        _mci(f'open "{wav_path}" type waveaudio alias {self.ALIAS}')
        _mci(f"set {self.ALIAS} time format milliseconds")
        length_str = _mci(f"status {self.ALIAS} length")
        try:
            dur_sec = max(known_dur, int(length_str) / 1000.0)
        except ValueError:
            dur_sec = known_dur or 180.0

        _mci(f"play {self.ALIAS} from 0")
        self._duration_sec = dur_sec
        self._state = "playing"
        self._on_state(self._active_url, "playing", self._active_title, dur_sec, self.has_video)

    def _worker(self, token: int, track: Track, cookies_browser: str) -> None:
        item_dir = tempfile.mkdtemp(dir=self._base_dir, prefix="trk_")
        try:
            def cancel_hook(d: dict) -> None:
                with self._lock:
                    if self._token != token:
                        raise RuntimeError("cancelled")

            opts = {
                **base_ydl_opts(cookies_browser),
                "format": "worst[height<=144][acodec!=none]/worst[height<=240][acodec!=none]/18/worstaudio/bestaudio",
                "noplaylist": True,
                "concurrent_fragment_downloads": 4,
                "outtmpl": os.path.join(item_dir, "src.%(ext)s"),
                "progress_hooks": [cancel_hook],
            }
            ff = ffmpeg_dir()
            if ff:
                opts["ffmpeg_location"] = ff

            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(track.url, download=True)

            with self._lock:
                if self._token != token:
                    return

            full_dur = float((info or {}).get("duration") or 180.0)
            files = [
                f for f in glob.glob(os.path.join(item_dir, "src.*"))
                if not f.endswith(".part") and not f.endswith(".ytdl")
            ]
            if not files or os.path.getsize(files[0]) < 1024:
                raise RuntimeError("Preview stream unavailable")

            src_file = files[0]
            wav_path = os.path.join(item_dir, "audio.wav")
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            # Extract clean WAV audio once download is 100% finished (avoids partial file errors)
            subprocess.run(
                [
                    ffmpeg_exe, "-y", "-loglevel", "error",
                    "-i", src_file,
                    "-vn", "-acodec", "pcm_s16le", "-ar", "22050", "-ac", "1",
                    wav_path,
                ],
                startupinfo=startupinfo,
                timeout=15,
                check=False,
            )

            with self._lock:
                if self._token != token:
                    return

            if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 1024:
                raise RuntimeError("Could not decode preview audio")

            # Decode lightweight 144p video frames if video stream exists
            frames_list: list[bytes] = []
            proc = subprocess.Popen(
                [
                    ffmpeg_exe, "-loglevel", "error",
                    "-i", src_file,
                    "-an",
                    "-vf", f"scale={self.VIDEO_W}:{self.VIDEO_H}:flags=fast_bilinear,fps={self.FPS}",
                    "-f", "rawvideo",
                    "-pix_fmt", "rgb24",
                    "pipe:1",
                ],
                stdout=subprocess.PIPE,
                startupinfo=startupinfo,
            )
            self._active_procs.append(proc)

            frame_size = self.VIDEO_W * self.VIDEO_H * 3
            try:
                assert proc.stdout is not None
                while True:
                    with self._lock:
                        if self._token != token:
                            return
                    chunk = proc.stdout.read(frame_size)
                    if len(chunk) < frame_size:
                        break
                    img = Image.frombytes("RGB", (self.VIDEO_W, self.VIDEO_H), chunk)
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=58)
                    frames_list.append(buf.getvalue())
            finally:
                try:
                    proc.kill()
                except Exception:
                    pass

            with self._lock:
                if self._token != token:
                    return
                self._jpeg_frames = frames_list
                if len(self._cache) >= 6:
                    oldest = next(iter(self._cache))
                    old_entry = self._cache.pop(oldest)
                    shutil.rmtree(os.path.dirname(old_entry["wav"]), ignore_errors=True)
                self._cache[track.url] = {"wav": wav_path, "frames": frames_list, "dur": full_dur}

            try:
                os.remove(src_file)
            except Exception:
                pass

            self._post(self._start_audio_on_ui, token, wav_path, full_dur)

        except Exception as exc:
            shutil.rmtree(item_dir, ignore_errors=True)
            with self._lock:
                if self._token != token:
                    return
            if "cancelled" not in str(exc).lower():
                self._post(self._handle_error_on_ui, token, str(exc)[:65])

    def _handle_error_on_ui(self, token: int, msg: str) -> None:
        with self._lock:
            if self._token != token:
                return
        self._active_url = None
        self._state = "stopped"
        self._on_state(None, "error", f"Preview failed: {msg}", 0.0, False)