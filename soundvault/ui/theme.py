from __future__ import annotations

import sys
from functools import lru_cache

import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#1E1E1E"
CARD = "#262626"
INPUT = "#2D2D2D"
HOVER = "#3A3A3C"
BORDER = "#38383A"
ACCENT = "#0A84FF"
ACCENT_HOVER = "#0066CC"
SUCCESS = "#30D158"
WARNING = "#FF9F0A"
ERROR = "#FF453A"
TEXT = "#F5F5F7"
TEXT_DIM = "#98989D"

FAMILY = {"win32": "Segoe UI", "darwin": "Helvetica Neue"}.get(sys.platform, "Noto Sans")


@lru_cache(maxsize=None)
def font(size: int = 13, bold: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(family=FAMILY, size=size, weight="bold" if bold else "normal")
