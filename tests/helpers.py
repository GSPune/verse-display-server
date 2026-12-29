"""Shared by the test files: a throwaway copy of the running app."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AS_STATE = {"X-Requested-With": "fetch"}


def free_ports(count):
    """Return ports that nothing is using."""
    sockets = [socket.socket() for _ in range(count)]
    try:
        for item in sockets:
            item.bind(("127.0.0.1", 0))
        return [item.getsockname()[1] for item in sockets]
    finally:
        for item in sockets:
            item.close()


def make_pdf(path, *pages):
    """Write a PDF with pages of plain colour, each given as (width, height, "red green blue")."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [{}] /Count {} >>".format(
        " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages))), len(pages))]
    for i, (width, height, colour) in enumerate(pages):
        drawing = f"{colour} rg 0 0 {width} {height} re f"
        objects += [
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Contents {4 + 2 * i} 0 R >>",
            f"<< /Length {len(drawing)} >>\nstream\n{drawing}\nendstream",
        ]

    content, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(content))
        content += f"{number} 0 obj\n{body}\nendobj\n"
    size = len(objects) + 1
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    content += (f"xref\n0 {size}\n0000000000 65535 f \n{table}"
                f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(content)}\n%%EOF\n")
    Path(path).write_bytes(content.encode())
    return str(Path(path).resolve())


def block_web_font(context):
    """Keep a browser offline. The web font is optional, and waiting for it can stall a page."""
    context.route(lambda address: "//127.0.0.1:" not in address, lambda route: route.abort())


def is_listening(port):
    with socket.socket() as item:
        item.settimeout(0.5)
        return item.connect_ex(("127.0.0.1", port)) == 0


def wait_until(check, message, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.05)
    raise AssertionError(message())


class LiveServer:
    """Runs the real app in its own process, with its state in a temporary folder."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.log_path = self.folder / "server.log"
        self.port, self.websocket_port = free_ports(2)
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None

    def start(self):
        environment = {
            **os.environ,
            "PORT": str(self.port),
            "WEBSOCKET_PORT": str(self.websocket_port),
            "WEBSOCKET_HOST": "127.0.0.1",
            "PYTHONIOENCODING": "utf-8",
        }
        with open(self.log_path, "ab") as log:
            self.process = subprocess.Popen(
                [sys.executable, str(ROOT / "tests" / "serve.py"), str(self.folder)],
                cwd=ROOT, env=environment, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            )
        wait_until(self.is_ready, lambda: f"The server did not start:\n{self.log()}")

    def is_ready(self):
        if self.process.poll() is not None:
            raise AssertionError(f"The server stopped:\n{self.log()}")
        return is_listening(self.port) and is_listening(self.websocket_port)

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process = None
            # On Windows the server itself can outlive the process started here by a moment.
            wait_until(
                lambda: not (is_listening(self.port) or is_listening(self.websocket_port)),
                lambda: "The server did not stop",
            )

    def log(self):
        return self.log_path.read_text(encoding="utf-8", errors="replace")

    def reset(self):
        """Forget the saved selection, history and presentations."""
        for name in ("verse_cache.json", "history.json", "presentation_data.json"):
            (self.folder / name).unlink(missing_ok=True)

    def state(self, path="/"):
        """Read the state of a control page."""
        request = urllib.request.Request(self.url + path, headers=AS_STATE)
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)

    def post(self, path, /, headers=None, **fields):
        """Act like another device using the control page."""
        body = urllib.parse.urlencode(fields).encode()
        request = urllib.request.Request(self.url + path, body, {**AS_STATE, **(headers or {})})
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)

    def save(self, book, chapter, verses):
        state = self.post("/selection", book=book, chapter=chapter, verses=verses)
        assert not state["error"], state["message"]
        return state
