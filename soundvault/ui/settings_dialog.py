from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ..core.config import BROWSERS, Settings
from . import theme as T


class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, parent, settings: Settings, on_save: Callable[[int, str, bool], None]):
        super().__init__(parent)
        self._on_save = on_save
        self.title("Settings")
        self.geometry("440x360")
        self.resizable(False, False)
        self.configure(fg_color=T.BG)
        self.transient(parent)
        self.after(150, self._grab)

        body = ctk.CTkFrame(self, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        body.pack(fill="both", expand=True, padx=18, pady=18)

        self._label(body, "Parallel downloads")
        self.parallel = ctk.CTkSegmentedButton(body, values=["1", "2", "3", "4"], selected_color=T.ACCENT,
                                               selected_hover_color=T.ACCENT_HOVER)
        self.parallel.set(str(settings.max_parallel))
        self.parallel.pack(anchor="w", padx=16)

        self._label(body, "Browser cookies (fixes 'sign in to confirm you're not a bot')")
        self.browser = ctk.CTkOptionMenu(body, values=BROWSERS, width=160, fg_color=T.INPUT,
                                         button_color=T.HOVER, button_hover_color=T.ACCENT)
        self.browser.set(settings.cookies_browser if settings.cookies_browser in BROWSERS else "None")
        self.browser.pack(anchor="w", padx=16)

        self.embed = ctk.CTkSwitch(body, text="Embed cover art & tags in files", progress_color=T.ACCENT,
                                   font=T.font(12), text_color=T.TEXT)
        if settings.embed_metadata:
            self.embed.select()
        self.embed.pack(anchor="w", padx=16, pady=(20, 0))

        ctk.CTkButton(body, text="Save", height=36, fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                      font=T.font(13, True), command=self._save).pack(side="bottom", fill="x", padx=16, pady=16)

    def _label(self, parent, text: str) -> None:
        ctk.CTkLabel(parent, text=text, font=T.font(12, True), text_color=T.TEXT_DIM, anchor="w",
                     wraplength=380, justify="left").pack(fill="x", padx=16, pady=(18, 6))

    def _grab(self) -> None:
        try:
            self.grab_set()
            self.focus()
        except Exception:
            pass

    def _save(self) -> None:
        self._on_save(int(self.parallel.get()), self.browser.get(), bool(self.embed.get()))
        self.destroy()
