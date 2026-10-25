import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from ..core.adb_manager import ADBManager, ADBError
from ..database.repositories import CaptureRepository
from ..validation import valid_serial

class ScreenCaptureService:
    def __init__(self, adb: ADBManager, capture_dir: Path):
        self.adb = adb
        self.capture_dir = capture_dir
        self.capture_dir.mkdir(parents=True, exist_ok=True)

    def capture_screenshot(self, serial: str) -> Dict[str, Any]:
        s = valid_serial(serial)
        ts = time.strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{ts}.png"
        remote_path = f"/sdcard/{filename}"
        local_path = self.capture_dir / filename

        # Take screenshot on device
        self.adb.shell(s, ["screencap", "-p", remote_path], timeout=20)
        try:
            self.adb.run(["-s", s, "pull", remote_path, str(local_path)], timeout=30)
        finally:
            try:
                self.adb.shell(s, ["rm", "-f", remote_path], timeout=5)
            except Exception:
                pass

        if not local_path.is_file():
            raise ADBError("Screenshot capture failed: local file was not created.")

        size = local_path.stat().st_size
        cid = CaptureRepository.add_capture(
            capture_type="screenshot",
            filename=filename,
            filepath=str(local_path.resolve()),
            filesize=size,
            duration_seconds=0.0,
            serial=s
        )

        return {
            "id": cid,
            "filename": filename,
            "filepath": str(local_path.resolve()),
            "filesize": size,
            "download_url": f"/api/download?path={str(local_path.resolve())}",
            "view_url": f"/api/captures/view/{filename}",
            "timestamp": ts
        }

    def record_screen(self, serial: str, seconds: int = 30) -> Dict[str, Any]:
        s = valid_serial(serial)
        sec = int(seconds)
        if not 1 <= sec <= 180:
            raise ValueError("Recording duration must be between 1 and 180 seconds.")

        ts = time.strftime("%Y%m%d_%H%M%S")
        filename = f"screenrecord_{ts}.mp4"
        remote_path = f"/sdcard/{filename}"
        local_path = self.capture_dir / filename

        # screenrecord timeout margin
        try:
            self.adb.shell(s, ["screenrecord", "--time-limit", str(sec), remote_path], timeout=sec + 20)
            self.adb.run(["-s", s, "pull", remote_path, str(local_path)], timeout=60)
        finally:
            try:
                self.adb.shell(s, ["rm", "-f", remote_path], timeout=5)
            except Exception:
                pass

        if not local_path.is_file():
            raise ADBError("Screen recording failed: destination MP4 file was not created.")

        size = local_path.stat().st_size
        cid = CaptureRepository.add_capture(
            capture_type="recording",
            filename=filename,
            filepath=str(local_path.resolve()),
            filesize=size,
            duration_seconds=float(sec),
            serial=s
        )

        return {
            "id": cid,
            "filename": filename,
            "filepath": str(local_path.resolve()),
            "filesize": size,
            "duration_seconds": sec,
            "download_url": f"/api/download?path={str(local_path.resolve())}",
            "view_url": f"/api/captures/view/{filename}",
            "timestamp": ts
        }

    def list_captures(self, limit: int = 50) -> List[Dict[str, Any]]:
        records = CaptureRepository.list_captures(limit=limit)
        items = []
        for r in records:
            p = Path(r["filepath"])
            exists = p.is_file()
            items.append({
                "id": r["id"],
                "capture_type": r["capture_type"],
                "filename": r["filename"],
                "filepath": r["filepath"],
                "filesize": r["filesize"],
                "duration_seconds": r["duration_seconds"],
                "serial": r["serial"],
                "created_at": r["created_at"],
                "exists": exists,
                "view_url": f"/api/captures/view/{r['filename']}" if exists else None,
                "download_url": f"/api/download?path={r['filepath']}" if exists else None
            })
        return items

    def delete_capture(self, capture_id: str) -> bool:
        filepath = CaptureRepository.delete_capture(capture_id)
        if filepath:
            p = Path(filepath)
            if p.is_file():
                try:
                    p.unlink()
                except Exception:
                    pass
            return True
        return False
