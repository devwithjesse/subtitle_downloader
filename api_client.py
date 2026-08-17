"""
api_client.py
--------------
Thin wrapper around the OpenSubtitles.com REST API (v1).

Docs (verify against the current version, the API does change over time):
https://opensubtitles.stoplight.io/docs/opensubtitles-api/

Free-tier notes as of this writing:
- You must register a free account at opensubtitles.com AND separately
  register a "consumer" API key from your account's API Consumers page.
- Free accounts are limited to ~20 subtitle downloads per day.
- All requests must include the Api-Key header and a descriptive User-Agent.
- Authenticated (logged in) requests get a higher search rate limit than
  anonymous ones and are required in order to actually download a file.
"""

import requests


class OpenSubtitlesError(Exception):
    """Base exception for all API client errors."""


class AuthenticationError(OpenSubtitlesError):
    """Raised for bad credentials / bad API key / expired token."""


class RateLimitError(OpenSubtitlesError):
    """Raised when OpenSubtitles tells us to slow down."""


class DownloadQuotaError(OpenSubtitlesError):
    """Raised when the daily download allowance has been used up."""


class OpenSubtitlesAPI:
    """
    Minimal client for the endpoints this app needs: login, search, and
    download. Kept dependency-free aside from `requests` so it's easy to
    read, test, and swap out later.
    """

    BASE_URL = "https://api.opensubtitles.com/api/v1"

    # Display name -> ISO 639-1 language code (2-letter)
    LANGUAGE_CODES = {
        "English": "en",
        "Arabic": "ar",
        "French": "fr",
        "Spanish": "es",
        "German": "de",
        "Italian": "it",
        "Portuguese": "pt",
        "Portuguese (Brazil)": "pt-br",  # Special case
        "Russian": "ru",
        "Chinese": "zh",
        "Japanese": "ja",
        "Korean": "ko",
        "Dutch": "nl",
        "Turkish": "tr",
        "Polish": "pl",
        "Hindi": "hi",
        "Swedish": "sv",
        "Greek": "el",
        "Hebrew": "he",
        "Persian": "fa",
    }

    def __init__(self, api_key: str, user_agent: str = "PySubtitleDownloader v1.0"):
        if not api_key:
            raise ValueError("An OpenSubtitles API key is required.")
        self.api_key = api_key
        self.token = None
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Api-Key": self.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
                # OpenSubtitles asks every integration to identify itself.
                "User-Agent": user_agent,
            }
        )

    # ------------------------------------------------------------------ #
    # Auth
    # ------------------------------------------------------------------ #
    def login(self, username: str, password: str) -> str:
        """
        Log in and store the Bearer token for subsequent requests.
        Returns a human-readable success message.
        Raises AuthenticationError / RateLimitError / OpenSubtitlesError.
        """
        url = f"{self.BASE_URL}/login"
        try:
            resp = self.session.post(
                url, json={"username": username, "password": password}, timeout=15
            )
        except requests.exceptions.RequestException as exc:
            raise OpenSubtitlesError(f"Network error during login: {exc}") from exc

        if resp.status_code == 200:
            data = resp.json()
            token = data.get("token")
            if not token:
                raise OpenSubtitlesError("Login succeeded but no token was returned.")
            self.token = token
            self.session.headers["Authorization"] = f"Bearer {self.token}"
            return "Logged in successfully."

        if resp.status_code == 401:
            raise AuthenticationError("Invalid username or password.")
        if resp.status_code == 403:
            raise AuthenticationError("Invalid or missing API key.")
        if resp.status_code == 429:
            raise RateLimitError("Too many requests. Please wait and try again.")

        raise OpenSubtitlesError(
            f"Login failed (HTTP {resp.status_code}): {self._safe_text(resp)}"
        )

    def is_logged_in(self) -> bool:
        return self.token is not None

    # ------------------------------------------------------------------ #
    # Search
    # ------------------------------------------------------------------ #
    def search_subtitles(
        self,
        query: str,
        media_type: str = "movie",
        language_code: str = "eng",
        season_number: int = None,
        episode_number: int = None,
        hearing_impaired_only: bool = False,
        limit: int = 100,
    ) -> list:
        """
        Search for subtitles. Returns the raw list of result dicts from the
        API's `data` field (each one is one subtitle upload / language pair).
        """
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        url = f"{self.BASE_URL}/subtitles"
        params = {
            "query": query.strip(),
            "languages": language_code,
        }

        if media_type == "tv":
            params["type"] = "episode"
            if season_number not in (None, ""):
                params["season_number"] = int(season_number)
            if episode_number not in (None, ""):
                params["episode_number"] = int(episode_number)
        else:
            params["type"] = "movie"

        if hearing_impaired_only:
            params["hearing_impaired"] = "only"

        try:
            resp = self.session.get(url, params=params, timeout=20)
        except requests.exceptions.RequestException as exc:
            raise OpenSubtitlesError(f"Network error during search: {exc}") from exc

        if resp.status_code == 200:
            data = resp.json()
            results = data.get("data", [])
            return results[:limit]

        if resp.status_code == 401:
            raise AuthenticationError("Session expired. Please log in again.")
        if resp.status_code == 429:
            raise RateLimitError("Search rate limit exceeded. Please wait and try again.")

        raise OpenSubtitlesError(
            f"Search failed (HTTP {resp.status_code}): {self._safe_text(resp)}"
        )

    # ------------------------------------------------------------------ #
    # Download
    # ------------------------------------------------------------------ #
    def request_download_link(self, file_id) -> dict:
        """
        Exchange a file_id for a one-time download URL. Requires an
        authenticated session (call login() first).
        Returns the full JSON payload (includes 'link', 'remaining',
        'requests', 'reset_time', etc.).
        """
        if not self.is_logged_in():
            raise AuthenticationError("You must log in before downloading subtitles.")

        url = f"{self.BASE_URL}/download"
        try:
            resp = self.session.post(url, json={"file_id": file_id}, timeout=20)
        except requests.exceptions.RequestException as exc:
            raise OpenSubtitlesError(f"Network error requesting download: {exc}") from exc

        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 401:
            raise AuthenticationError("Session expired. Please log in again.")
        if resp.status_code == 403:
            raise DownloadQuotaError("Daily download quota exceeded for this account.")
        if resp.status_code == 406:
            raise DownloadQuotaError("Download limit reached for this account/IP today.")
        if resp.status_code == 429:
            raise RateLimitError("Too many requests. Please wait and try again.")

        raise OpenSubtitlesError(
            f"Download request failed (HTTP {resp.status_code}): {self._safe_text(resp)}"
        )

    def download_file(self, download_url: str, dest_path: str) -> str:
        """Download the actual subtitle file bytes to dest_path."""
        try:
            resp = self.session.get(download_url, timeout=30)
        except requests.exceptions.RequestException as exc:
            raise OpenSubtitlesError(f"Network error downloading file: {exc}") from exc

        if resp.status_code != 200:
            raise OpenSubtitlesError(f"File download failed (HTTP {resp.status_code}).")

        with open(dest_path, "wb") as f:
            f.write(resp.content)
        return dest_path

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _safe_text(resp) -> str:
        try:
            return resp.text[:300]
        except Exception:
            return "<no response body>"
