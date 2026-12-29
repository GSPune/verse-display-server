"""Reading and writing the app's JSON files."""
import json
import os


def load(file_path):
    """Return the file's content, or an empty dict if it is missing or damaged."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            return json.loads(content) if content else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save(file_path, data):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def delete(file_path):
    if os.path.exists(file_path):
        os.remove(file_path)
