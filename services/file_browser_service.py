"""Finding PDFs on the computer that runs the server.

A web page is never told where a chosen file is stored, so the server lists the folders itself.
"""
import os
import string


def list_folder(folder=None):
    """Return a folder's subfolders and PDFs, and the places to go from it."""
    folder = os.path.abspath(folder or os.path.expanduser("~"))
    folders, files = [], []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.startswith((".", "$")):
                    continue
                item = {"name": entry.name, "path": entry.path}
                if _is_folder(entry):
                    folders.append(item)
                elif entry.name.lower().endswith(".pdf"):
                    files.append(item)
    except OSError:
        raise ValueError(f"The folder {folder} cannot be opened.") from None

    parent = os.path.dirname(folder)
    return {
        "path": folder,
        "parent": parent if parent != folder else None,
        "places": _places(),
        "folders": sorted(folders, key=_by_name),
        "files": sorted(files, key=_by_name),
    }


def _by_name(item):
    return item["name"].casefold()


def _is_folder(entry):
    try:
        return entry.is_dir()
    except OSError:
        return False


def _places():
    """The home folder, and where other drives such as USB sticks appear."""
    if os.name == "nt":
        drives = [(f"{letter}:", f"{letter}:\\") for letter in string.ascii_uppercase]
    else:
        drives = [("Drives", path) for path in ("/Volumes", "/media", "/run/media")]
    return [
        {"name": "Home", "path": os.path.expanduser("~")},
        *({"name": name, "path": path} for name, path in drives if os.path.isdir(path)),
    ]
