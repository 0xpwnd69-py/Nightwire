import re
from typing import Any, Dict
from ..core.adb_manager import ADBManager, ADBError
from .battery import parse_battery_dumpsys
from .storage import parse_df_output

class DeviceInfoService:
    def __init__(self, adb: ADBManager):
        self.adb = adb

    def get_full_info(self, serial: str) -> Dict[str, Any]:
        def safe_shell(args, timeout=8):
            try:
                return self.adb.shell(serial, args, timeout=timeout)
            except ADBError as e:
                return f"Unavailable: {e}"

        # 1. Properties
        props_raw = safe_shell(["getprop"])
        props = {}
        for line in props_raw.splitlines():
            # Format: [ro.product.model]: [Pixel 7]
            m = re.match(r"^\[(.*?)\]:\s*\[(.*?)\]", line.strip())
            if m:
                props[m.group(1)] = m.group(2)

        model = props.get("ro.product.model") or props.get("ro.product.name") or "Unknown Model"
        manufacturer = props.get("ro.product.manufacturer") or "Unknown"
        android_ver = props.get("ro.build.version.release") or "Unknown"
        sdk_ver = props.get("ro.build.version.sdk") or "Unknown"
        security_patch = props.get("ro.build.version.security_patch") or "Unavailable"
        fingerprint = props.get("ro.build.fingerprint") or "Unavailable"
        cpu_abi = props.get("ro.product.cpu.abi") or "Unavailable"
        device_brand = props.get("ro.product.brand") or manufacturer

        # 2. Battery
        battery_raw = safe_shell(["dumpsys", "battery"])
        battery_parsed = parse_battery_dumpsys(battery_raw)

        # 3. Storage
        df_raw = safe_shell(["df", "-h", "/data", "/sdcard"])
        storage_parsed = parse_df_output(df_raw)

        # 4. Memory (/proc/meminfo)
        meminfo_raw = safe_shell(["cat", "/proc/meminfo"])
        mem_total = "Unavailable"
        mem_free = "Unavailable"
        mem_avail = "Unavailable"
        for line in meminfo_raw.splitlines():
            if line.startswith("MemTotal:"):
                mem_total = line.split(":", 1)[1].strip()
            elif line.startswith("MemFree:"):
                mem_free = line.split(":", 1)[1].strip()
            elif line.startswith("MemAvailable:"):
                mem_avail = line.split(":", 1)[1].strip()

        # 5. Screen Resolution & Density
        screen_raw = safe_shell(["wm", "size"])
        density_raw = safe_shell(["wm", "density"])
        screen_res = screen_raw.replace("Physical size:", "").strip() if "Physical size:" in screen_raw else screen_raw
        screen_density = density_raw.replace("Physical density:", "").strip() if "Physical density:" in density_raw else density_raw

        # 6. Uptime
        uptime_raw = safe_shell(["cat", "/proc/uptime"])
        uptime_str = "Unavailable"
        try:
            up_sec = float(uptime_raw.split()[0])
            hours = int(up_sec // 3600)
            minutes = int((up_sec % 3600) // 60)
            uptime_str = f"{hours}h {minutes}m ({int(up_sec)}s)"
        except Exception:
            pass

        # 7. Wi-Fi status
        wifi_raw = safe_shell(["cmd", "wifi", "status"])

        # 8. Package counts
        pkgs_3rd_raw = safe_shell(["pm", "list", "packages", "-3"])
        user_pkg_count = len([p for p in pkgs_3rd_raw.splitlines() if p.startswith("package:")])

        return {
            "serial": serial,
            "model": model,
            "manufacturer": manufacturer,
            "brand": device_brand,
            "android_version": android_ver,
            "sdk_version": sdk_ver,
            "security_patch": security_patch,
            "fingerprint": fingerprint,
            "cpu_abi": cpu_abi,
            "screen_resolution": screen_res,
            "screen_density": screen_density,
            "uptime": uptime_str,
            "battery": battery_parsed,
            "storage": storage_parsed,
            "memory": {
                "total": mem_total,
                "free": mem_free,
                "available": mem_avail,
                "raw": meminfo_raw[:1000]
            },
            "wifi_status": wifi_raw[:800],
            "user_packages_count": user_pkg_count,
            "properties": {
                "ro.product.model": model,
                "ro.product.manufacturer": manufacturer,
                "ro.build.version.release": android_ver,
                "ro.build.version.sdk": sdk_ver,
                "ro.build.fingerprint": fingerprint,
                "ro.product.cpu.abi": cpu_abi
            }
        }
