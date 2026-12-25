from __future__ import annotations

import re

import yt_dlp

from .environment import base_ydl_opts
from .models import Track
from .utils import fmt_duration

URL_RE = re.compile(r"^(https?://)?([\w-]+\.)?(youtube\.com|youtu\.be)/\S+$", re.IGNORECASE)


def is_youtube_url(text: str) -> bool:
    return bool(URL_RE.match(text.strip()))


def _to_track(entry: dict) -> Track | None:
    vid = entry.get("id")
    if not vid:
        return None
    return Track(
        id=vid,
        title=entry.get("title") or "Unknown title",
        channel=entry.get("uploader") or entry.get("channel") or "YouTube",
        duration=fmt_duration(entry.get("duration")),
        views=entry.get("view_count"),
        url=f"https://www.youtube.com/watch?v={vid}",
        # mqdefault is 16:9 without letterbox bars and small/fast.
        thumbnail=f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
    )


def search(query: str, limit: int = 8, cookies_browser: str = "None") -> list[Track]:
    query = query.strip()
    is_url = is_youtube_url(query)
    if is_url and not query.lower().startswith("http"):
        query = "https://" + query
    target = query if is_url else f"ytsearch{limit}:{query}"

    opts = {
        **base_ydl_opts(cookies_browser),
        "extract_flat": "in_playlist",
        "skip_download": True,
        "noplaylist": True,
        "playlistend": limit,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target, download=False)

    entries = (info or {}).get("entries") or ([info] if info else [])
    tracks = [t for t in map(_to_track, entries) if t]
    return tracks[:limit]
