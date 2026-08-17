"""
utils.py
--------
Small, dependency-free helper functions used by the GUI: filename
sanitization, building an output filename for a downloaded subtitle,
and best-effort parsing of a video filename into title/season/episode
(used by the optional "Detect from video file" button).
"""

import os
import re

INVALID_FILENAME_CHARS = r'<>:"/\|?*'


def sanitize_filename(name: str) -> str:
    """Strip characters that are illegal in Windows/macOS/Linux filenames."""
    if not name:
        return "subtitle"
    cleaned = "".join(c for c in name if c not in INVALID_FILENAME_CHARS)
    cleaned = cleaned.strip().strip(".")
    return cleaned or "subtitle"


def build_subtitle_filename(media_type: str, title: str, season=None, episode=None,
                             extension: str = "srt") -> str:
    """
    Build a clean output filename for a downloaded subtitle, e.g.:
      Movie:  "Inception.srt"
      TV:     "Breaking Bad S01E05.srt"
    """
    safe_title = sanitize_filename(title)
    extension = extension.lstrip(".") or "srt"

    if media_type == "tv" and season not in (None, "") and episode not in (None, ""):
        try:
            s = int(season)
            e = int(episode)
            return f"{safe_title} S{s:02d}E{e:02d}.{extension}"
        except (TypeError, ValueError):
            pass

    return f"{safe_title}.{extension}"


def unique_path(path: str) -> str:
    """
    If `path` already exists, append ' (1)', ' (2)', etc. before the
    extension until a free filename is found. Prevents silently
    overwriting an existing subtitle file.
    """
    if not os.path.exists(path):
        return path

    base, ext = os.path.splitext(path)
    counter = 1
    candidate = f"{base} ({counter}){ext}"
    while os.path.exists(candidate):
        counter += 1
        candidate = f"{base} ({counter}){ext}"
    return candidate


# Matches common release-name patterns like:
#   "Show.Name.S01E05.1080p.WEB-DL.mkv"
#   "Show Name - 1x05 - Episode Title.mp4"
#   "Movie.Name.2019.1080p.BluRay.mkv"
_TV_PATTERNS = [
    re.compile(r"^(?P<title>.+?)[\.\s_]+[Ss](?P<season>\d{1,2})[Ee](?P<episode>\d{1,3})"),
    re.compile(r"^(?P<title>.+?)[\.\s_\-]+(?P<season>\d{1,2})x(?P<episode>\d{1,3})"),
]
_YEAR_PATTERN = re.compile(r"^(?P<title>.+?)[\.\s_\(](?P<year>19\d{2}|20\d{2})\b")


def guess_media_info_from_filename(filepath: str) -> dict:
    """
    Best-effort guess of media info from a video filename, so the user
    can drop/select a video file instead of typing the title manually.

    Returns a dict: {"media_type": "movie"|"tv", "title": str,
                      "season": str, "episode": str, "year": str}
    Any field that couldn't be determined is left as an empty string.
    """
    filename = os.path.basename(filepath)
    name_no_ext = os.path.splitext(filename)[0]
    # Release names commonly use dots/underscores instead of spaces.
    normalized = name_no_ext.replace("_", ".")

    for pattern in _TV_PATTERNS:
        match = pattern.match(normalized)
        if match:
            raw_title = match.group("title")
            title = _clean_title(raw_title)
            return {
                "media_type": "tv",
                "title": title,
                "season": str(int(match.group("season"))),
                "episode": str(int(match.group("episode"))),
                "year": "",
            }

    year_match = _YEAR_PATTERN.match(normalized)
    if year_match:
        title = _clean_title(year_match.group("title"))
        return {
            "media_type": "movie",
            "title": title,
            "season": "",
            "episode": "",
            "year": year_match.group("year"),
        }

    # Fall back to treating the whole (cleaned) filename as the title.
    return {
        "media_type": "movie",
        "title": _clean_title(normalized),
        "season": "",
        "episode": "",
        "year": "",
    }


def _clean_title(raw: str) -> str:
    title = raw.replace(".", " ").replace("_", " ")
    title = re.sub(r"\s+", " ", title).strip(" -")
    return title.strip()


def format_download_count(value) -> str:
    """Format a download-count number with thousands separators, tolerating None."""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "N/A"


def truthy_flag_label(value) -> str:
    return "Yes" if value else "No"
