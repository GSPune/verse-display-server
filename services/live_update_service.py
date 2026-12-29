"""The WebSocket server that tells every open page to refresh."""
import asyncio
import json
import logging

from websockets.asyncio.server import serve

import config

# A child of the Flask app's logger, so it shares its level and output.
logger = logging.getLogger("app.websocket")

websocket_loop = None
websocket_clients = set()


async def websocket_handler(websocket):
    """Keep a connected browser available for change broadcasts."""
    websocket_clients.add(websocket)
    logger.info(
        "[websocket] Connected client=%s active_clients=%s",
        websocket.remote_address,
        len(websocket_clients),
    )
    try:
        await websocket.wait_closed()
    finally:
        websocket_clients.discard(websocket)
        logger.info(
            "[websocket] Disconnected client=%s active_clients=%s",
            websocket.remote_address,
            len(websocket_clients),
        )


async def broadcast_update(subject, source):
    """Tell every open page that a "selection" or "presentation" changed.

    Pages refresh only for the subject they show; source is the page that made the change.
    """
    if not websocket_clients:
        logger.info("[websocket] No clients to notify")
        return

    message = json.dumps({"type": f"{subject}_updated", "source": source})
    clients = tuple(websocket_clients)
    logger.info("[websocket] Broadcasting %s update to %s client(s)", subject, len(clients))
    results = await asyncio.gather(
        *(client.send(message) for client in clients),
        return_exceptions=True,
    )
    for client, result in zip(clients, results):
        if isinstance(result, Exception):
            websocket_clients.discard(client)
            logger.warning("[websocket] Dropped client after send failure: %s", result)


def notify_update(subject, source=None):
    """Schedule a browser update from Flask's request thread."""
    if websocket_loop and websocket_loop.is_running():
        logger.info("[websocket] Scheduling %s update", subject)
        asyncio.run_coroutine_threadsafe(broadcast_update(subject, source), websocket_loop)
    else:
        logger.warning("[websocket] %s changed before the WebSocket server was ready", subject.capitalize())


def run_websocket_server():
    """Run the WebSocket server alongside Flask in its own event-loop thread."""
    global websocket_loop
    websocket_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(websocket_loop)

    async def start_server():
        async with serve(websocket_handler, config.WEBSOCKET_HOST, config.WEBSOCKET_PORT):
            logger.info(
                "[websocket] Listening on ws://%s:%s",
                config.WEBSOCKET_HOST,
                config.WEBSOCKET_PORT,
            )
            await asyncio.Future()

    websocket_loop.run_until_complete(start_server())
