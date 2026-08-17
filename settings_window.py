"""
settings_window.py
-------------------
Modal settings dialog: OpenSubtitles credentials, API key, default
download folder, and a "Test Connection" button that performs a real
login call in a background thread so the UI never freezes.
"""

import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog

import customtkinter as ctk

from api_client import OpenSubtitlesAPI, OpenSubtitlesError

REGISTER_URL = "https://www.opensubtitles.com/en/users/register"
API_CONSUMERS_URL = "https://www.opensubtitles.com/en/consumers"


class SettingsWindow(ctk.CTkToplevel):
    """
    Usage:
        SettingsWindow(parent, config_manager, on_saved=callback)

    `on_saved` is called (with no args) after the user successfully saves
    settings, so the main window can refresh anything that depends on them.
    """

    def __init__(self, parent, config_manager, on_saved=None):
        super().__init__(parent)
        self.config_manager = config_manager
        self.on_saved = on_saved

        self.title("Settings")
        self.geometry("480x560")
        self.resizable(False, False)

        # Make it behave like a modal dialog.
        self.transient(parent)
        self.grab_set()
        self.focus_set()

        self._build_ui()
        self._load_existing_values()

        self.protocol("WM_DELETE_WINDOW", self.destroy)

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _build_ui(self):
        pad_x = 20

        header = ctk.CTkLabel(
            self, text="OpenSubtitles.com Account", font=ctk.CTkFont(size=16, weight="bold")
        )
        header.pack(pady=(20, 5), padx=pad_x, anchor="w")

        info = ctk.CTkLabel(
            self,
            text=(
                "Register for a free account at opensubtitles.com, then create\n"
                "an API key from your account's API Consumers page."
            ),
            justify="left",
            text_color=("gray30", "gray70"),
        )
        info.pack(pady=(0, 5), padx=pad_x, anchor="w")

        links_frame = ctk.CTkFrame(self, fg_color="transparent")
        links_frame.pack(pady=(0, 15), padx=pad_x, anchor="w")

        register_link = ctk.CTkButton(
            links_frame,
            text="Open registration page",
            width=180,
            fg_color="transparent",
            border_width=1,
            command=lambda: webbrowser.open(REGISTER_URL),
        )
        register_link.pack(side="left", padx=(0, 10))

        api_link = ctk.CTkButton(
            links_frame,
            text="Get API key",
            width=140,
            fg_color="transparent",
            border_width=1,
            command=lambda: webbrowser.open(API_CONSUMERS_URL),
        )
        api_link.pack(side="left")

        # --- Username ---
        ctk.CTkLabel(self, text="Username / Email").pack(padx=pad_x, anchor="w")
        self.username_entry = ctk.CTkEntry(self, width=440, placeholder_text="you@example.com")
        self.username_entry.pack(padx=pad_x, pady=(2, 12))

        # --- Password ---
        ctk.CTkLabel(self, text="Password").pack(padx=pad_x, anchor="w")
        self.password_entry = ctk.CTkEntry(self, width=440, show="*")
        self.password_entry.pack(padx=pad_x, pady=(2, 12))

        # --- API Key ---
        ctk.CTkLabel(self, text="API Key").pack(padx=pad_x, anchor="w")
        self.api_key_entry = ctk.CTkEntry(self, width=440, show="*")
        self.api_key_entry.pack(padx=pad_x, pady=(2, 12))

        # --- Download folder ---
        ctk.CTkLabel(self, text="Default Download Folder").pack(padx=pad_x, anchor="w")
        folder_row = ctk.CTkFrame(self, fg_color="transparent")
        folder_row.pack(padx=pad_x, pady=(2, 12), fill="x")

        self.folder_entry = ctk.CTkEntry(folder_row, width=340)
        self.folder_entry.pack(side="left", padx=(0, 8))

        browse_btn = ctk.CTkButton(folder_row, text="Browse...", width=90, command=self._browse_folder)
        browse_btn.pack(side="left")

        # --- Status label for test connection / save feedback ---
        self.status_label = ctk.CTkLabel(self, text="", text_color=("gray20", "gray80"))
        self.status_label.pack(padx=pad_x, pady=(4, 4), anchor="w")

        # --- Buttons ---
        button_row = ctk.CTkFrame(self, fg_color="transparent")
        button_row.pack(padx=pad_x, pady=(10, 20), fill="x")

        self.test_btn = ctk.CTkButton(
            button_row, text="Test Connection", command=self._test_connection, width=180
        )
        self.test_btn.pack(side="left")

        self.save_btn = ctk.CTkButton(
            button_row, text="Save Settings", command=self._save_settings, width=180
        )
        self.save_btn.pack(side="right")

    def _load_existing_values(self):
        cfg = self.config_manager.get_all()
        self.username_entry.insert(0, cfg.get("username", ""))
        self.password_entry.insert(0, cfg.get("password", ""))
        self.api_key_entry.insert(0, cfg.get("api_key", ""))
        self.folder_entry.insert(0, cfg.get("default_download_folder", ""))

    # ------------------------------------------------------------------ #
    # Actions
    # ------------------------------------------------------------------ #
    def _browse_folder(self):
        chosen = filedialog.askdirectory(title="Choose default download folder")
        if chosen:
            self.folder_entry.delete(0, tk.END)
            self.folder_entry.insert(0, chosen)

    def _set_status(self, text, color=None):
        self.status_label.configure(text=text, text_color=color or ("gray20", "gray80"))

    def _test_connection(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()
        api_key = self.api_key_entry.get().strip()

        if not username or not password or not api_key:
            self._set_status("Please fill in username, password, and API key first.", "orange")
            return

        self.test_btn.configure(state="disabled", text="Testing...")
        self._set_status("Connecting to OpenSubtitles...", None)

        def worker():
            try:
                client = OpenSubtitlesAPI(api_key=api_key)
                client.login(username, password)
                self.after(0, lambda: self._set_status("Connection successful!", "green"))
            except OpenSubtitlesError as exc:
                self.after(0, lambda e=exc: self._set_status(f"Failed: {e}", "red"))
            except Exception as exc:  # noqa: BLE001 - surface any unexpected error to the user
                self.after(0, lambda e=exc: self._set_status(f"Unexpected error: {e}", "red"))
            finally:
                self.after(0, lambda: self.test_btn.configure(state="normal", text="Test Connection"))

        threading.Thread(target=worker, daemon=True).start()

    def _save_settings(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()
        api_key = self.api_key_entry.get().strip()
        folder = self.folder_entry.get().strip()

        if not username or not password or not api_key:
            self._set_status("Username, password, and API key are required.", "orange")
            return
        if not folder:
            self._set_status("Please choose a default download folder.", "orange")
            return

        self.config_manager.save_credentials(username, password, api_key, folder)
        self._set_status("Settings saved.", "green")

        if self.on_saved:
            self.on_saved()

        self.after(600, self.destroy)
