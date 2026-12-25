from __future__ import annotations

import threading
from concurrent.futures import Future
from dataclasses import dataclass, field
from enum import Enum


class Status(str, Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    DONE = "done"
    ERROR = "error"
    CANCELLED = "cancelled"


ACTIVE_STATES = (Status.QUEUED, Status.DOWNLOADING, Status.PROCESSING)


@dataclass(frozen=True)
class Track:
    id: str
    title: str
    channel: str
    duration: str
    views: int | None
    url: str
    thumbnail: str | None


@dataclass(eq=False)
class DownloadJob:
    track: Track
    mode: str
    quality: str
    out_dir: str
    status: Status = Status.QUEUED
    progress: float = 0.0
    message: str = ""
    filepath: str | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    future: Future | None = None

    def __post_init__(self):
        self.message = f"Queued · {self.quality}"

    @property
    def active(self) -> bool:
        return self.status in ACTIVE_STATES

    def reset(self) -> None:
        self.status = Status.QUEUED
        self.progress = 0.0
        self.message = f"Queued · {self.quality}"
        self.filepath = None
        self.cancel_event = threading.Event()
        self.future = None
