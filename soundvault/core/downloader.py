from __future__ import annotations

import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

import yt_dlp

from .environment import base_ydl_opts, ffmpeg_dir
from .models import DownloadJob, Status
from .utils import fmt_duration, fmt_size

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
PP_LABELS = {
    "FFmpegExtractAudio": "Converting to MP3…",
    "Merger": "Merging video & audio…",
    "FFmpegMerger": "Merging video & audio…",
    "FFmpegThumbnailsConvertor": "Preparing cover art…",
    "FFmpegMetadata": "Writing tags…",
    "EmbedThumbnail": "Embedding cover art…",
}


class DownloadCancelled(Exception):
    pass


def friendly_error(exc: BaseException) -> str:
    msg = ANSI_RE.sub("", str(exc)).replace("ERROR:", "").strip()
    low = msg.lower()
    if "sign in" in low or "not a bot" in low or "cookies" in low:
        return "YouTube wants a sign-in. Set 'Browser cookies' in Settings."
    if "format is not available" in low or "challenge" in low or "http error 403" in low or "nsig" in low:
        return "YouTube blocked the stream. Update yt-dlp and install Deno or Node.js (see README)."
    if "ffmpeg" in low or "ffprobe" in low:
        return "FFmpeg problem: " + msg[:100]
    if any(k in low for k in ("getaddrinfo", "timed out", "urlopen", "connection", "unable to download webpage")):
        return "Network error. Check your internet connection."
    if "private" in low or "unavailable" in low:
        return "This video is unavailable or private."
    return msg.splitlines()[0][:130] if msg else "Unknown error"


class DownloadManager:
    """Runs download jobs on a small thread pool and reports state changes via callback."""

    def __init__(self, on_update: Callable[[DownloadJob], None], max_parallel: int = 2,
                 cookies_browser: str = "None", embed_metadata: bool = True):
        self._on_update = on_update
        self._max_parallel = max_parallel
        self.cookies_browser = cookies_browser
        self.embed_metadata = embed_metadata
        self._executor = ThreadPoolExecutor(max_workers=max_parallel, thread_name_prefix="dl")

    # ---- public API ----
    def configure(self, max_parallel: int, cookies_browser: str, embed_metadata: bool) -> None:
        self.cookies_browser = cookies_browser
        self.embed_metadata = embed_metadata
        if max_parallel != self._max_parallel:
            old, self._max_parallel = self._executor, max_parallel
            self._executor = ThreadPoolExecutor(max_workers=max_parallel, thread_name_prefix="dl")
            old.shutdown(wait=False)

    def submit(self, job: DownloadJob) -> None:
        job.future = self._executor.submit(self._run, job)
        self._on_update(job)

    def cancel(self, job: DownloadJob) -> None:
        if not job.active:
            return
        job.cancel_event.set()
        if job.future and job.future.cancel():  # still waiting in the queue
            self._set(job, Status.CANCELLED, job.progress, "Cancelled")
        else:
            job.message = "Cancelling…"
            self._on_update(job)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    # ---- internals ----
    def _set(self, job: DownloadJob, status: Status, progress: float, message: str) -> None:
        job.status, job.progress, job.message = status, progress, message
        self._on_update(job)

    def _run(self, job: DownloadJob) -> None:
        cancel = job.cancel_event
        if cancel.is_set():
            return self._set(job, Status.CANCELLED, job.progress, "Cancelled")
        self._set(job, Status.DOWNLOADING, 0.0, "Starting…")
        try:
            try:
                path = self._download(job, cancel, extras=self.embed_metadata)
            except Exception as exc:
                # Cover-art / tagging is optional: retry once without it.
                if cancel.is_set() or not (self.embed_metadata and "postprocessing" in str(exc).lower()):
                    raise
                path = self._download(job, cancel, extras=False)
            job.filepath = path
            self._set(job, Status.DONE, 1.0, f"Saved · {Path(path).name}")
        except Exception as exc:
            if cancel.is_set():
                self._set(job, Status.CANCELLED, job.progress, "Cancelled")
            else:
                self._set(job, Status.ERROR, job.progress, friendly_error(exc))

    def _build_opts(self, job: DownloadJob, cancel: threading.Event, extras: bool) -> dict:
        is_audio = job.mode == "MP3 Audio"
        streams = 1 if is_audio else 2
        state = {"finished": 0, "last": 0.0}

        def hook(d: dict) -> None:
            if cancel.is_set():
                raise DownloadCancelled()
            if d["status"] == "downloading":
                now = time.monotonic()
                if now - state["last"] < 0.12:
                    return
                state["last"] = now
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                frac = min(d.get("downloaded_bytes", 0) / total, 1.0) if total else 0.0
                overall = (state["finished"] + frac) / streams * 0.92
                parts = [f"{frac * 100:.0f}%"]
                if d.get("speed"):
                    parts.append(f"{fmt_size(d['speed'])}/s")
                if d.get("eta") is not None:
                    parts.append(f"ETA {fmt_duration(d['eta']) if d['eta'] else '0:00'}")
                self._set(job, Status.DOWNLOADING, max(job.progress, overall), " · ".join(parts))
            elif d["status"] == "finished":
                state["finished"] = min(state["finished"] + 1, streams)

        def pp_hook(d: dict) -> None:
            if d["status"] == "started":
                label = PP_LABELS.get(d.get("postprocessor", ""), "Processing…")
                self._set(job, Status.PROCESSING, max(job.progress, 0.95), label)

        opts = {
            **base_ydl_opts(self.cookies_browser),
            "outtmpl": str(Path(job.out_dir) / "%(title).120s.%(ext)s"),
            "noplaylist": True,
            "windowsfilenames": True,
            "fragment_retries": 5,
            "concurrent_fragment_downloads": 4,
            "progress_hooks": [hook],
            "postprocessor_hooks": [pp_hook],
        }
        ff = ffmpeg_dir()
        if ff:
            opts["ffmpeg_location"] = ff

        if is_audio:
            opts["format"] = "bestaudio/best"
            pps = []
            if extras:
                opts["writethumbnail"] = True
                pps.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
            pps.append({"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                        "preferredquality": job.quality.split()[0]})
            if extras:
                pps += [{"key": "FFmpegMetadata", "add_metadata": True}, {"key": "EmbedThumbnail"}]
            opts["postprocessors"] = pps
        else:
            if job.quality == "Best":
                opts["format"] = "bv*+ba/b"
            else:
                h = job.quality.rstrip("p")
                opts["format"] = (f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/"
                                  f"bv*[height<={h}]+ba/b[height<={h}]/b")
            opts["merge_output_format"] = "mp4"
            if extras:
                opts["postprocessors"] = [{"key": "FFmpegMetadata", "add_metadata": True}]
        return opts

    def _download(self, job: DownloadJob, cancel: threading.Event, extras: bool) -> str:
        Path(job.out_dir).mkdir(parents=True, exist_ok=True)
        with yt_dlp.YoutubeDL(self._build_opts(job, cancel, extras)) as ydl:
            info = ydl.extract_info(job.track.url, download=True)
            if not info:
                raise RuntimeError("No data returned for this video")
            done = info.get("requested_downloads") or []
            if done and done[0].get("filepath"):
                return done[0]["filepath"]
            ext = ".mp3" if job.mode == "MP3 Audio" else ".mp4"
            return str(Path(ydl.prepare_filename(info)).with_suffix(ext))
