from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from typing import Callable

import customtkinter as ctk
import requests
from PIL import Image, ImageOps


class ThumbnailLoader:
    """Downloads thumbnails off the UI thread and caches the resulting CTkImages."""

    def __init__(self, post: Callable, size: tuple[int, int] = (128, 72)):
        self._post = post
        self._size = size
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="thumb")
        self._cache: dict[str, ctk.CTkImage] = {}
        self._session = requests.Session()

    def load(self, url: str | None, callback: Callable[[ctk.CTkImage], None]) -> None:
        if not url:
            return
        if url in self._cache:
            callback(self._cache[url])
            return

        def work():
            try:
                res = self._session.get(url, timeout=6)
                res.raise_for_status()
                img = Image.open(BytesIO(res.content)).convert("RGB")
                img = ImageOps.fit(img, (self._size[0] * 2, self._size[1] * 2), Image.Resampling.LANCZOS)
            except Exception:
                return
            self._post(self._finish, url, img, callback)

        self._pool.submit(work)

    def _finish(self, url, pil_img, callback) -> None:
        if len(self._cache) > 120:
            self._cache.clear()
        ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=self._size)
        self._cache[url] = ctk_img
        callback(ctk_img)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
