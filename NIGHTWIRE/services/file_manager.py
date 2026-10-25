import os
import re
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional
from ..core.adb_manager import ADBManager, ADBError
from ..validation import valid_shared_path, sanitize_filename

def format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"

class FileManagerService:
    def __init__(self, adb: ADBManager, download_dir: Path):
        self.adb = adb
        self.download_dir = download_dir
        self.download_dir.mkdir(parents=True, exist_ok=True)

    def list_directory(self, serial: str, remote_path: str = "/sdcard/Download") -> Dict[str, Any]:
        path = valid_shared_path(remote_path)
        output = self.adb.shell(serial, ["ls", "-la", path], timeout=15)
        
        entries = []
        for line in output.splitlines():
            line = line.strip()
            if not line or line.startswith("total "):
                continue
            # ls -la format in Android toolbox / toybox:
            # drwxrwx---  2 root everybody 4096 2026-03-12 10:14 Download
            # or: -rw-rw---- 1 root everybody 1024 2026-03-12 10:14 file.txt
            parts = line.split()
            if len(parts) >= 8:
                perms = parts[0]
                is_dir = perms.startswith("d")
                try:
                    size_bytes = int(parts[4])
                except ValueError:
                    size_bytes = 0
                
                # filename is everything after the date/time
                date_str = f"{parts[5]} {parts[6]}"
                name = " ".join(parts[7:])
                
                if name in (".", ".."):
                    continue

                full_item_path = str(PurePosixPath(path) / name)
                entries.append({
                    "name": name,
                    "is_dir": is_dir,
                    "permissions": perms,
                    "size_bytes": size_bytes,
                    "size_human": format_bytes(size_bytes) if not is_dir else "—",
                    "modified": date_str,
                    "path": full_item_path
                })

        # Sort: directories first, then alphabetically
        entries.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))

        parent_path = str(PurePosixPath(path).parent)
        can_go_up = path not in ("/sdcard", "/sdcard/") and parent_path.startswith("/sdcard")

        return {
            "current_path": path,
            "parent_path": parent_path if can_go_up else None,
            "can_go_up": can_go_up,
            "entries": entries,
            "count": len(entries)
        }

    def pull_file(self, serial: str, remote_path: str) -> Dict[str, Any]:
        path = valid_shared_path(remote_path)
        filename = sanitize_filename(PurePosixPath(path).name)
        dest = self.download_dir / filename
        
        # Avoid accidental overwrite
        base = dest.stem
        ext = dest.suffix
        counter = 1
        while dest.exists():
            dest = self.download_dir / f"{base}_{counter}{ext}"
            counter += 1

        out = self.adb.run(["-s", serial, "pull", path, str(dest)], timeout=120)
        if not dest.is_file():
            raise ADBError(f"File transfer failed: destination file not found. ADB output: {out}")
        
        size = dest.stat().st_size
        return {
            "message": f"Successfully pulled '{filename}' to PC.",
            "local_path": str(dest.resolve()),
            "filename": dest.name,
            "filesize": size,
            "filesize_human": format_bytes(size),
            "adb_output": out
        }

    def push_file(self, serial: str, local_path: str, remote_dest: str) -> Dict[str, Any]:
        dest_path = valid_shared_path(remote_dest)
        local = Path(local_path).resolve()
        if not local.is_file():
            raise ValueError(f"Local file '{local_path}' does not exist on PC.")
        
        out = self.adb.run(["-s", serial, "push", str(local), dest_path], timeout=120)
        return {
            "message": f"Successfully pushed '{local.name}' to {dest_path}.",
            "adb_output": out
        }

    def make_directory(self, serial: str, remote_path: str) -> str:
        path = valid_shared_path(remote_path)
        return self.adb.shell(serial, ["mkdir", "-p", path], timeout=10)

    def delete_path(self, serial: str, remote_path: str, confirm: bool = False) -> str:
        if not confirm:
            raise ValueError("Explicit confirmation is required to delete files.")
        path = valid_shared_path(remote_path)
        if path in ("/sdcard", "/sdcard/", "/storage/emulated/0", "/storage/emulated/0/"):
            raise ValueError("Root shared storage path cannot be deleted.")
        return self.adb.shell(serial, ["rm", "-rf", path], timeout=15)

    def rename_path(self, serial: str, old_remote_path: str, new_name: str) -> str:
        old_path = valid_shared_path(old_remote_path)
        sanitized_name = sanitize_filename(new_name)
        new_path = str(PurePosixPath(old_path).parent / sanitized_name)
        return self.adb.shell(serial, ["mv", old_path, new_path], timeout=10)
