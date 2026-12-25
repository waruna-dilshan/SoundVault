# SoundVault

YouTube search + MP3/MP4 downloader (CustomTkinter + yt-dlp).

## Run
    pip install -r requirements.txt
    python main.py

## If downloads fail
1. Update yt-dlp (YouTube changes weekly):  `pip install -U "yt-dlp[default]"`
2. Install a JavaScript runtime - **Deno** (https://deno.com) or Node.js 20+.
   Recent YouTube needs one to solve its player challenges.
3. "Sign in to confirm you're not a bot" -> Settings -> Browser cookies.

## Layout
    main.py
    soundvault/
      core/   config, models, environment (ffmpeg/JS runtime), search, downloader, utils
      ui/     theme, images (thumbnail loader), widgets, settings_dialog, app
