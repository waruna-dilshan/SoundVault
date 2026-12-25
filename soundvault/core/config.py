from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

APP_DIR = Path.home() / ".soundvault"
CONFIG_FILE = APP_DIR / "settings.json"

MODES = ["MP3 Audio", "MP4 Video"]
AUDIO_QUALITIES = ["320 kbps", "192 kbps", "128 kbps"]
VIDEO_QUALITIES = ["Best", "1080p", "720p", "480p", "360p"]
BROWSERS = ["None", "Chrome", "Edge", "Firefox", "Brave", "Opera", "Safari"]


def qualities_for(mode: str) -> list[str]:
    return AUDIO_QUALITIES if mode == "MP3 Audio" else VIDEO_QUALITIES


@dataclass
class Settings:
    download_dir: str = str(Path.home() / "Downloads")
    mode: str = "MP3 Audio"
    quality: str = "320 kbps"
    max_parallel: int = 2
    cookies_browser: str = "None"
    embed_metadata: bool = True

    @classmethod
    def load(cls) -> "Settings":
        try:
            raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            known = {f.name for f in fields(cls)}
            s = cls(**{k: v for k, v in raw.items() if k in known})
        except Exception:
            s = cls()
        if s.mode not in MODES:
            s.mode = "MP3 Audio"
        if s.quality not in qualities_for(s.mode):
            s.quality = qualities_for(s.mode)[0]
        if not Path(s.download_dir).is_dir():
            s.download_dir = str(Path.home() / "Downloads")
        return s

    def save(self) -> None:
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            pass
