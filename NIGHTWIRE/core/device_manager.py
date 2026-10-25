import threading
import time
from typing import Any, Dict, List, Optional
from ..database.repositories import DeviceProfileRepository
from .adb_manager import ADBManager, ADBError
from .event_manager import event_bus

class DeviceManager:
    def __init__(self, adb_manager: ADBManager):
        self.adb = adb_manager
        self._lock = threading.Lock()
        self._selected_serial: Optional[str] = None
        self._info_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_ttl = 8.0  # seconds

    def get_selected_serial(self) -> Optional[str]:
        with self._lock:
            return self._selected_serial

    def set_selected_serial(self, serial: Optional[str]) -> None:
        with self._lock:
            self._selected_serial = serial

    def resolve_target(self, explicit_serial: Optional[str] = None) -> str:
        with self._lock:
            serial_to_use = explicit_serial or self._selected_serial
        resolved = self.adb.target(serial_to_use)
        with self._lock:
            if not self._selected_serial:
                self._selected_serial = resolved
        return resolved

    def refresh_devices(self) -> List[Dict[str, Any]]:
        devices = self.adb.devices()
        profiles = {p["serial"]: p for p in DeviceProfileRepository.list_profiles()}
        
        enriched = []
        for d in devices:
            serial = d["serial"]
            prof = profiles.get(serial, {})
            item = {
                "serial": serial,
                "state": d["state"],
                "details": d["details"],
                "model": prof.get("model") or d.get("model", "Unknown"),
                "manufacturer": prof.get("manufacturer") or "Unknown",
                "android_version": prof.get("android_version") or "Unknown",
                "sdk_version": prof.get("sdk_version") or "Unknown",
                "nickname": prof.get("nickname") or "",
                "is_selected": (serial == self.get_selected_serial())
            }
            # Auto-save or update profile when authorized
            if d["state"] == "device":
                ip_match = None
                port_match = None
                if ":" in serial:
                    parts = serial.split(":")
                    ip_match = parts[0]
                    try:
                        port_match = int(parts[1])
                    except Exception:
                        pass
                DeviceProfileRepository.upsert_profile(
                    serial=serial,
                    model=item["model"] if item["model"] != "Unknown" else None,
                    ip=ip_match,
                    port=port_match
                )
            enriched.append(item)
            
        with self._lock:
            if not self._selected_serial and enriched:
                authorized = [x for x in enriched if x["state"] == "device"]
                if authorized:
                    self._selected_serial = authorized[0]["serial"]
                    authorized[0]["is_selected"] = True

        return enriched

    def get_cached_info(self, serial: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            cached = self._info_cache.get(serial)
            if cached and (time.time() - cached["cached_at"]) < self._cache_ttl:
                return cached["data"]
        return None

    def set_cached_info(self, serial: str, data: Dict[str, Any]) -> None:
        with self._lock:
            self._info_cache[serial] = {
                "cached_at": time.time(),
                "data": data
            }

    def clear_cache(self, serial: Optional[str] = None) -> None:
        with self._lock:
            if serial:
                self._info_cache.pop(serial, None)
            else:
                self._info_cache.clear()
