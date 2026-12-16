"""Captura metadatos BiDi sin cabeceras, cuerpos ni parámetros de URL."""
import json
import threading
from urllib.parse import urlsplit, urlunsplit

import websocket


def clean_url(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.port:
        host += f":{parts.port}"
    return urlunsplit((parts.scheme, host, parts.path, "", ""))


class Capture:
    def __init__(self, driver):
        self.events = []
        self.socket = websocket.create_connection(driver.capabilities["webSocketUrl"], timeout=5, suppress_origin=True)
        self.socket.send(json.dumps({"id": 1, "method": "session.subscribe", "params": {"events": ["network.beforeRequestSent", "network.responseCompleted", "network.fetchError", "log.entryAdded"]}}))
        reply = json.loads(self.socket.recv())
        if reply.get("type") == "error":
            raise RuntimeError(f"No se pudo activar captura BiDi: {reply.get('error')}")
        self.socket.settimeout(None)
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while True:
            try:
                event = json.loads(self.socket.recv())
            except (websocket.WebSocketException, OSError, ValueError):
                break
            method = event.get("method", "")
            p = event.get("params", {})
            if method.startswith("network."):
                req = p.get("request", {})
                self.events.append({"event": method, "method": req.get("method"), "url": clean_url(req.get("url", "")), "status": p.get("response", {}).get("status"), "error": p.get("errorText")})
            elif method == "log.entryAdded" and p.get("level") == "error":
                self.events.append({"event": method, "level": "error", "text": p.get("text", "")})

    def close(self):
        self.socket.close()
        self.thread.join(timeout=2)
