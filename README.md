# Subtitle Downloader

A standalone desktop GUI for searching and downloading subtitles from
[OpenSubtitles.com](https://www.opensubtitles.com), built with
CustomTkinter and the OpenSubtitles REST API (v1).

## Features

- Search for **movies** or **TV series** episodes (by season/episode number)
- Filter by language (English, Arabic, French, Spanish, German, and more)
- Sortable results table: language, subtitle name, download count, uploader,
  hearing-impaired flag
- One-click download, saved to a folder you choose, auto-renamed to match
  the title (`Movie Name.srt` or `Show Name S01E05.srt`)
- "Detect from video file" button — pick a video and the app guesses the
  title / season / episode from the filename
- Remembers your last search and settings between runs
- Settings dialog with a **Test Connection** button
- Keyboard shortcuts: `Enter` to search, `Ctrl+D` to download
- Handles bad credentials, no results, network errors, and rate limits with
  clear messages in the status bar

## Setup

1. Install Python 3.9+.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Register a free account at <https://www.opensubtitles.com>.
4. Create an API key from your account's **API Consumers** page
   (Settings → Settings → API Consumers on the OpenSubtitles site).
5. Run the app:

   ```bash
   python main.py
   ```

6. On first launch, click the ⚙ **Settings** button and enter your
   username, password, and API key, plus a default download folder. Use
   **Test Connection** to confirm everything works, then **Save Settings**.

## Free-tier limits

OpenSubtitles' free tier currently allows roughly **20 subtitle downloads
per day** per account. Search is not limited the same way, but is still
rate-limited — if you search too rapidly the app will show a "rate
limited" message; just wait a bit and try again. Exact limits can change,
so check your account page on opensubtitles.com if you hit errors.

## Project structure

```
subtitle_downloader/
├── main.py              # Entry point
├── gui.py                # Main window UI
├── settings_window.py    # Settings dialog
├── api_client.py         # OpenSubtitles API wrapper
├── config_manager.py     # Save/load config.json
├── utils.py               # Filename + parsing helpers
└── requirements.txt
```

## Security note

`config.json` stores your OpenSubtitles username, password, and API key in
**plain text** at APPDATA, because the OpenSubtitles REST API requires
a username/password login (there's no token-only flow for the free tier).

## Notes on the API

This app targets the OpenSubtitles REST API v1
(`https://api.opensubtitles.com/api/v1`). Endpoint shapes and rate limits
can change over time — if search or download suddenly starts failing,
check the current docs at
<https://opensubtitles.stoplight.io/docs/opensubtitles-api/> and adjust
`api_client.py` accordingly; it's a small, self-contained file by design.
