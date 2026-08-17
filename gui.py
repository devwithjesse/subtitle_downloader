"""
gui.py
------
Main application window: search form, results table, and status bar.
All network calls run on background threads so the UI stays responsive;
results are marshalled back to the main thread with `self.after(...)`.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from PIL import Image

from api_client import (
    AuthenticationError,
    DownloadQuotaError,
    OpenSubtitlesAPI,
    OpenSubtitlesError,
    RateLimitError,
)
from settings_window import SettingsWindow
from utils import (
    build_subtitle_filename,
    format_download_count,
    guess_media_info_from_filename,
    truthy_flag_label,
    unique_path,
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

COLUMNS = ("language", "name", "downloads", "uploader", "hi")
COLUMN_HEADINGS = {
    "language": "Language",
    "name": "Subtitle Name",
    "downloads": "Downloads",
    "uploader": "Uploader",
    "hi": "Hearing Impaired",
}


class SubtitleDownloaderApp(ctk.CTk):
    def __init__(self, config_manager):
        super().__init__()
        self.config_manager = config_manager

        self.title("Subtitle Downloader")
        self.geometry("980x640")
        self.minsize(820, 560)
        self.set_window_icon()

        ctk.set_appearance_mode(self.config_manager.get("theme", "dark"))

        self.api_client: OpenSubtitlesAPI = None
        self.search_results = []  # raw API result dicts, aligned with the table rows
        self._is_logged_in = False

        self._build_ui()
        self._restore_last_search()
        self._bind_shortcuts()

        if not self.config_manager.is_configured():
            self.after(300, self._prompt_first_time_setup)

    def set_window_icon(self):
        """Set the window icon for both the title bar and taskbar"""
        try:
            # Get the path to the icon file
            if getattr(sys, 'frozen', False):
                # Running as compiled executable
                base_path = sys._MEIPASS
            else:
                # Running as script
                base_path = os.path.dirname(os.path.abspath(__file__))

            icon_path = os.path.join(base_path, "app_icon.ico")

            if os.path.exists(icon_path):
                # For Windows
                if sys.platform == "win32":
                    self.iconbitmap(default=icon_path)
                    # Also set the taskbar icon
                    self.wm_iconbitmap(icon_path)
                # For macOS
                elif sys.platform == "darwin":
                    # macOS uses .icns format, but .ico works too
                    self.iconbitmap(icon_path)
                # For Linux
                else:
                    # Linux uses .png format for icons
                    png_path = icon_path.replace('.ico', '.png')
                    if os.path.exists(png_path):
                        icon = ctk.CTkImage(light_image=Image.open(png_path), size=(32, 32))
                        self.iconphoto(True, icon)
                    else:
                        print(f"⚠️ Icon not found: {icon_path}")
        except Exception as e:
            print(f"⚠️ Could not set icon: {e}")

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _build_ui(self):
        self._build_top_bar()
        self._build_search_form()
        self._build_results_table()
        self._build_status_bar()

    def _build_top_bar(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 0))

        title_label = ctk.CTkLabel(
            top, text="Subtitle Downloader", font=ctk.CTkFont(size=20, weight="bold")
        )
        title_label.pack(side="left")

        settings_btn = ctk.CTkButton(
            top, text="\u2699 Settings", width=110, command=self._open_settings
        )
        settings_btn.pack(side="right")

    def _build_search_form(self):
        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=16, pady=14)

        # Row 1: media type, title, detect-from-file
        row1 = ctk.CTkFrame(form, fg_color="transparent")
        row1.pack(fill="x", padx=14, pady=(14, 6))

        ctk.CTkLabel(row1, text="Type").grid(row=0, column=0, padx=(0, 6), sticky="w")
        self.media_type_var = tk.StringVar(value="Movie")
        self.media_type_menu = ctk.CTkOptionMenu(
            row1,
            values=["Movie", "TV Series"],
            variable=self.media_type_var,
            width=120,
            command=self._on_media_type_changed,
        )
        self.media_type_menu.grid(row=0, column=1, padx=(0, 20))

        ctk.CTkLabel(row1, text="Title").grid(row=0, column=2, padx=(0, 6), sticky="w")
        self.title_entry = ctk.CTkEntry(row1, width=340, placeholder_text="e.g. Inception, Breaking Bad")
        self.title_entry.grid(row=0, column=3, padx=(0, 20))

        detect_btn = ctk.CTkButton(
            row1, text="Detect from video file...", width=180, command=self._detect_from_file
        )
        detect_btn.grid(row=0, column=4)

        # Row 2: season/episode, language, hearing impaired, clear
        row2 = ctk.CTkFrame(form, fg_color="transparent")
        row2.pack(fill="x", padx=14, pady=6)

        ctk.CTkLabel(row2, text="Season").grid(row=0, column=0, padx=(0, 6), sticky="w")
        self.season_entry = ctk.CTkEntry(row2, width=70)
        self.season_entry.grid(row=0, column=1, padx=(0, 20))

        ctk.CTkLabel(row2, text="Episode").grid(row=0, column=2, padx=(0, 6), sticky="w")
        self.episode_entry = ctk.CTkEntry(row2, width=70)
        self.episode_entry.grid(row=0, column=3, padx=(0, 20))

        ctk.CTkLabel(row2, text="Language").grid(row=0, column=4, padx=(0, 6), sticky="w")
        self.language_var = tk.StringVar(value="English")
        language_names = list(OpenSubtitlesAPI.LANGUAGE_CODES.keys())
        self.language_menu = ctk.CTkOptionMenu(
            row2, values=language_names, variable=self.language_var, width=160
        )
        self.language_menu.grid(row=0, column=5, padx=(0, 20))

        self.hi_only_var = tk.BooleanVar(
            value=self.config_manager.get("hearing_impaired_only", False)
        )
        hi_check = ctk.CTkCheckBox(
            row2, text="Hearing-impaired only", variable=self.hi_only_var
        )
        hi_check.grid(row=0, column=6)

        self._set_tv_fields_enabled(False)

        # Row 3: buttons
        row3 = ctk.CTkFrame(form, fg_color="transparent")
        row3.pack(fill="x", padx=14, pady=(6, 14))

        self.search_btn = ctk.CTkButton(row3, text="Search", width=140, command=self._on_search_clicked)
        self.search_btn.pack(side="left")

        clear_btn = ctk.CTkButton(
            row3, text="Clear", width=100, fg_color="transparent", border_width=1,
            command=self._clear_fields,
        )
        clear_btn.pack(side="left", padx=(10, 0))

        self.download_btn = ctk.CTkButton(
            row3, text="Download Selected  (Ctrl+D)", width=220, command=self._on_download_clicked
        )
        self.download_btn.pack(side="right")

    def _build_results_table(self):
        container = ctk.CTkFrame(self)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        # ttk.Treeview gives us a real multi-column table; CustomTkinter has
        # no native equivalent, so we style ttk to roughly match the dark theme.
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Subs.Treeview",
            background="#2b2b2b",
            fieldbackground="#2b2b2b",
            foreground="white",
            rowheight=26,
            borderwidth=0,
        )
        style.configure(
            "Subs.Treeview.Heading",
            background="#1f1f1f",
            foreground="white",
            relief="flat",
        )
        style.map("Subs.Treeview", background=[("selected", "#1f6aa5")])

        self.tree = ttk.Treeview(
            container, columns=COLUMNS, show="headings", style="Subs.Treeview", selectmode="browse"
        )
        widths = {"language": 90, "name": 420, "downloads": 100, "uploader": 150, "hi": 130}
        for col in COLUMNS:
            self.tree.heading(col, text=COLUMN_HEADINGS[col], command=lambda c=col: self._sort_by_column(c))
            self.tree.column(col, width=widths[col], anchor="w")

        vsb = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side="left", fill="both", expand=True, padx=(0, 0), pady=0)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", lambda e: self._on_download_clicked())

    def _build_status_bar(self):
        bar = ctk.CTkFrame(self, height=28, corner_radius=0)
        bar.pack(fill="x", side="bottom")

        self.status_var = tk.StringVar(value="Ready.")
        self.status_label = ctk.CTkLabel(bar, textvariable=self.status_var, anchor="w")
        self.status_label.pack(fill="x", padx=12, pady=4)

    def _bind_shortcuts(self):
        self.bind("<Return>", lambda e: self._on_search_clicked())
        self.bind("<Control-d>", lambda e: self._on_download_clicked())
        self.bind("<Control-D>", lambda e: self._on_download_clicked())

    # ------------------------------------------------------------------ #
    # State helpers
    # ------------------------------------------------------------------ #
    def _set_tv_fields_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.season_entry.configure(state=state)
        self.episode_entry.configure(state=state)

    def _on_media_type_changed(self, value):
        self._set_tv_fields_enabled(value == "TV Series")

    def _set_status(self, text: str):
        self.status_var.set(text)

    def _restore_last_search(self):
        last = self.config_manager.get("last_search", {})
        if not last:
            return
        media_type = last.get("media_type", "Movie")
        self.media_type_var.set(media_type)
        self._set_tv_fields_enabled(media_type == "TV Series")

        self.title_entry.insert(0, last.get("title", ""))
        self.season_entry.insert(0, last.get("season", ""))
        self.episode_entry.insert(0, last.get("episode", ""))

        language = last.get("language") or "English"
        if language in OpenSubtitlesAPI.LANGUAGE_CODES:
            self.language_var.set(language)

    def _clear_fields(self):
        self.title_entry.delete(0, tk.END)
        self.season_entry.delete(0, tk.END)
        self.episode_entry.delete(0, tk.END)
        self.tree.delete(*self.tree.get_children())
        self.search_results = []
        self._set_status("Cleared.")

    def _prompt_first_time_setup(self):
        messagebox.showinfo(
            "Welcome",
            "Before you can search, please open Settings and enter your\n"
            "opensubtitles.com username, password, and API key.",
        )
        self._open_settings()

    # ------------------------------------------------------------------ #
    # Settings
    # ------------------------------------------------------------------ #
    def _open_settings(self):
        SettingsWindow(self, self.config_manager, on_saved=self._on_settings_saved)

    def _on_settings_saved(self):
        # Force a fresh login next time we need the API (old client, if any,
        # may hold a token for the previous account).
        self.api_client = None
        self._is_logged_in = False
        self._set_status("Settings saved.")

    # ------------------------------------------------------------------ #
    # Detect-from-file
    # ------------------------------------------------------------------ #
    def _detect_from_file(self):
        path = filedialog.askopenfilename(
            title="Select a video file",
            filetypes=[
                ("Video files", "*.mkv *.mp4 *.avi *.mov *.wmv *.m4v"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return

        info = guess_media_info_from_filename(path)
        self.title_entry.delete(0, tk.END)
        self.title_entry.insert(0, info["title"])

        if info["media_type"] == "tv":
            self.media_type_var.set("TV Series")
            self._set_tv_fields_enabled(True)
            self.season_entry.delete(0, tk.END)
            self.season_entry.insert(0, info["season"])
            self.episode_entry.delete(0, tk.END)
            self.episode_entry.insert(0, info["episode"])
        else:
            self.media_type_var.set("Movie")
            self._set_tv_fields_enabled(False)

        self._set_status(f"Detected: {info['title']}" + (f" ({info['year']})" if info["year"] else ""))

    # ------------------------------------------------------------------ #
    # Ensure logged in (lazy)
    # ------------------------------------------------------------------ #
    def _ensure_client(self) -> OpenSubtitlesAPI:
        """Create the API client if needed. Does not log in yet."""
        if self.api_client is None:
            api_key = self.config_manager.get("api_key", "")
            if not api_key:
                raise OpenSubtitlesError("No API key configured. Please open Settings.")
            self.api_client = OpenSubtitlesAPI(api_key=api_key)
            self._is_logged_in = False
        return self.api_client

    def _ensure_logged_in(self):
        client = self._ensure_client()
        if self._is_logged_in and client.is_logged_in():
            return
        username = self.config_manager.get("username", "")
        password = self.config_manager.get("password", "")
        if not username or not password:
            raise OpenSubtitlesError("Missing username/password. Please open Settings.")
        client.login(username, password)
        self._is_logged_in = True

    # ------------------------------------------------------------------ #
    # Search
    # ------------------------------------------------------------------ #
    def _on_search_clicked(self):
        title = self.title_entry.get().strip()
        if not title:
            self._set_status("Please enter a title to search for.")
            return

        if not self.config_manager.is_configured():
            self._prompt_first_time_setup()
            return

        media_type_display = self.media_type_var.get()
        media_type = "tv" if media_type_display == "TV Series" else "movie"
        season = self.season_entry.get().strip()
        episode = self.episode_entry.get().strip()
        language_display = self.language_var.get()
        language_code = OpenSubtitlesAPI.LANGUAGE_CODES.get(language_display, "eng")
        hi_only = self.hi_only_var.get()

        self.config_manager.save_last_search(media_type_display, title, season, episode, language_display)
        self.config_manager.set("hearing_impaired_only", hi_only)

        self.search_btn.configure(state="disabled", text="Searching...")
        self.tree.delete(*self.tree.get_children())
        self.search_results = []
        self._set_status(f"Searching for \"{title}\"...")

        def worker():
            try:
                self._ensure_logged_in()
                client = self._ensure_client()
                results = client.search_subtitles(
                    query=title,
                    media_type=media_type,
                    language_code=language_code,
                    season_number=season or None,
                    episode_number=episode or None,
                    hearing_impaired_only=hi_only,
                    limit=50,
                )
                self.after(0, lambda: self._populate_results(results))
            except AuthenticationError as exc:
                self.after(0, lambda e=exc: self._search_failed(f"Authentication error: {e}"))
            except RateLimitError as exc:
                self.after(0, lambda e=exc: self._search_failed(f"Rate limited: {e}"))
            except OpenSubtitlesError as exc:
                self.after(0, lambda e=exc: self._search_failed(str(e)))
            except Exception as exc:
                self.after(0, lambda e=exc: self._search_failed(f"Unexpected error: {e}"))

        threading.Thread(target=worker, daemon=True).start()

    def _search_failed(self, message: str):
        self.search_btn.configure(state="normal", text="Search")
        self._set_status(f"Search failed: {message}")
        messagebox.showerror("Search Error", message)

    def _populate_results(self, results: list):
        self.search_btn.configure(state="normal", text="Search")
        self.search_results = results or []

        if not self.search_results:
            self._set_status("No subtitles found for that search.")
            return

        for item in self.search_results:
            attrs = item.get("attributes", {})
            language_display = self._language_code_to_display(attrs.get("language", ""))
            name = attrs.get("release") or attrs.get("feature_details", {}).get("title") or "Unnamed"
            downloads = format_download_count(attrs.get("download_count"))
            uploader = (attrs.get("uploader") or {}).get("name") or "Anonymous"
            hi_label = truthy_flag_label(attrs.get("hearing_impaired"))

            self.tree.insert("", tk.END, values=(language_display, name, downloads, uploader, hi_label))

        self._set_status(f"Found {len(self.search_results)} subtitle(s).")

    @staticmethod
    def _language_code_to_display(code: str) -> str:
        for name, c in OpenSubtitlesAPI.LANGUAGE_CODES.items():
            if c == code:
                return name
        return code or "?"

    def _sort_by_column(self, col: str):
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]

        def sort_key(pair):
            value = pair[0]
            if col == "downloads":
                try:
                    return int(value.replace(",", ""))
                except ValueError:
                    return -1
            return value.lower()

        items.sort(key=sort_key, reverse=getattr(self, f"_sort_desc_{col}", False))
        for index, (_, k) in enumerate(items):
            self.tree.move(k, "", index)
        setattr(self, f"_sort_desc_{col}", not getattr(self, f"_sort_desc_{col}", False))

    # ------------------------------------------------------------------ #
    # Download
    # ------------------------------------------------------------------ #
    def _on_download_clicked(self):
        selection = self.tree.selection()
        if not selection:
            self._set_status("Select a subtitle from the results list first.")
            return

        index = self.tree.index(selection[0])
        if index >= len(self.search_results):
            self._set_status("Selection is out of sync with results. Please search again.")
            return

        item = self.search_results[index]
        files = item.get("attributes", {}).get("files", [])
        if not files:
            self._set_status("This result has no downloadable file.")
            return

        file_id = files[0].get("file_id")
        if not file_id:
            self._set_status("Missing file_id for this result.")
            return

        download_folder = self.config_manager.get("default_download_folder")
        if not download_folder:
            self._set_status("No download folder configured. Please open Settings.")
            return
        os.makedirs(download_folder, exist_ok=True)

        title = self.title_entry.get().strip() or "subtitle"
        media_type = "tv" if self.media_type_var.get() == "TV Series" else "movie"
        season = self.season_entry.get().strip()
        episode = self.episode_entry.get().strip()

        out_filename = build_subtitle_filename(media_type, title, season, episode)
        dest_path = unique_path(os.path.join(download_folder, out_filename))

        self.download_btn.configure(state="disabled", text="Downloading...")
        self._set_status("Requesting download link...")

        def worker():
            try:
                self._ensure_logged_in()
                client = self._ensure_client()
                info = client.request_download_link(file_id)
                link = info.get("link")
                remaining = info.get("remaining")
                if not link:
                    raise OpenSubtitlesError("No download link returned by the API.")

                self.after(0, lambda: self._set_status("Downloading subtitle file..."))
                client.download_file(link, dest_path)

                remaining_text = f" ({remaining} downloads left today)" if remaining is not None else ""
                self.after(0, lambda: self._download_succeeded(dest_path, remaining_text))
            except DownloadQuotaError as exc:
                self.after(0, lambda e=exc: self._download_failed(f"Quota exceeded: {e}"))
            except AuthenticationError as exc:
                self.after(0, lambda e=exc: self._download_failed(f"Authentication error: {e}"))
            except RateLimitError as exc:
                self.after(0, lambda e=exc: self._download_failed(f"Rate limited: {e}"))
            except OpenSubtitlesError as exc:
                self.after(0, lambda e=exc: self._download_failed(str(e)))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda e=exc: self._download_failed(f"Unexpected error: {e}"))

        threading.Thread(target=worker, daemon=True).start()

    def _download_succeeded(self, dest_path: str, remaining_text: str):
        self.download_btn.configure(state="normal", text="Download Selected  (Ctrl+D)")
        self._set_status(f"Download complete! Saved to {dest_path}{remaining_text}")

    def _download_failed(self, message: str):
        self.download_btn.configure(state="normal", text="Download Selected  (Ctrl+D)")
        self._set_status(f"Download failed: {message}")
        messagebox.showerror("Download Error", message)
