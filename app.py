"""Starts the web server and the WebSocket server."""
import logging
import os
import socket
import threading

from flask import Flask

import config
from request_logging import register_request_logging
from routes import register_routes
from services.live_update_service import run_websocket_server

app = Flask(__name__)
app.logger.setLevel(logging.INFO)

os.makedirs(os.path.dirname(config.CACHE_PATH), exist_ok=True)

register_request_logging(app)
register_routes(app)


def run_http_server(host):
    """Run Flask on the given address."""
    # Python looks up the computer's full network name at startup. Nothing here
    # uses it, and the lookup can stall for a minute on some networks.
    socket.getfqdn = lambda name="": name
    app.run(host=host, port=config.APP_PORT, threaded=True, use_reloader=False)


if __name__ == "__main__":
    threading.Thread(target=run_websocket_server, daemon=True).start()
    run_http_server("0.0.0.0")
