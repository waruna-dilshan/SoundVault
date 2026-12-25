# SoundVault

<div align="center">

**YouTube Search, Preview & MP3/MP4 Downloader**

*Developed by **Lyra Intelligence***

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-CustomTkinter-1F6AA5?style=for-the-badge)](https://github.com/TomSchimansky/CustomTkinter)
[![yt-dlp](https://img.shields.io/badge/Engine-yt--dlp-red?style=for-the-badge)](https://github.com/yt-dlp/yt-dlp)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![Release](https://img.shields.io/badge/Release-Download%20EXE-10B981?style=for-the-badge&logo=github&logoColor=white)](https://github.com/waruna-dilshan/SoundVault/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

</div>

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Project Structure](#project-structure)
- [Installation](#installation)
  - [Option 1: Download the Release (Recommended)](#option-1-download-the-release-recommended)
  - [Option 2: Run from Source](#option-2-run-from-source)
- [Usage Guide](#usage-guide)
- [Download Quality Options](#download-quality-options)
- [Settings Reference](#settings-reference)
- [Building the Executable (Developer)](#building-the-executable-developer)
- [Troubleshooting](#troubleshooting)
- [Notes & Limitations](#notes--limitations)
- [License](#license)

---

## Overview

**SoundVault** is a desktop YouTube search, preview, and media downloader built with **Python**, **CustomTkinter**, and **yt-dlp**. It lets you search YouTube, preview tracks before downloading (with lightweight video frames and a seekable audio bar), and download MP3 audio or MP4 video with cover art and metadata tags.

It is designed for everyday use — fast searches, live download progress, parallel jobs, and a clean dark-mode interface — while staying completely local on your PC.

---

## Key Features

### 🎵 MP3 Audio & MP4 Video Downloads

- **Audio:** `320 kbps`, `192 kbps`, `128 kbps` MP3 extraction.
- **Video:** `Best`, `1080p`, `720p`, `480p`, `360p` MP4 merging.
- Optional automatic **cover art & metadata tag embedding** (automatically retries without post-processing if tagging fails, so a download is never lost just because tagging had an issue).

### ▶️ Built-in Stream Preview (`preview.py`)

- Low-data (`144p` / `240p`) non-blocking preview player.
- Seekable audio playback via Windows MCI, with synchronized JPEG frame preview.
- Caches recent previews locally and cleans up temporary files on exit.

### ⚡ Parallel Download Manager (`downloader.py`)

- Configurable concurrent downloads (**1 to 4 parallel jobs**).
- Live progress percentage, download speed, ETA, and **per-job cancel** support.
- Human-readable error messages for common YouTube, network, and FFmpeg issues.

### ⚙️ Customizable Settings (`settings_dialog.py`)

- Persistent settings saved to `~/.soundvault/settings.json`.
- Download folder, mode (audio/video), quality, parallel limit, metadata toggle.
- **Browser cookies support** for `Chrome`, `Edge`, `Firefox`, `Brave`, `Opera`, and `Safari` — helps with age-restricted or bot-check videos.

### 🧰 Auto Environment Detection

- Bundled `imageio-ffmpeg` fallback for systems without a system-wide FFmpeg install.
- Automatic FFmpeg and JavaScript runtime detection so downloads work out of the box.

---

## Project Structure

```text
SoundVault/
├── main.py                      # Entry point
├── requirements.txt             # Python dependencies
├── logo.ico                     # Application icon (used by the .exe build)
└── soundvault/
    ├── core/
    │   ├── config.py            # Settings dataclass & persistence (~/.soundvault/settings.json)
    │   ├── downloader.py        # Thread-pool download manager & yt-dlp integration
    │   ├── environment.py       # FFmpeg & JS runtime configuration
    │   ├── models.py            # Track & DownloadJob models
    │   ├── preview.py           # Non-blocking audio/video preview player (Windows MCI)
    │   ├── search.py            # YouTube search wrapper
    │   └── utils.py             # Duration & file size formatters
    └── ui/
        ├── app.py               # Main CustomTkinter application window
        ├── images.py            # Thumbnail loader
        ├── settings_dialog.py   # Settings popup dialog
        ├── theme.py             # Color palette & fonts
        └── widgets.py           # Reusable UI components
```

---

## Installation

### Option 1: Download the Release (Recommended)

The easiest way to use **SoundVault** is to download the prebuilt Windows executable — no Python installation or command line required.

1. Go to the [**Releases**](https://github.com/waruna-dilshan/SoundVault/releases/latest) page.
2. Download the latest `SoundVault.exe` (or the release ZIP, if provided).
3. Run the executable directly.

> ✅ **Recommended for most users.** The release build already bundles the dependencies and the application icon, so it runs out of the box.

### Option 2: Run from Source

If you prefer to run from source or want to modify the code:

```bash
git clone https://github.com/waruna-dilshan/SoundVault.git
cd SoundVault
pip install -r requirements.txt
python main.py
```

> **Requirement:** Windows 10 or later. The preview player uses the Windows MCI audio interface, so SoundVault is designed primarily for Windows.

### Dependencies

| Package | Purpose |
|---|---|
| `customtkinter` | Modern dark-mode desktop UI |
| `yt-dlp` | YouTube search and stream extraction |
| `imageio-ffmpeg` | Bundled FFmpeg fallback for audio/video merging |
| `pillow` | Thumbnail and cover art handling |

---

## Usage Guide

1. **Search** — Open SoundVault and type a song, artist, or video name into the search box.
2. **Preview** — Click a result to load a lightweight preview. You can seek through the audio and see synchronized video frames without downloading the full file.
3. **Download** — Choose **MP3** or **MP4** and pick a quality. The job appears in the download manager with live progress.
4. **Monitor** — Watch the progress bar, speed, and ETA. You can cancel any individual job at any time.
5. **Find the file** — Completed downloads land in your configured download folder (default is your system Downloads folder).

> 💡 **Tip:** If you plan to download many tracks at once, raise the **parallel downloads** limit in Settings (up to 4). Keep it lower on slow connections.

---

## Download Quality Options

### Audio (MP3)

| Quality | Typical Use |
|---|---|
| `320 kbps` | Highest quality — best for music libraries and archiving |
| `192 kbps` | Balanced quality and file size |
| `128 kbps` | Smallest files — good for quick listening |

### Video (MP4)

| Quality | Typical Use |
|---|---|
| `Best` | Highest available resolution and bitrate |
| `1080p` | Full HD — good for large displays |
| `720p` | HD — good balance for most laptops |
| `480p` | SD — small files, older devices |
| `360p` | Lowest — quick previews or very small storage |

> **Note:** If a requested quality is not available for a video, SoundVault automatically falls back to the closest available quality.

---

## Settings Reference

All settings are stored in `~/.soundvault/settings.json` and persist between sessions.

| Setting | Description | Default |
|---|---|---|
| **Download folder** | Where completed files are saved | System Downloads folder |
| **Mode** | Audio (MP3) or Video (MP4) | Audio |
| **Quality** | Audio bitrate or video resolution | 192 kbps / 720p |
| **Parallel downloads** | Number of simultaneous jobs (1–4) | 2 |
| **Embed cover art & metadata** | Adds thumbnail and title/artist tags to the file | Enabled |
| **Browser cookies** | Pulls cookies from Chrome, Edge, Firefox, Brave, Opera, or Safari | Disabled |

> **When to use browser cookies:** If YouTube shows *"Sign in to confirm you're not a bot"* or the video is age-restricted, open Settings and select the browser you are signed into YouTube with.

---

## Building the Executable (Developer)

To build your own `SoundVault.exe` with the application icon embedded:

1. Place `logo.ico` in the project root.
2. Install PyInstaller:
   ```bash
   pip install pyinstaller
   ```
3. Run the build command from the project root:
   ```powershell
   pyinstaller --noconfirm --onefile --windowed --name "SoundVault" --icon="logo.ico" --add-data "logo.ico;." main.py
   ```
4. The executable is created at:
   ```text
   dist/SoundVault.exe
   ```

> ✅ **Tip:** The output `.exe` is generated in the `dist/` folder. You can copy it anywhere and run it as a standalone app.

### Before Pushing to GitHub

Make sure your `.gitignore` includes:

```text
build/
dist/
__pycache__/
*.spec
*.exe
```

This keeps build artifacts out of the repository while still allowing you to upload the `.exe` to a **GitHub Release**.

---

## Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| Downloads fail or YouTube blocks streams | YouTube changes its stream URLs frequently. | Update `yt-dlp`: `pip install -U "yt-dlp[default]"` |
| "Signature" or "player challenge" errors | YouTube requires a JavaScript runtime for some videos. | Install **Deno** (recommended) or **Node.js 20+** on your PC. |
| "Sign in to confirm you're not a bot" | YouTube wants a signed-in session. | Open **Settings** in SoundVault and select your browser under **Browser cookies**. |
| Audio or video will not merge | FFmpeg is missing or not detected. | The app bundles `imageio-ffmpeg` as a fallback. If issues persist, install FFmpeg system-wide and restart the app. |
| Preview does not play | Windows MCI audio is unavailable or busy. | Close other media apps and try again. Preview is best-effort and never blocks downloading. |
| Download finishes but no cover art | The video had no usable thumbnail, or tagging was skipped. | SoundVault automatically retries the download without tagging, so the file is still usable. |
| App will not launch from the `.exe` | Antivirus or SmartScreen blocked the file. | Choose **More info → Run anyway**, or build from source. |

---

## Notes & Limitations

- **Windows-focused** — the preview player uses Windows MCI. Downloads work on other platforms, but the preview experience is optimized for Windows.
- **Personal use** — download only content you have the right to download. Respect YouTube's Terms of Service and copyright.
- **No accounts or sign-in** — SoundVault does not store YouTube credentials. Browser cookies are read locally and never uploaded anywhere.
- **Local-only** — all processing happens on your machine. No telemetry, no external servers.
- **Quality depends on source** — the selected quality can only be as good as what YouTube provides for that video.

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<div align="center">

**SoundVault** — Search, preview, and download from YouTube.

Developed by **Lyra Intelligence**

⭐ If SoundVault helped you, consider giving the repo a star!

</div>
