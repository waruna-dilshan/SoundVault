from __future__ import annotations

import os
import queue
import threading
import traceback
from tkinter import filedialog

import customtkinter as ctk

from ..core.config import MODES, Settings, qualities_for
from ..core.downloader import DownloadManager, friendly_error
from ..core.environment import reveal_in_folder
from ..core.models import DownloadJob, Track
from ..core.preview import PreviewPlayer
from ..core.search import search
from ..core.utils import fmt_duration, truncate
from . import theme as T
from .images import ThumbnailLoader
from .settings_dialog import SettingsDialog
from .widgets import JobRow, ResultCard


class SoundVaultApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.settings = Settings.load()
        self._ui_queue: queue.SimpleQueue = queue.SimpleQueue()
        self.loader = ThumbnailLoader(self.post)
        self.preview = PreviewPlayer(
            post_ui=self.post,
            on_state_change=self._on_preview_state,
        )
        self.manager = DownloadManager(
            on_update=lambda job: self.post(self._refresh_job, job),
            max_parallel=self.settings.max_parallel,
            cookies_browser=self.settings.cookies_browser,
            embed_metadata=self.settings.embed_metadata,
        )
        self.rows: dict[int, JobRow] = {}
        self.result_cards: dict[str, ResultCard] = {}
        self._search_token = 0
        self._searching = False
        self._status_token = 0
        self._is_seeking = False
        self._last_frame_idx = -1
        self._current_ctk_frame = None

        self.title("SoundVault")
        self.geometry("1080x740")
        self.minsize(940, 640)
        self.configure(fg_color=T.BG)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_search()
        self._build_body()
        self._build_dock()
        self._show_message("Paste a YouTube link or type a song name\nthen press Enter.")
        self._update_queue_empty()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(40, self._pump)
        self.after(65, self._tick_player)
        self.after(200, self.query_entry.focus_set)

    # ------------------------------------------------------------ thread bridge
    def post(self, fn, *args) -> None:
        """Thread-safe: run fn(*args) on the UI thread."""
        self._ui_queue.put((fn, args))

    def _pump(self) -> None:
        for _ in range(200):
            try:
                fn, args = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args)
            except Exception:
                traceback.print_exc()
        self.after(40, self._pump)

    # ------------------------------------------------------------ UI building
    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 10))
        ctk.CTkLabel(header, text="SoundVault", font=T.font(24, True), text_color=T.TEXT).pack(side="left")
        ctk.CTkLabel(header, text="   YouTube → MP3 / MP4", font=T.font(13),
                     text_color=T.TEXT_DIM).pack(side="left", pady=(6, 0))
        ctk.CTkButton(header, text="⚙  Settings", width=110, height=32, fg_color="transparent",
                      border_width=1, border_color=T.BORDER, hover_color=T.HOVER, font=T.font(12),
                      command=self._open_settings).pack(side="right")

    def _build_search(self) -> None:
        card = ctk.CTkFrame(self, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        card.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.query_entry = ctk.CTkEntry(
            card, height=44, fg_color=T.INPUT, border_color=T.BORDER, text_color=T.TEXT, font=T.font(13),
            placeholder_text="Paste a YouTube link, or type a song name / lyrics line you remember…")
        self.query_entry.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=12)
        self.query_entry.bind("<Return>", lambda _e: self.on_search())
        self.search_btn = ctk.CTkButton(card, text="Search", width=120, height=44, corner_radius=8,
                                       fg_color=T.ACCENT, hover_color=T.ACCENT_HOVER,
                                       font=T.font(13, True), command=self.on_search)
        self.search_btn.pack(side="right", padx=(0, 12), pady=12)

    def _build_body(self) -> None:
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 12))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=3, uniform="panes")
        body.grid_columnconfigure(1, weight=2, uniform="panes")

        # Left Pane: Search Results
        left_card = ctk.CTkFrame(body, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        l_head = ctk.CTkFrame(left_card, fg_color="transparent")
        l_head.pack(fill="x", padx=14, pady=(10, 2))
        ctk.CTkLabel(l_head, text="RESULTS", font=T.font(11, True), text_color=T.TEXT_DIM).pack(side="left")
        self.results_frame = ctk.CTkScrollableFrame(left_card, fg_color="transparent")
        self.results_frame.pack(fill="both", expand=True, padx=4, pady=(0, 6))

        # Right Pane: Mini Video Preview Box (auto-shows during video preview) + Downloads Queue
        right_col = ctk.CTkFrame(body, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        self.video_card = ctk.CTkFrame(
            right_col, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER
        )
        v_head = ctk.CTkFrame(self.video_card, fg_color="transparent")
        v_head.pack(fill="x", padx=12, pady=(8, 4))
        ctk.CTkLabel(v_head, text="VIDEO PREVIEW", font=T.font(10, True), text_color=T.ACCENT).pack(side="left")
        ctk.CTkButton(
            v_head, text="✕", width=24, height=20, fg_color="transparent",
            hover_color=T.HOVER, text_color=T.TEXT_DIM, font=T.font(11, True),
            command=self.preview.stop,
        ).pack(side="right")

        self.video_screen = ctk.CTkLabel(
            self.video_card, text="", width=320, height=180,
            fg_color="#111111", corner_radius=8
        )
        self.video_screen.pack(padx=12, pady=(0, 10))

        dl_card = ctk.CTkFrame(right_col, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        dl_card.grid(row=1, column=0, sticky="nsew")
        head = ctk.CTkFrame(dl_card, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 2))
        ctk.CTkLabel(head, text="DOWNLOADS", font=T.font(11, True), text_color=T.TEXT_DIM).pack(side="left")
        ctk.CTkButton(head, text="Clear finished", width=100, height=22, fg_color="transparent",
                      hover_color=T.HOVER, text_color=T.ACCENT, font=T.font(11, True),
                      command=self._clear_finished).pack(side="right")
        self.queue_frame = ctk.CTkScrollableFrame(dl_card, fg_color="transparent")
        self.queue_frame.pack(fill="both", expand=True, padx=4, pady=(0, 6))
        self.queue_empty = ctk.CTkLabel(self.queue_frame, text="No downloads yet.\nPress  ⬇ Download  on a result.",
                                        font=T.font(12), text_color=T.TEXT_DIM, justify="center")

    def _build_dock(self) -> None:
        dock = ctk.CTkFrame(self, fg_color=T.CARD, corner_radius=12, border_width=1, border_color=T.BORDER)
        dock.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 20))

        # --- Interactive Preview Player Toolbar ---
        player_bar = ctk.CTkFrame(dock, fg_color=T.INPUT, corner_radius=8)
        player_bar.pack(fill="x", padx=16, pady=(12, 8))

        self.play_pause_btn = ctk.CTkButton(
            player_bar, text="▶", width=34, height=28, corner_radius=6,
            fg_color=T.HOVER, hover_color=T.ACCENT, font=T.font(12, True),
            state="disabled", command=self.preview.toggle_play_pause,
        )
        self.play_pause_btn.pack(side="left", padx=(8, 4), pady=6)

        self.stop_btn = ctk.CTkButton(
            player_bar, text="■", width=32, height=28, corner_radius=6,
            fg_color=T.HOVER, hover_color=T.ERROR, font=T.font(11, True),
            state="disabled", command=self.preview.stop,
        )
        self.stop_btn.pack(side="left", padx=(0, 10), pady=6)

        self.player_title = ctk.CTkLabel(
            player_bar, text="Preview Player: Click ▶ Preview on any track",
            width=230, anchor="w", font=T.font(11, True), text_color=T.TEXT_DIM,
        )
        self.player_title.pack(side="left", padx=(0, 8))

        self.elapsed_lbl = ctk.CTkLabel(
            player_bar, text="0:00", width=38, anchor="e",
            font=T.font(11), text_color=T.TEXT_DIM,
        )
        self.elapsed_lbl.pack(side="left", padx=(4, 6))

        self.seek_slider = ctk.CTkSlider(
            player_bar, from_=0, to=100, height=16,
            progress_color=T.ACCENT, button_color=T.TEXT, button_hover_color=T.ACCENT,
            state="disabled", command=self._on_seek_drag,
        )
        self.seek_slider.set(0)
        self.seek_slider.pack(side="left", fill="x", expand=True, padx=4)
        self.seek_slider.bind("<ButtonPress-1>", self._on_seek_start)
        self.seek_slider.bind("<ButtonRelease-1>", self._on_seek_release)

        self.total_lbl = ctk.CTkLabel(
            player_bar, text="0:00", width=38, anchor="w",
            font=T.font(11), text_color=T.TEXT_DIM,
        )
        self.total_lbl.pack(side="right", padx=(6, 10))

        # --- Format, Quality & Folder Controls ---
        row = ctk.CTkFrame(dock, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(2, 6))

        self.mode_var = ctk.StringVar(value=self.settings.mode)
        ctk.CTkSegmentedButton(row, values=MODES, variable=self.mode_var, command=self._on_mode_change,
                               height=34, selected_color=T.ACCENT,
                               selected_hover_color=T.ACCENT_HOVER).pack(side="left", padx=(0, 12))

        self.quality_var = ctk.StringVar(value=self.settings.quality)
        self.quality_menu = ctk.CTkOptionMenu(row, values=qualities_for(self.settings.mode),
                                              variable=self.quality_var, width=130, height=34,
                                              fg_color=T.INPUT, button_color=T.HOVER, button_hover_color=T.ACCENT,
                                              command=lambda _v: self._persist())
        self.quality_menu.pack(side="left", padx=(0, 12))

        self.folder_btn = ctk.CTkButton(row, text=self._folder_text(), width=190, height=34,
                                        fg_color=T.INPUT, hover_color=T.HOVER, border_width=1,
                                        border_color=T.BORDER, command=self._choose_folder)
        self.folder_btn.pack(side="left")

        ctk.CTkButton(row, text="Open folder", width=100, height=34, fg_color="transparent",
                      hover_color=T.HOVER, text_color=T.ACCENT, font=T.font(12, True),
                      command=lambda: reveal_in_folder(None, self.settings.download_dir)).pack(side="right")

        self.status_label = ctk.CTkLabel(dock, text="Ready", anchor="w", font=T.font(12), text_color=T.TEXT_DIM)
        self.status_label.pack(fill="x", padx=18, pady=(0, 10))

    # ------------------------------------------------------------ helpers
    def _folder_text(self) -> str:
        name = os.path.basename(self.settings.download_dir.rstrip("/\\")) or self.settings.download_dir
        return f"📁  {truncate(name, 20)}"

    def set_status(self, text: str, color: str = T.TEXT_DIM, ttl: int = 5000) -> None:
        self._status_token += 1
        token = self._status_token
        self.status_label.configure(text=text, text_color=color)
        if ttl:
            self.after(ttl, lambda: token == self._status_token and
                       self.status_label.configure(text="Ready", text_color=T.TEXT_DIM))

    def _persist(self) -> None:
        self.settings.mode = self.mode_var.get()
        self.settings.quality = self.quality_var.get()
        self.settings.save()

    def _on_mode_change(self, mode: str) -> None:
        values = qualities_for(mode)
        self.quality_menu.configure(values=values)
        self.quality_var.set(values[0])
        self._persist()

    def _choose_folder(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.settings.download_dir)
        if chosen:
            self.settings.download_dir = chosen
            self.folder_btn.configure(text=self._folder_text())
            self._persist()

    def _open_settings(self) -> None:
        SettingsDialog(self, self.settings, self._apply_settings)

    def _apply_settings(self, parallel: int, browser: str, embed: bool) -> None:
        self.settings.max_parallel, self.settings.cookies_browser = parallel, browser
        self.settings.embed_metadata = embed
        self.settings.save()
        self.manager.configure(parallel, browser, embed)
        self.set_status("Settings saved", T.SUCCESS)

    # ------------------------------------------------------------ preview player & seek
    def toggle_preview(self, track: Track) -> None:
        self.preview.toggle_track(track, self.settings.cookies_browser)

    def _render_video_frame(self, pos_sec: float) -> None:
        if not self.preview.has_video:
            return
        idx = int(pos_sec * self.preview.FPS)
        if idx == self._last_frame_idx:
            return
        pil_frame = self.preview.get_frame_at(pos_sec)
        if pil_frame is not None:
            self._last_frame_idx = idx
            ctk_img = ctk.CTkImage(
                light_image=pil_frame,
                dark_image=pil_frame,
                size=(self.preview.VIDEO_W, self.preview.VIDEO_H),
            )
            self._current_ctk_frame = ctk_img  # Keep reference so Tkinter doesn't GC
            self.video_screen.configure(image=ctk_img, text="")

    def _on_seek_start(self, _event) -> None:
        if self.preview.state in ("playing", "paused"):
            self._is_seeking = True

    def _on_seek_drag(self, val: float) -> None:
        if self.preview.state in ("playing", "paused"):
            self.elapsed_lbl.configure(text=fmt_duration(int(val)))
            self._render_video_frame(float(val))

    def _on_seek_release(self, _event) -> None:
        if self._is_seeking:
            self._is_seeking = False
            target = float(self.seek_slider.get())
            self.preview.seek(target)
            self._render_video_frame(target)

    def _tick_player(self) -> None:
        if self.preview.state == "playing" and not self._is_seeking:
            pos = self.preview.get_position_sec()
            self.seek_slider.set(pos)
            self.elapsed_lbl.configure(text=fmt_duration(int(pos)))
            self._render_video_frame(pos)
        self.after(65, self._tick_player)

    def _on_preview_state(
        self, active_url: str | None, state: str, title: str, duration_sec: float, has_video: bool
    ) -> None:
        for url, card in self.result_cards.items():
            if url == active_url and state in ("loading", "playing", "paused"):
                card.set_preview_state("playing" if state in ("playing", "paused") else "loading")
            else:
                card.set_preview_state("idle")

        if state == "loading":
            self._last_frame_idx = -1
            self.video_card.grid_forget()
            self.play_pause_btn.configure(text="▶", state="disabled")
            self.stop_btn.configure(state="normal")
            self.seek_slider.configure(state="disabled")
            self.seek_slider.set(0)
            self.elapsed_lbl.configure(text="0:00")
            self.total_lbl.configure(text="0:00")
            self.player_title.configure(text=f"⏳ Loading: {truncate(title, 32)}", text_color=T.WARNING)

        elif state in ("playing", "paused"):
            if has_video:
                self.video_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
                self._render_video_frame(self.preview.get_position_sec())
            else:
                self.video_card.grid_forget()

            self.play_pause_btn.configure(text="⏸" if state == "playing" else "▶", state="normal")
            self.stop_btn.configure(state="normal")
            self.seek_slider.configure(state="normal", from_=0, to=max(1.0, duration_sec))
            self.total_lbl.configure(text=fmt_duration(int(duration_sec)))
            self.player_title.configure(text=f"🎬 {truncate(title, 34)}", text_color=T.TEXT)

        elif state == "error":
            self.video_card.grid_forget()
            self.play_pause_btn.configure(text="▶", state="disabled")
            self.stop_btn.configure(state="disabled")
            self.seek_slider.configure(state="disabled")
            self.seek_slider.set(0)
            self.elapsed_lbl.configure(text="0:00")
            self.total_lbl.configure(text="0:00")
            self.player_title.configure(text="Preview Player: Click ▶ Preview on any track", text_color=T.TEXT_DIM)
            self.set_status(truncate(title, 80), T.ERROR, ttl=5000)

        else:  # stopped
            self._is_seeking = False
            self._last_frame_idx = -1
            self._current_ctk_frame = None
            self.video_card.grid_forget()
            self.play_pause_btn.configure(text="▶", state="disabled")
            self.stop_btn.configure(state="disabled")
            self.seek_slider.configure(state="disabled")
            self.seek_slider.set(0)
            self.elapsed_lbl.configure(text="0:00")
            self.total_lbl.configure(text="0:00")
            self.player_title.configure(text="Preview Player: Click ▶ Preview on any track", text_color=T.TEXT_DIM)

    # ------------------------------------------------------------ results panel
    def _clear_results(self) -> None:
        self.result_cards.clear()
        for w in self.results_frame.winfo_children():
            w.destroy()

    def _show_message(self, text: str) -> None:
        self._clear_results()
        ctk.CTkLabel(self.results_frame, text=text, font=T.font(13), text_color=T.TEXT_DIM,
                     justify="center").pack(pady=70)

    def _show_loading(self) -> None:
        self._clear_results()
        ctk.CTkLabel(self.results_frame, text="Searching YouTube…", font=T.font(13),
                     text_color=T.TEXT_DIM).pack(pady=(70, 12))
        bar = ctk.CTkProgressBar(self.results_frame, mode="indeterminate", width=220, height=6,
                                 progress_color=T.ACCENT, fg_color=T.INPUT)
        bar.pack()
        bar.start()

    def on_search(self) -> None:
        if self._searching:
            return
        query = self.query_entry.get().strip()
        if not query:
            self.set_status("Type a song name or paste a YouTube link first.", T.WARNING)
            return
        self.preview.stop()
        self._searching = True
        self._search_token += 1
        token, cookies = self._search_token, self.settings.cookies_browser
        self.search_btn.configure(state="disabled", text="Searching…")
        self.set_status("Contacting YouTube…", T.ACCENT, ttl=0)
        self._show_loading()

        def work():
            try:
                tracks = search(query, 8, cookies)
                self.post(self._on_results, token, tracks)
            except Exception as exc:
                self.post(self._on_search_error, token, friendly_error(exc))

        threading.Thread(target=work, daemon=True).start()

    def _search_done(self) -> None:
        self._searching = False
        self.search_btn.configure(state="normal", text="Search")

    def _on_search_error(self, token: int, message: str) -> None:
        self._search_done()
        self._show_message("Something went wrong.\n" + truncate(message, 90))
        self.set_status("Search failed: " + truncate(message, 90), T.ERROR)

    def _on_results(self, token: int, tracks: list[Track]) -> None:
        self._search_done()
        if not tracks:
            self._show_message("No results found.\nTry different words.")
            self.set_status("No matching videos.", T.WARNING)
            return
        self._clear_results()
        for track in tracks:
            card = ResultCard(self.results_frame, track, self.loader, self.queue_download, self.toggle_preview)
            card.pack(fill="x", padx=4, pady=4)
            self.result_cards[track.url] = card
        self.set_status(f"Found {len(tracks)} result(s).", T.SUCCESS)

    # ------------------------------------------------------------ queue panel
    def queue_download(self, track: Track) -> None:
        self.preview.stop()
        job = DownloadJob(track, self.mode_var.get(), self.quality_var.get(), self.settings.download_dir)
        row = JobRow(self.queue_frame, job, self.manager.cancel, self._retry, self._reveal)
        self.rows[id(job)] = row
        self._update_queue_empty()
        row.pack(fill="x", padx=4, pady=4)
        self.manager.submit(job)
        self.set_status(f"Added to queue: {truncate(track.title, 60)}", T.ACCENT)

    def _refresh_job(self, job: DownloadJob) -> None:
        row = self.rows.get(id(job))
        if row is not None and row.winfo_exists():
            row.refresh()

    def _retry(self, job: DownloadJob) -> None:
        job.reset()
        self.manager.submit(job)

    def _reveal(self, job: DownloadJob) -> None:
        reveal_in_folder(job.filepath, job.out_dir)

    def _clear_finished(self) -> None:
        for key, row in list(self.rows.items()):
            if not row.job.active:
                row.destroy()
                del self.rows[key]
        self._update_queue_empty()

    def _update_queue_empty(self) -> None:
        if self.rows:
            self.queue_empty.pack_forget()
        else:
            self.queue_empty.pack(pady=70)

    # ------------------------------------------------------------ shutdown
    def _on_close(self) -> None:
        self.preview.stop()
        for row in self.rows.values():
            row.job.cancel_event.set()
        self.manager.shutdown()
        self.loader.shutdown()
        self.destroy()