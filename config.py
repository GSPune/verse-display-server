"""Settings and file locations."""
import os

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BIBLES_DIR = os.path.join(ROOT_DIR, "bibles")

HISTORY_LIMIT = 5
PRESENTATION_HISTORY_LIMIT = 10

BOOKS_PATH = os.path.join(ROOT_DIR, "books.json")
CACHE_PATH = os.path.join(ROOT_DIR, "tmp", "verse_cache.json")
HISTORY_PATH = os.path.join(ROOT_DIR, "tmp", "history.json")
PRESENTATION_PATH = os.path.join(ROOT_DIR, "tmp", "presentation_data.json")

BIBLE_DATABASES = {
    "en": os.path.join(BIBLES_DIR, "NASB.sqlite"),
    "hi": os.path.join(BIBLES_DIR, "HIRV.sqlite"),
}

APP_PORT = int(os.environ.get("PORT", "5050"))
WEBSOCKET_HOST = os.environ.get("WEBSOCKET_HOST", "0.0.0.0")
WEBSOCKET_PORT = int(os.environ.get("WEBSOCKET_PORT", "5051"))
