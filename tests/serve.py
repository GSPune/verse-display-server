"""Run the app as app.py does, but keep its saved state in the folder given."""
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402
import config  # noqa: E402

folder = Path(sys.argv[1])
config.CACHE_PATH = str(folder / "verse_cache.json")
config.HISTORY_PATH = str(folder / "history.json")
config.PRESENTATION_PATH = str(folder / "presentation_data.json")
threading.Thread(target=app.run_websocket_server, daemon=True).start()
app.run_http_server("127.0.0.1")
