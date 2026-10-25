import csv
import io
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from ..database.repositories import ActionRepository

class ExportManagerService:
    def __init__(self, export_dir: Path):
        self.export_dir = export_dir
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def export_actions(self, format_type: str = "json") -> Dict[str, Any]:
        actions = ActionRepository.list_actions(limit=500)
        ts = time.strftime("%Y%m%d_%H%M%S")

        if format_type.lower() == "csv":
            filename = f"nightwire_actions_{ts}.csv"
            dest = self.export_dir / filename
            with open(dest, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Action Name", "Target Device", "Status", "Start Time", "Duration (ms)", "Result", "Error Details"])
                for a in actions:
                    writer.writerow([
                        a["id"],
                        a["action_name"],
                        a["target_device"] or "",
                        a["status"],
                        a["start_time"],
                        a["duration_ms"],
                        (a["result"] or "")[:200],
                        (a["error_details"] or "")[:200]
                    ])
        else:
            filename = f"nightwire_actions_{ts}.json"
            dest = self.export_dir / filename
            dest.write_text(json.dumps(actions, indent=2, ensure_ascii=False), encoding="utf-8")

        return {
            "filename": filename,
            "filepath": str(dest.resolve()),
            "count": len(actions),
            "download_url": f"/api/download?path={str(dest.resolve())}"
        }

    def export_packages(self, packages: List[str], format_type: str = "json") -> Dict[str, Any]:
        ts = time.strftime("%Y%m%d_%H%M%S")
        if format_type.lower() == "txt":
            filename = f"packages_{ts}.txt"
            dest = self.export_dir / filename
            dest.write_text("\n".join(packages), encoding="utf-8")
        elif format_type.lower() == "csv":
            filename = f"packages_{ts}.csv"
            dest = self.export_dir / filename
            with open(dest, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Package Name"])
                for p in packages:
                    writer.writerow([p])
        else:
            filename = f"packages_{ts}.json"
            dest = self.export_dir / filename
            dest.write_text(json.dumps({"packages": packages, "count": len(packages)}, indent=2), encoding="utf-8")

        return {
            "filename": filename,
            "filepath": str(dest.resolve()),
            "count": len(packages),
            "download_url": f"/api/download?path={str(dest.resolve())}"
        }

    def export_diagnostics(self, report: Dict[str, Any], format_type: str = "json") -> Dict[str, Any]:
        ts = time.strftime("%Y%m%d_%H%M%S")
        if format_type.lower() == "txt":
            filename = f"diagnostic_report_{ts}.txt"
            dest = self.export_dir / filename
            lines = [
                f"NIGHTWIRE DIAGNOSTIC REPORT - {report.get('timestamp')}",
                f"Overall Status: {report.get('overall_status')}",
                f"Target Device: {report.get('target_device')}",
                "=" * 60,
                ""
            ]
            for c in report.get("checks", []):
                lines.append(f"[{c.get('status')}] {c.get('check')}: {c.get('summary')}")
                if c.get("details"):
                    lines.append(f"  Details: {c.get('details')}")
                if c.get("recovery"):
                    lines.append(f"  Recommendation: {c.get('recovery')}")
                lines.append("")
            dest.write_text("\n".join(lines), encoding="utf-8")
        else:
            filename = f"diagnostic_report_{ts}.json"
            dest = self.export_dir / filename
            dest.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

        return {
            "filename": filename,
            "filepath": str(dest.resolve()),
            "download_url": f"/api/download?path={str(dest.resolve())}"
        }
