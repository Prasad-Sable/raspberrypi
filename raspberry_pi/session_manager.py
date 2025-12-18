import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from loguru import logger

from config import SESSION_DIR, SESSION_PREFIX


def _timestamp() -> str:
    return datetime.utcnow().strftime("%Y%m%d_%H%M%S")


class SessionManager:
    """Lightweight session state tracked locally and shared with backend."""

    def __init__(self, output_dir: Path = SESSION_DIR):
        self.output_dir = output_dir
        self.session_id: Optional[str] = None
        self.driver_id: Optional[str] = None
        self.events: List[Dict] = []
        self.started_at: Optional[str] = None
        self.active = False

    def start(self, driver_id: str) -> str:
        self.session_id = f"{SESSION_PREFIX}_{_timestamp()}"
        self.driver_id = driver_id
        self.started_at = datetime.utcnow().isoformat()
        self.events = []
        self.active = True
        logger.info("Session started: {} for driver {}", self.session_id, driver_id)
        self._persist()
        return self.session_id

    def log_event(self, event_type: str, payload: Optional[Dict] = None) -> None:
        if not self.active:
            logger.warning("Ignoring event %s because no active session", event_type)
            return

        event = {
            "ts": datetime.utcnow().isoformat(),
            "type": event_type,
            "payload": payload or {},
        }
        self.events.append(event)
        logger.debug("Event logged: %s", event)
        self._persist()

    def end(self) -> None:
        if not self.active:
            return
        self.active = False
        logger.info("Session ended: %s", self.session_id)
        self._persist()

    def status(self) -> Dict:
        return {
            "active": self.active,
            "session_id": self.session_id,
            "driver_id": self.driver_id,
            "started_at": self.started_at,
            "events": self.events[-10:],  # tail for quick inspection
        }

    def _persist(self) -> None:
        if not self.session_id:
            return
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / f"{self.session_id}.json"
        data = {
            "session_id": self.session_id,
            "driver_id": self.driver_id,
            "started_at": self.started_at,
            "active": self.active,
            "events": self.events,
        }
        path.write_text(json.dumps(data, indent=2))
        logger.debug("Session persisted to %s", path)

