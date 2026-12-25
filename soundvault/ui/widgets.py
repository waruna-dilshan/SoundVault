from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ..core.models import DownloadJob, Status, Track
from ..core.utils import fmt_views, truncate
from . import theme as T
from .images import ThumbnailLoader

STATUS_COLORS = {
    Status.QUEUED: T.TEXT_DIM,
    Status.DOWNLOADING: T.ACCENT,
    Status.PROCESSING: T.WARNING,
    Status.DONE: T.SUCCESS,
    Status.ERROR: T.ERROR,
    Status.CANCELLED: T.TEXT_DIM,
}


class ResultCard(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        track: Track,
        loader: ThumbnailLoader,
        on_download: Callable[[Track], None],
        on_preview: Callable[[Track], None],
    ):
        super().__init__(parent, fg_color=T.INPUT, corner_radius=10, border_width=1, border_color=T.BORDER)
        self.track = track
        self._on_download = on_download
        self._on_preview = on_preview
        self.grid_columnconfigure(1, weight=1)

        self.thumb = ctk.CTkLabel(
            self, text="♪", width=128, height=72, fg_color="#181818",
            corner_radius=8, text_color=T.TEXT_DIM, font=T.font(22)
        )
        self.thumb.grid(row=0, column=0, rowspan=2, padx=10, pady=10)

        ctk.CTkLabel(
            self, text=truncate(track.title, 48), anchor="w", font=T.font(13, True),
            text_color=T.TEXT
        ).grid(row=0, column=1, sticky="sw", pady=(12, 0))

        meta = "  ·  ".join(p for p in (truncate(track.channel, 24), track.duration, fmt_views(track.views)) if p)
        ctk.CTkLabel(
            self, text=meta, anchor="w", font=T.font(11),
            text_color=T.TEXT_DIM
        ).grid(row=1, column=1, sticky="nw", pady=(2, 12))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=0, column=2, rowspan=2, padx=12)

        self.preview_btn = ctk.CTkButton(
            actions, text="▶  Preview", width=96, height=34, corner_radius=8,
            fg_color=T.HOVER, hover_color="#3A3A3D", border_width=1, border_color=T.BORDER,
            text_color=T.TEXT, font=T.font(12, True),
            command=lambda: self._on_preview(self.track),
        )
        self.preview_btn.pack(side="left", padx=(0, 6))

        self.btn = ctk.CTkButton(
            actions, text="⬇  Download", width=112, height=34, corner_radius=8,
            fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER, font=T.font(12, True),
            command=self._clicked,
        )
        self.btn.pack(side="left")

        loader.load(track.thumbnail, self._set_thumb)

    def set_preview_state(self, state: str) -> None:
        """Update preview button visuals ('idle' | 'loading' | 'playing')."""
        if not self.winfo_exists():
            return
        if state == "loading":
            self.preview_btn.configure(text="⏳  Wait…", fg_color=T.WARNING, text_color="#000000")
        elif state == "playing":
            self.preview_btn.configure(text="■  Stop", fg_color=T.ERROR, text_color="#FFFFFF")
        else:
            self.preview_btn.configure(text="▶  Preview", fg_color=T.HOVER, text_color=T.TEXT)

    def _set_thumb(self, img) -> None:
        if self.thumb.winfo_exists():
            self.thumb.configure(image=img, text="")

    def _clicked(self) -> None:
        self._on_download(self.track)
        self.btn.configure(text="✓  Added", state="disabled", fg_color=T.HOVER)
        self.after(1200, self._restore)

    def _restore(self) -> None:
        if self.winfo_exists():
            self.btn.configure(text="⬇  Download", state="normal", fg_color=T.ACCENT)


class JobRow(ctk.CTkFrame):
    def __init__(self, parent, job: DownloadJob, on_cancel, on_retry, on_reveal):
        super().__init__(parent, fg_color=T.INPUT, corner_radius=10, border_width=1, border_color=T.BORDER)
        self.job = job
        self._cbs = (on_cancel, on_retry, on_reveal)
        self._status: Status | None = None

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))
        icon = "♫" if job.mode == "MP3 Audio" else "▶"
        ctk.CTkLabel(
            top, text=f"{icon}  {truncate(job.track.title, 34)}", anchor="w",
            font=T.font(12, True), text_color=T.TEXT
        ).pack(side="left")
        self.action = ctk.CTkButton(top, text="Cancel", width=64, height=26, corner_radius=6, font=T.font(11, True))
        self.action.pack(side="right")

        self.bar = ctk.CTkProgressBar(self, height=6, fg_color=T.BG, progress_color=T.ACCENT)
        self.bar.pack(fill="x", padx=12, pady=(2, 4))
        self.bar.set(0)

        self.status = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", wraplength=290,
            font=T.font(11), text_color=T.TEXT_DIM
        )
        self.status.pack(fill="x", padx=12, pady=(0, 10))
        self.refresh()

    def refresh(self) -> None:
        j = self.job
        color = STATUS_COLORS[j.status]
        self.bar.set(max(0.0, min(1.0, j.progress)))
        self.status.configure(text=j.message, text_color=color)
        if j.status != self._status:
            self._status = j.status
            self.bar.configure(progress_color=color)
            self._configure_action()

    def _configure_action(self) -> None:
        on_cancel, on_retry, on_reveal = self._cbs
        j = self.job
        if j.active:
            self.action.configure(
                text="Cancel", fg_color=T.HOVER, hover_color=T.ERROR,
                text_color=T.TEXT, command=lambda: on_cancel(j)
            )
        elif j.status == Status.DONE:
            self.action.configure(
                text="Show", fg_color=T.SUCCESS, hover_color="#28B84C",
                text_color="#000000", command=lambda: on_reveal(j)
            )
        else:
            self.action.configure(
                text="Retry", fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                text_color=T.TEXT, command=lambda: on_retry(j)
            )