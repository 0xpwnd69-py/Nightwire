import threading
import time
from typing import Any, Dict, List, Optional

class EventManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(EventManager, cls).__new__(cls)
                cls._instance._events = []
                cls._instance._max_events = 200
                cls._instance._seq = 0
            return cls._instance

    def emit(self, event_type: str, title: str, message: str = "", severity: str = "info", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._lock:
            self._seq += 1
            evt = {
                "id": self._seq,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "epoch": time.time(),
                "type": event_type,
                "title": title,
                "message": message,
                "severity": severity,
                "data": data or {}
            }
            self._events.append(evt)
            if len(self._events) > self._max_events:
                self._events.pop(0)
            return evt

    def get_events(self, since_id: int = 0, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            if since_id <= 0:
                return list(self._events[-limit:])
            filtered = [e for e in self._events if e["id"] > since_id]
            return filtered[:limit]

    def clear(self) -> None:
        with self._lock:
            self._events.clear()

event_bus = EventManager()
