import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from .core.adb_manager import ADBManager, ADBError, SAFE_SHELL_COMMANDS
from .validation import valid_host, valid_port, valid_pairing_code, valid_package, valid_shared_path

SAFE_SHELL = SAFE_SHELL_COMMANDS

class ADB(ADBManager):
    """
    Direct backward-compatible ADB class providing legacy methods
    integrated with OMEGA core ADBManager.
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)

    def run(self, args: List[str], timeout: Optional[int] = None, input_text: Optional[str] = None) -> str:
        # Explicitly invoke subprocess.run here so unittest mocks targeting NIGHTWIRE.adb.subprocess.run work
        cmd = [self.executable(), *[str(a) for a in args]]
        to = timeout or self.timeout
        try:
            res = subprocess.run(
                cmd,
                input=input_text,
                text=True,
                capture_output=True,
                timeout=to,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
        except subprocess.TimeoutExpired as exc:
            partial_out = (exc.stdout or "") if hasattr(exc, "stdout") else ""
            partial_err = (exc.stderr or "") if hasattr(exc, "stderr") else ""
            raise ADBError(
                f"ADB command timed out after {to} seconds: {' '.join(args[:4])}",
                stderr=partial_err,
                stdout=partial_out,
                returncode=-99
            )
        except OSError as exc:
            raise ADBError(f"Could not start ADB: {exc}")

        merged = ((res.stdout or "") + (("\n" + res.stderr) if res.stderr else "")).strip()
        if res.returncode != 0:
            raise ADBError(merged or f"ADB exited with code {res.returncode}", stderr=res.stderr or "", stdout=res.stdout or "", returncode=res.returncode)
        if len(merged) > self.output_limit:
            return merged[:self.output_limit]
        return merged

    def version(self) -> str:
        return self.run(["version"])

    def info(self, serial: str) -> Dict[str, Any]:
        def get(args):
            try:
                return self.shell(serial, args, timeout=8)
            except ADBError as e:
                return f"Unavailable: {e}"
        props = {}
        for key in (
            "ro.product.model", "ro.build.version.release", "ro.build.version.sdk",
            "ro.build.display.id", "ro.product.manufacturer"
        ):
            props[key] = get(["getprop", key])
        battery = get(["dumpsys", "battery"])
        storage = get(["df", "-h", "/data", "/sdcard"])
        memory = get(["cat", "/proc/meminfo"])
        screen = get(["wm", "size"])
        uptime = get(["cat", "/proc/uptime"])
        wifi = get(["cmd", "wifi", "status"])
        return {
            "properties": props,
            "battery": battery,
            "storage": storage,
            "memory": memory,
            "screen": screen,
            "uptime": uptime,
            "wifi": wifi
        }

    def packages(self, serial: str) -> str:
        return self.shell(serial, ["pm", "list", "packages"], timeout=20)

    def launchables(self, serial: str) -> str:
        return self.shell(
            serial,
            ["cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER"],
            timeout=20
        )

    def screenshot(self, serial: str, capture_dir: Any) -> str:
        folder = Path(capture_dir)
        folder.mkdir(parents=True, exist_ok=True)
        name = f"screenshot_{time.strftime('%Y%m%d_%H%M%S')}.png"
        remote = f"/sdcard/{name}"
        self.shell(serial, ["screencap", "-p", remote], timeout=20)
        try:
            self.run(["-s", serial, "pull", remote, str(folder / name)], timeout=30)
        finally:
            try:
                self.shell(serial, ["rm", "-f", remote], timeout=5)
            except ADBError:
                pass
        return str(folder / name)

    def record_screen(self, serial: str, capture_dir: Any, seconds: Any) -> str:
        seconds = int(seconds)
        if not 1 <= seconds <= 180:
            raise ValueError("Recording duration must be 1–180 seconds.")
        folder = Path(capture_dir)
        folder.mkdir(parents=True, exist_ok=True)
        name = f"screenrecord_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
        remote = f"/sdcard/{name}"
        try:
            self.shell(serial, ["screenrecord", "--time-limit", str(seconds), remote], timeout=seconds + 20)
            self.run(["-s", serial, "pull", remote, str(folder / name)], timeout=60)
        finally:
            try:
                self.shell(serial, ["rm", "-f", remote], timeout=5)
            except ADBError:
                pass
        return str(folder / name)

    def list_files(self, serial: str, path: str) -> str:
        p = valid_shared_path(path)
        return self.shell(serial, ["ls", "-la", p], timeout=15)

    def pull_file(self, serial: str, remote: str, download_dir: Any) -> str:
        r = valid_shared_path(remote)
        folder = Path(download_dir)
        folder.mkdir(parents=True, exist_ok=True)
        return self.run(["-s", serial, "pull", r, str(folder)], timeout=60)

    def push_file(self, serial: str, local: str, remote: str) -> str:
        r = valid_shared_path(remote)
        local_path = Path(local).resolve()
        if not local_path.is_file():
            raise ValueError("Choose an existing local file.")
        return self.run(["-s", serial, "push", str(local_path), r], timeout=60)

    def install(self, serial: str, local: str) -> str:
        path = Path(local).resolve()
        if not path.is_file() or path.suffix.lower() != ".apk":
            raise ValueError("Choose an existing .apk file.")
        return self.run(["-s", serial, "install", str(path)], timeout=120)

    def uninstall(self, serial: str, package: str) -> str:
        return self.run(["-s", serial, "uninstall", valid_package(package)], timeout=60)

    def launch(self, serial: str, package: str) -> str:
        pkg = valid_package(package)
        return self.shell(
            serial,
            ["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
            timeout=20
        )

    def force_stop(self, serial: str, package: str) -> str:
        return self.shell(serial, ["am", "force-stop", valid_package(package)], timeout=15)

    def settings(self, serial: str, page: str) -> str:
        allowed = {
            "settings": "android.settings.SETTINGS",
            "wifi": "android.settings.WIFI_SETTINGS",
            "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
            "display": "android.settings.DISPLAY_SETTINGS",
            "developer": "android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
            "apps": "android.settings.APPLICATION_SETTINGS",
            "battery": "android.settings.BATTERY_SAVER_SETTINGS",
        }
        if page not in allowed:
            raise ValueError("Unsupported Settings page.")
        return self.shell(serial, ["am", "start", "-a", allowed[page]], timeout=15)

    def logcat(self, serial: str) -> str:
        return self.run(["-s", serial, "logcat", "-d", "-t", "250"], timeout=20)
