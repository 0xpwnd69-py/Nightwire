import re
from typing import Any, Dict, Optional, Tuple
from ..core.adb_manager import ADBManager, ADBError
from ..validation import valid_serial

class RemoteControlService:
    def __init__(self, adb: ADBManager):
        self.adb = adb
        self._cached_sizes: Dict[str, Tuple[int, int]] = {}

    def get_screen_size(self, serial: str) -> Tuple[int, int]:
        s = valid_serial(serial)
        if s in self._cached_sizes:
            return self._cached_sizes[s]
        try:
            out = self.adb.shell(s, ["wm", "size"], timeout=5)
            # Physical size: 1080x2400 or Override size: 1080x2400
            m = re.search(r"(\d+)\s*x\s*(\d+)", out)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
                self._cached_sizes[s] = (w, h)
                return (w, h)
        except Exception:
            pass
        return (1080, 2400)

    def get_live_frame(self, serial: str) -> bytes:
        s = valid_serial(serial)
        # 1. Try high-performance direct binary stream via exec-out screencap -p
        try:
            data = self.adb.run_binary(["-s", s, "exec-out", "screencap", "-p"], timeout=8)
            if data and data.startswith(b"\x89PNG\r\n\x1a\n"):
                return data
        except Exception:
            pass

        # 2. Fallback via temporary screencap on device
        temp_remote = "/sdcard/.nightwire_live_frame.png"
        try:
            self.adb.shell(s, ["screencap", "-p", temp_remote], timeout=10)
            data = self.adb.run_binary(["-s", s, "exec-out", "cat", temp_remote], timeout=10)
            if data and data.startswith(b"\x89PNG\r\n\x1a\n"):
                return data
        finally:
            try:
                self.adb.shell(s, ["rm", "-f", temp_remote], timeout=3)
            except Exception:
                pass

        raise ADBError("Unable to capture binary display frame from device.")

    def tap(self, serial: str, x: int, y: int) -> Dict[str, Any]:
        s = valid_serial(serial)
        xi = max(0, int(x))
        yi = max(0, int(y))
        self.adb.shell(s, ["input", "tap", str(xi), str(yi)], timeout=6)
        return {"ok": True, "x": xi, "y": yi}

    def swipe(
        self,
        serial: str,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        duration_ms: int = 300
    ) -> Dict[str, Any]:
        s = valid_serial(serial)
        dur = max(50, min(int(duration_ms), 5000))
        self.adb.shell(
            s,
            ["input", "swipe", str(int(x1)), str(int(y1)), str(int(x2)), str(int(y2)), str(dur)],
            timeout=8
        )
        return {"ok": True, "x1": x1, "y1": y1, "x2": x2, "y2": y2, "duration_ms": dur}

    def keyevent(self, serial: str, keycode: int) -> Dict[str, Any]:
        s = valid_serial(serial)
        code = int(keycode)
        self.adb.shell(s, ["input", "keyevent", str(code)], timeout=5)
        return {"ok": True, "keycode": code}

    def send_text(self, serial: str, text: str) -> Dict[str, Any]:
        s = valid_serial(serial)
        # Spaces in Android input text must be escaped or passed as %s
        clean_text = str(text or "")
        escaped = clean_text.replace(" ", "%s").replace("'", "\\'").replace('"', '\\"')
        self.adb.shell(s, ["input", "text", escaped], timeout=6)
        return {"ok": True, "text": clean_text}
