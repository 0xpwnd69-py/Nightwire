import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from ..core.adb_manager import ADBManager, ADBError
from ..validation import valid_package

class AppManagerService:
    def __init__(self, adb: ADBManager):
        self.adb = adb

    def list_packages(self, serial: str, filter_type: str = "all") -> Dict[str, Any]:
        """filter_type: 'all', 'user' (3rd party), 'system', 'enabled', 'disabled'"""
        flag = []
        if filter_type == "user":
            flag = ["-3"]
        elif filter_type == "system":
            flag = ["-s"]
        elif filter_type == "enabled":
            flag = ["-e"]
        elif filter_type == "disabled":
            flag = ["-d"]

        cmd = ["pm", "list", "packages", *flag]
        output = self.adb.shell(serial, cmd, timeout=25)
        
        packages = []
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                pkg_name = line.replace("package:", "").strip()
                if pkg_name:
                    packages.append(pkg_name)
                    
        packages.sort()
        return {
            "packages": packages,
            "count": len(packages),
            "filter": filter_type
        }

    def list_launchables(self, serial: str) -> List[Dict[str, str]]:
        output = self.adb.shell(
            serial,
            ["cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER"],
            timeout=20
        )
        activities = []
        for line in output.splitlines():
            line = line.strip()
            if "/" in line and not line.startswith("Activity"):
                parts = line.split("/", 1)
                pkg = parts[0].strip()
                act = parts[1].strip()
                activities.append({
                    "package": pkg,
                    "activity": act,
                    "target": f"{pkg}/{act}"
                })
        activities.sort(key=lambda x: x["package"])
        return activities

    def get_package_info(self, serial: str, package_name: str) -> Dict[str, Any]:
        pkg = valid_package(package_name)
        output = self.adb.shell(serial, ["dumpsys", "package", pkg], timeout=15)
        
        version_name = "Unknown"
        version_code = "Unknown"
        target_sdk = "Unknown"
        min_sdk = "Unknown"
        installer = "Unknown"

        for line in output.splitlines():
            line = line.strip()
            if line.startswith("versionName="):
                version_name = line.split("=", 1)[1]
            elif line.startswith("versionCode="):
                version_code = line.split("=", 1)[1].split()[0]
            elif line.startswith("targetSdk="):
                target_sdk = line.split("=", 1)[1]
            elif line.startswith("minSdk="):
                min_sdk = line.split("=", 1)[1]
            elif line.startswith("installerPackageName="):
                installer = line.split("=", 1)[1]

        return {
            "package": pkg,
            "version_name": version_name,
            "version_code": version_code,
            "target_sdk": target_sdk,
            "min_sdk": min_sdk,
            "installer": installer,
            "raw_snippet": output[:1500]
        }

    def launch(self, serial: str, package_name: str) -> str:
        pkg = valid_package(package_name)
        res = self.adb.shell(serial, ["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=20)
        if "No activities found to run" in res:
            raise ADBError(f"No launchable main activity found for package '{pkg}'.")
        return f"App launched: {pkg}\n{res}".strip()

    def force_stop(self, serial: str, package_name: str, confirm: bool = False) -> str:
        if not confirm:
            raise ValueError("Confirmation required to force-stop application.")
        pkg = valid_package(package_name)
        self.adb.shell(serial, ["am", "force-stop", pkg], timeout=15)
        return f"Force-stopped {pkg}."

    def install_apk(self, serial: str, local_apk_path: str, confirm: bool = False) -> Dict[str, Any]:
        if not confirm:
            raise ValueError("Confirmation required to install APK.")
        apk = Path(local_apk_path).resolve()
        if not apk.is_file():
            raise ValueError(f"APK file '{local_apk_path}' does not exist on PC.")
        if apk.suffix.lower() != ".apk":
            raise ValueError("Target file must have a .apk extension.")
        
        size_mb = apk.stat().st_size / (1024 * 1024)
        out = self.adb.run(["-s", serial, "install", "-r", str(apk)], timeout=180)
        
        if "Success" not in out:
            raise ADBError(f"APK Installation did not succeed:\n{out}")
        
        return {
            "message": f"Successfully installed {apk.name} ({size_mb:.2f} MB)",
            "output": out
        }

    def uninstall_package(self, serial: str, package_name: str, keep_data: bool = False, confirm: bool = False) -> Dict[str, Any]:
        if not confirm:
            raise ValueError("Confirmation required to uninstall application.")
        pkg = valid_package(package_name)
        cmd = ["-s", serial, "uninstall"]
        if keep_data:
            cmd.append("-k")
        cmd.append(pkg)
        
        out = self.adb.run(cmd, timeout=60)
        if "Success" not in out:
            raise ADBError(f"Uninstall failed for {pkg}:\n{out}")
            
        return {
            "message": f"Successfully uninstalled {pkg}.",
            "output": out
        }

    def open_settings_page(self, serial: str, page_key: str = "settings") -> str:
        allowed = {
            "settings": "android.settings.SETTINGS",
            "wifi": "android.settings.WIFI_SETTINGS",
            "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
            "display": "android.settings.DISPLAY_SETTINGS",
            "developer": "android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
            "apps": "android.settings.APPLICATION_SETTINGS",
            "battery": "android.settings.BATTERY_SAVER_SETTINGS",
            "storage": "android.settings.INTERNAL_STORAGE_SETTINGS",
            "date": "android.settings.DATE_SETTINGS",
            "sound": "android.settings.SOUND_SETTINGS"
        }
        action = allowed.get(page_key)
        if not action:
            raise ValueError(f"Unsupported settings page key '{page_key}'.")
        return self.adb.shell(serial, ["am", "start", "-a", action], timeout=15)
