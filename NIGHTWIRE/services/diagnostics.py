import socket
import time
from typing import Any, Dict, List, Optional
from ..core.adb_manager import ADBManager, ADBError
from ..core.error_handler import explain_error
from ..validation import valid_private_ipv4, valid_port

class DiagnosticsService:
    def __init__(self, adb: ADBManager):
        self.adb = adb

    def run_system_diagnostics(self, active_serial: Optional[str] = None) -> Dict[str, Any]:
        results: List[Dict[str, Any]] = []

        # Check 1: ADB executable
        try:
            exe = self.adb.executable()
            vinfo = self.adb.version_info()
            results.append({
                "check": "ADB Executable",
                "status": "PASS",
                "summary": vinfo.get("version_line", "ADB Available"),
                "details": f"Path: {exe}"
            })
        except ADBError as e:
            exp = explain_error(str(e))
            results.append({
                "check": "ADB Executable",
                "status": "FAIL",
                "summary": exp["title"],
                "details": exp["reason"],
                "recovery": exp["recovery"]
            })
            return {"overall_status": "FAIL", "checks": results, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}

        # Check 2: Connected devices
        try:
            devs = self.adb.devices()
            authorized = [d for d in devs if d["state"] == "device"]
            unauth = [d for d in devs if d["state"] == "unauthorized"]
            offline = [d for d in devs if d["state"] == "offline"]

            if authorized:
                results.append({
                    "check": "Device Connectivity",
                    "status": "PASS",
                    "summary": f"{len(authorized)} authorized device(s) connected",
                    "details": ", ".join(f"{d['serial']} ({d.get('model', 'device')})" for d in authorized)
                })
            elif unauth:
                exp = explain_error("unauthorized")
                results.append({
                    "check": "Device Connectivity",
                    "status": "WARN",
                    "summary": "Connected device is UNAUTHORIZED",
                    "details": exp["reason"],
                    "recovery": exp["recovery"]
                })
            elif offline:
                exp = explain_error("offline")
                results.append({
                    "check": "Device Connectivity",
                    "status": "WARN",
                    "summary": "Connected device is OFFLINE",
                    "details": exp["reason"],
                    "recovery": exp["recovery"]
                })
            else:
                results.append({
                    "check": "Device Connectivity",
                    "status": "WARN",
                    "summary": "No devices connected",
                    "details": "Connect via Wireless ADB or USB to start managing your Android device.",
                    "recovery": "Open Developer Options on your phone, enable Wireless Debugging, and click Pair / Connect."
                })
        except ADBError as e:
            results.append({
                "check": "Device Connectivity",
                "status": "FAIL",
                "summary": "Failed to query devices",
                "details": str(e)
            })

        # Check 3: Selected device responsiveness (if authorized)
        target = None
        try:
            target = self.adb.target(active_serial)
        except ADBError:
            pass

        if target:
            # Latency check
            t0 = time.time()
            try:
                res = self.adb.shell(target, ["echo", "pong"], timeout=5)
                ping_ms = int((time.time() - t0) * 1000)
                results.append({
                    "check": "Device Latency & Shell",
                    "status": "PASS",
                    "summary": f"Shell responsive ({ping_ms}ms roundtrip)",
                    "details": f"Target serial: {target}"
                })
            except ADBError as e:
                results.append({
                    "check": "Device Latency & Shell",
                    "status": "FAIL",
                    "summary": "Shell communication failed",
                    "details": str(e)
                })

            # Battery health check
            try:
                batt_raw = self.adb.shell(target, ["dumpsys", "battery"], timeout=5)
                if "level:" in batt_raw:
                    results.append({
                        "check": "Battery Status",
                        "status": "PASS",
                        "summary": "Battery telemetry accessible",
                        "details": batt_raw.strip()
                    })
            except ADBError:
                pass

            # Shared storage check
            try:
                df_raw = self.adb.shell(target, ["df", "-h", "/sdcard"], timeout=5)
                results.append({
                    "check": "Shared Storage (/sdcard)",
                    "status": "PASS",
                    "summary": "Accessible",
                    "details": df_raw.strip()
                })
            except ADBError as e:
                results.append({
                    "check": "Shared Storage (/sdcard)",
                    "status": "WARN",
                    "summary": "Could not inspect /sdcard",
                    "details": str(e)
                })

        overall = "PASS"
        if any(r["status"] == "FAIL" for r in results):
            overall = "FAIL"
        elif any(r["status"] == "WARN" for r in results):
            overall = "WARN"

        return {
            "overall_status": overall,
            "target_device": target,
            "checks": results,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

    def tcp_probe(self, host: str, port: Any) -> Dict[str, Any]:
        h = valid_private_ipv4(host)
        p = valid_port(port)
        t0 = time.time()
        with socket.create_connection((h, p), timeout=3.0):
            ms = int((time.time() - t0) * 1000)
            return {
                "ok": True,
                "message": f"TCP connection established to {h}:{p} in {ms}ms.",
                "latency_ms": ms
            }
