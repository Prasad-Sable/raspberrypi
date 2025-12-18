import json
import threading
import time
from typing import Callable, Optional

from loguru import logger
import websocket


class WSClient:
    def __init__(
        self,
        url: str,
        auth_token: Optional[str],
        heartbeat_seconds: int,
        on_message: Optional[Callable] = None,
    ):
        self.url = url or ""
        self.auth_token = auth_token
        self.heartbeat_seconds = heartbeat_seconds
        self.on_message = on_message or (lambda msg: None)
        self.disabled = self.url == ""
        self.ws: Optional[websocket.WebSocketApp] = None
        self.ws_thread: Optional[threading.Thread] = None
        self._stop = False
        self.connected = False
        self._reconnect_delay_s = 5.0
        self._last_send_error_log_s = 0.0

    def connect(self):
        if self.disabled:
            logger.info("WebSocket disabled (no SERVER_URL).")
            return

        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        def _on_open(ws):
            logger.info("WebSocket connected")
            self.connected = True

        def _on_error(ws, error):
            logger.error("WebSocket error: {}", error)
            self.connected = False

        def _on_close(ws, status, msg):
            logger.warning("WebSocket closed: {} {}", status, msg)
            self.connected = False

        def _on_message(ws, message):
            try:
                data = json.loads(message)
                self.on_message(data)
            except Exception as exc:
                logger.error("Failed to parse ws message: {}", exc)

        def _runner():
            # Reconnect loop with longer timeout
            websocket.setdefaulttimeout(30)
            logger.info("WebSocket thread started, connecting to {}", self.url)
            while not self._stop:
                self.ws = websocket.WebSocketApp(
                    self.url,
                    header=[f"{k}: {v}" for k, v in headers.items()],
                    on_open=_on_open,
                    on_error=_on_error,
                    on_close=_on_close,
                    on_message=_on_message,
                )
                try:
                    logger.debug("Starting run_forever...")
                    self.ws.run_forever(
                        ping_interval=self.heartbeat_seconds,
                        ping_timeout=max(5, int(self.heartbeat_seconds / 2)),
                    )
                    logger.debug("run_forever ended")
                except Exception as exc:  # pragma: no cover
                    self.connected = False
                    logger.error("WebSocket run error: {}", exc)
                    import traceback
                    logger.debug("Full traceback: {}", traceback.format_exc())

                if self._stop:
                    break
                logger.info("Reconnecting WebSocket in {:.1f}s...", self._reconnect_delay_s)
                time.sleep(self._reconnect_delay_s)

        self.ws_thread = threading.Thread(target=_runner, daemon=True)
        self.ws_thread.start()

    def send_json(self, payload: dict):
        if self.disabled:
            return
        if not self.ws or not self.connected:
            return
        try:
            self.ws.send(json.dumps(payload))
        except Exception as exc:
            # Throttle noisy errors (e.g., backend down) to once every ~10s
            now = time.time()
            if now - self._last_send_error_log_s > 10:
                logger.error("Failed to send ws message: {}", exc)
                self._last_send_error_log_s = now
            self.connected = False

    # Backwards-compatible helper
    def send_event(self, event_type: str, data: dict):
        self.send_json({"type": event_type, "data": data})

    def close(self):
        self._stop = True
        if self.ws:
            self.ws.close()
        if self.ws_thread and self.ws_thread.is_alive():
            self.ws_thread.join(timeout=2)
