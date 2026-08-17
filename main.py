"""
main.py
-------
Entry point for the Subtitle Downloader application.

Run with:
    python main.py
"""

import sys

from config_manager import ConfigManager
from gui import SubtitleDownloaderApp


def main():
    try:
        import customtkinter  # noqa: F401
    except ImportError:
        print(
            "Missing dependency 'customtkinter'.\n"
            "Install requirements first:\n\n"
            "    pip install -r requirements.txt\n"
        )
        sys.exit(1)

    config_manager = ConfigManager()
    app = SubtitleDownloaderApp(config_manager)
    app.mainloop()


if __name__ == "__main__":
    main()
