"""
config_manager.py
------------------
Handles loading and saving persistent application settings to config.json.

NOTE ON SECURITY:
OpenSubtitles' REST API currently requires a username/password login (there is
no OAuth token-only flow for the free tier), so this app has to store those
credentials somewhere to avoid asking the user to retype them every launch.
They are stored in plaintext in config.json at APPDATA. 
"""

import json
import os
import sys
from pathlib import Path

CONFIG_FILENAME = "config.json"

DEFAULT_CONFIG = {
    "username": "",
    "password": "",
    "api_key": "",
    "default_download_folder": str(Path.home() / "Downloads" / "Subtitles"),
    "default_language": "eng",
    "theme": "dark",
    "hearing_impaired_only": False,
    "last_search": {
        "media_type": "Movie",
        "title": "",
        "season": "",
        "episode": "",
        "language": "English",
    },
}


class ConfigManager:
    """Reads and writes the application's config.json file."""

    def __init__(self, config_path: str = None):
        # Config lives next to this script by default so the app is portable.
        self.config_path = Path(config_path) if config_path else self._get_config_dir()
        self._config = self._load()

    def _get_config_dir(self):
        """Get the appropriate config directory for the current OS"""
        if sys.platform == "win32":
            # Windows: %APPDATA%\YourAppName
            appdata = os.environ.get("APPDATA")
            if appdata:
                return Path(appdata) / "SubtitleDownloader"
                # Fallback to user's home directory
            return Path.home() / "AppData" / "Roaming" / "SubtitleDownloader"

        elif sys.platform == "darwin":
            # macOS: ~/Library/Application Support/YourAppName
            return Path.home() / "Library" / "Application Support" / "SubtitleDownloader"

        else:
            # Linux: ~/.config/YourAppName
            return Path.home() / ".config" / "SubtitleDownloader"

    def _load(self) -> dict:
        """Load config from disk, falling back to defaults if missing/corrupt."""
        if not self.config_path.exists():
            self._write(DEFAULT_CONFIG)
            return dict(DEFAULT_CONFIG)

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Merge with defaults so new keys added in future versions
            # don't break older config files.
            merged = dict(DEFAULT_CONFIG)
            merged.update(data)
            if "last_search" in data:
                merged_last = dict(DEFAULT_CONFIG["last_search"])
                merged_last.update(data.get("last_search", {}))
                merged["last_search"] = merged_last
            return merged
        except (json.JSONDecodeError, OSError):
            # Corrupt file: back it up and start fresh rather than crashing.
            try:
                corrupt_backup = self.config_path.with_suffix(".json.bak")
                os.replace(self.config_path, corrupt_backup)
            except OSError:
                pass
            self._write(DEFAULT_CONFIG)
            return dict(DEFAULT_CONFIG)

    def _write(self, data: dict):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get(self, key, default=None):
        return self._config.get(key, default)

    def get_all(self) -> dict:
        return dict(self._config)

    def set(self, key, value):
        self._config[key] = value
        self._write(self._config)

    def update(self, **kwargs):
        self._config.update(kwargs)
        self._write(self._config)

    def save_credentials(self, username: str, password: str, api_key: str, default_folder: str):
        self._config["username"] = username
        self._config["password"] = password
        self._config["api_key"] = api_key
        self._config["default_download_folder"] = default_folder
        self._write(self._config)

    def save_last_search(self, media_type, title, season, episode, language):
        self._config["last_search"] = {
            "media_type": media_type,
            "title": title,
            "season": season,
            "episode": episode,
            "language": language,
        }
        self._write(self._config)

    def is_configured(self) -> bool:
        """True if the user has entered the minimum credentials to use the app."""
        return bool(self._config.get("username") and self._config.get("password") and self._config.get("api_key"))
