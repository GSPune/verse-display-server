// Live updates shared by every page.

// Identifies this page to the server, so it can skip the broadcast for a change
// it made itself. crypto.randomUUID() is unavailable over plain HTTP on a LAN.
const clientId = Math.random().toString(36).slice(2);

// Ask an address, by default this page's own, for the latest content as JSON
// instead of HTML.
async function fetchState(url = window.location.pathname, options = {}) {
  const response = await fetch(url, {
    ...options,
    cache: 'no-store',
    headers: {'X-Requested-With': 'fetch', 'X-Client-Id': clientId},
    signal: AbortSignal.timeout?.(10000),
  });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

// Call onUpdate whenever the selection, or whatever else updateType names, may
// have changed. Pages stay open for hours, so reconnect after a server restart or
// a phone waking from sleep.
function connectLiveUpdates(port, onUpdate, updateType = 'selection_updated') {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
  let socket;
  let retryTimer;
  let retryDelay = 1000;

  function connect() {
    clearTimeout(retryTimer);
    socket = new WebSocket(`${protocol}://${window.location.hostname}:${port}`);
    socket.addEventListener('open', () => {
      retryDelay = 1000;
      // Catch up on changes made while loading or disconnected.
      onUpdate();
    });
    socket.addEventListener('message', (event) => {
      const update = JSON.parse(event.data);
      if (update.type === updateType && update.source !== clientId) onUpdate();
    });
    socket.addEventListener('close', () => {
      retryTimer = setTimeout(connect, retryDelay);
      retryDelay = Math.min(retryDelay * 2, 10000);
    });
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) return;
    onUpdate();
    if (socket.readyState === WebSocket.CLOSED) connect();
  });

  connect();
}
