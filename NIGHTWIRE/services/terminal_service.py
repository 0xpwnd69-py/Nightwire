import os
import re
from typing import Any, Dict, Optional
from ..core.adb_manager import ADBManager, ADBError
from ..validation import valid_serial

class TerminalService:
    def __init__(self, adb: ADBManager):
        self.adb = adb

    def execute_command(
        self,
        serial: str,
        command: str,
        cwd: str = "/sdcard",
        timeout: int = 25
    ) -> Dict[str, Any]:
        s = valid_serial(serial)
        cmd_clean = command.strip()
        if not cmd_clean:
            return {
                "ok": True,
                "stdout": "",
                "stderr": "",
                "returncode": 0,
                "cwd": cwd or "/sdcard"
            }

        safe_cwd = cwd.strip() if cwd and cwd.strip() else "/sdcard"

        # Handle 'cd' navigation specially
        if cmd_clean == "cd" or cmd_clean.startswith("cd "):
            target = cmd_clean[3:].strip() if cmd_clean.startswith("cd ") else ""
            if not target or target == "~":
                target = "/sdcard"

            # Check if directory exists and resolve absolute path
            # Escape quotes safely
            target_escaped = target.replace("'", "'\\''")
            safe_cwd_escaped = safe_cwd.replace("'", "'\\''")
            check_script = f"cd '{safe_cwd_escaped}' 2>/dev/null && cd '{target_escaped}' 2>/dev/null && pwd"
            try:
                out = self.adb.shell(s, ["sh", "-c", check_script], timeout=10)
                lines = [l.strip() for l in out.splitlines() if l.strip().startswith("/")]
                resolved_dir = lines[-1] if lines else safe_cwd
                return {
                    "ok": True,
                    "stdout": f"[cwd -> {resolved_dir}]",
                    "stderr": "",
                    "returncode": 0,
                    "cwd": resolved_dir
                }
            except ADBError:
                return {
                    "ok": False,
                    "stdout": "",
                    "stderr": f"cd: {target}: No such file or directory",
                    "returncode": 1,
                    "cwd": safe_cwd
                }

        # Run arbitrary Linux / Termux commands inside the current working directory
        safe_cwd_escaped = safe_cwd.replace("'", "'\\''")
        shell_script = f"cd '{safe_cwd_escaped}' && {cmd_clean}"

        try:
            code, stdout, stderr = self.adb.run_raw(
                ["-s", s, "shell", "sh", "-c", shell_script],
                timeout=timeout
            )
            
            # Detect if cwd changed inside compound command (e.g. 'cd /data/local/tmp && ls')
            new_cwd = safe_cwd
            if "cd " in cmd_clean:
                try:
                    pwd_script = f"cd '{safe_cwd_escaped}' && {cmd_clean} >/dev/null 2>&1; pwd"
                    pwd_out = self.adb.shell(s, ["sh", "-c", pwd_script], timeout=6)
                    lines = [l.strip() for l in pwd_out.splitlines() if l.strip().startswith("/")]
                    if lines:
                        new_cwd = lines[-1]
                except Exception:
                    pass

            return {
                "ok": code == 0,
                "stdout": stdout or "",
                "stderr": stderr or "",
                "returncode": code,
                "cwd": new_cwd
            }
        except ADBError as e:
            return {
                "ok": False,
                "stdout": getattr(e, "stdout", "") or "",
                "stderr": getattr(e, "stderr", "") or str(e),
                "returncode": getattr(e, "returncode", -1),
                "cwd": safe_cwd
            }
