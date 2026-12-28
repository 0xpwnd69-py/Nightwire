import re
from typing import Any, Dict, List, Optional
from ..core.adb_manager import ADBManager
from ..validation import valid_serial

LOGCAT_REGEX = re.compile(r"^(\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d+)\s+(\d+)\s+(\d+)\s+([VDIWEFA])\s+([^:]+): ?(.*)$")
TRUNCATION_MARKER = re.compile(r"\.\.\. \[Output truncated at \d+ characters\]")

class LogcatService:
    def __init__(self, adb: ADBManager):
        self.adb = adb

    def read_logcat(
        self,
        serial: str,
        limit: int = 250,
        level_filter: Optional[str] = None,
        tag_filter: Optional[str] = None,
        search_query: Optional[str] = None
    ) -> Dict[str, Any]:
        s = valid_serial(serial)
        lim = min(max(int(limit), 20), 2000)
        
        cmd = ["-s", s, "logcat", "-d", "-v", "threadtime", "-t", str(lim)]
        
        # Priority filter format: Tag:Priority or *:Priority
        if level_filter and level_filter.upper() in ("V", "D", "I", "W", "E", "F"):
            lvl = level_filter.upper()
            if tag_filter:
                cmd.append(f"{tag_filter}:{lvl}")
                cmd.append("*:S")
            else:
                cmd.append(f"*:{lvl}")
        elif tag_filter:
            cmd.append(f"{tag_filter}:V")
            cmd.append("*:S")

        raw_output = self.adb.run(cmd, timeout=25)
        
        lines = raw_output.splitlines()
        truncated = bool(lines and TRUNCATION_MARKER.fullmatch(lines[-1]))
        if truncated:
            # The output cap may have stopped in the middle of the final event.
            lines = lines[:-2]
        entries = []
        q = search_query.lower() if search_query else None

        for line in lines:
            if not line.strip() or line.startswith(("--------- beginning of", "--------- switch to")):
                continue

            if q and q not in line.lower():
                continue

            m = LOGCAT_REGEX.match(line)
            if m:
                entries.append({
                    "time": m.group(1),
                    "pid": m.group(2),
                    "tid": m.group(3),
                    "level": m.group(4),
                    "tag": m.group(5).strip(),
                    "message": m.group(6)
                })
            else:
                entries.append({
                    "time": "",
                    "pid": "",
                    "tid": "",
                    "level": "I",
                    "tag": "system",
                    "message": line
                })

        return {
            "entries": entries[-lim:],
            "count": len(entries),
            "truncated": truncated,
            "raw": raw_output[:30000]
        }

    def clear_buffer(self, serial: str) -> str:
        s = valid_serial(serial)
        self.adb.run(["-s", s, "logcat", "-c"], timeout=10)
        return "Logcat ring-buffer cleared."
