import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from .validation import valid_host, valid_port, valid_pairing_code, valid_package, valid_shared_path

SAFE_SHELL = {
    "battery": ["shell", "dumpsys", "battery"],
    "memory": ["shell", "cat", "/proc/meminfo"],
    "uptime": ["shell", "cat", "/proc/uptime"],
    "screen": ["shell", "wm", "size"],
    "build": ["shell", "getprop"],
    "wifi": ["shell", "cmd", "wifi", "status"],
    "packages": ["shell", "pm", "list", "packages", "-3"],
}

class ADBError(RuntimeError):
    pass

class ADB:
    def __init__(self, config):
        self.config = config
        self.timeout = int(config.get("command_timeout_seconds", 15))
        self.output_limit = int(config.get("output_limit_chars", 20000))

    def executable(self):
        configured = str(self.config.get("adb_path", "")).strip()
        candidates = [configured] if configured else []
        candidates += [shutil.which("adb"), str(Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe")]
        for item in candidates:
            if item and Path(item).is_file():
                return str(Path(item))
        raise ADBError("adb.exe not found. Install official Android Platform-Tools or set adb_path in config.json.")

    def run(self, args, timeout=None, input_text=None):
        cmd = [self.executable(), *[str(a) for a in args]]
        try:
            result = subprocess.run(
                cmd, input=input_text, text=True, capture_output=True,
                timeout=timeout or self.timeout, shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
        except subprocess.TimeoutExpired:
            raise ADBError(f"ADB command timed out after {timeout or self.timeout} seconds.")
        except OSError as exc:
            raise ADBError(f"Could not start ADB: {exc}")
        output = ((result.stdout or "") + (result.stderr or "")).strip()
        if result.returncode != 0:
            raise ADBError(output or f"ADB exited with code {result.returncode}.")
        return output[:self.output_limit]

    def version(self):
        return self.run(["version"])

    def devices(self):
        output = self.run(["devices", "-l"])
        rows = []
        for line in output.splitlines()[1:]:
            line = line.strip()
            if not line or line.startswith("*"):
                continue
            bits = line.split()
            if len(bits) >= 2:
                rows.append({"serial": bits[0], "state": bits[1], "details": " ".join(bits[2:])})
        return rows

    def pair(self, host, port, code):
        host = valid_host(host); port = valid_port(port); code = valid_pairing_code(code)
        return self.run(["pair", f"{host}:{port}"], timeout=30, input_text=code + "\n")

    def connect(self, host, port):
        return self.run(["connect", f"{valid_host(host)}:{valid_port(port)}"], timeout=20)

    def disconnect(self, serial=None):
        if serial:
            if ":" not in serial and serial != "emulator-5554":
                raise ValueError("Select a serial shown by `adb devices`.")
            return self.run(["disconnect", serial], timeout=10)
        return self.run(["disconnect"], timeout=10)

    def target(self, serial=None):
        rows = self.devices()
        usable = [r for r in rows if r["state"] == "device"]
        if serial:
            usable = [r for r in usable if r["serial"] == serial]
        if not usable:
            raise ADBError("No authorized device is connected. Connect and accept the Android authorization prompt.")
        if len(usable) > 1 and not serial:
            raise ADBError("More than one authorized device is connected. Select a device first.")
        return usable[0]["serial"]

    def shell(self, serial, args, timeout=None):
        return self.run(["-s", serial, "shell", *args], timeout=timeout)

    def info(self, serial):
        def get(args):
            try: return self.shell(serial, args, timeout=8)
            except ADBError as e: return f"Unavailable: {e}"
        props = {}
        for key in ("ro.product.model", "ro.build.version.release", "ro.build.version.sdk",
                    "ro.build.display.id", "ro.product.manufacturer"):
            props[key] = get(["getprop", key])
        battery = get(["dumpsys", "battery"])
        storage = get(["df", "-h", "/data", "/sdcard"])
        memory = get(["cat", "/proc/meminfo"])
        screen = get(["wm", "size"])
        uptime = get(["cat", "/proc/uptime"])
        wifi = get(["cmd", "wifi", "status"])
        return {"properties": props, "battery": battery, "storage": storage,
                "memory": memory, "screen": screen, "uptime": uptime, "wifi": wifi}

    def packages(self, serial):
        return self.shell(serial, ["pm", "list", "packages"], timeout=20)

    def launchables(self, serial):
        return self.shell(serial, ["cmd", "package", "query-activities", "--brief",
                                   "-a", "android.intent.action.MAIN", "-c",
                                   "android.intent.category.LAUNCHER"], timeout=20)

    def screenshot(self, serial, capture_dir):
        folder = Path(capture_dir); folder.mkdir(parents=True, exist_ok=True)
        name = f"screenshot_{time.strftime('%Y%m%d_%H%M%S')}.png"
        remote = f"/sdcard/{name}"
        self.shell(serial, ["screencap", "-p", remote], timeout=20)
        try:
            self.run(["-s", serial, "pull", remote, str(folder / name)], timeout=30)
        finally:
            try: self.shell(serial, ["rm", "-f", remote], timeout=5)
            except ADBError: pass
        return str(folder / name)

    def record_screen(self, serial, capture_dir, seconds):
        seconds = int(seconds)
        if not 1 <= seconds <= 180:
            raise ValueError("Recording duration must be 1–180 seconds.")
        folder = Path(capture_dir); folder.mkdir(parents=True, exist_ok=True)
        name = f"screenrecord_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
        remote = f"/sdcard/{name}"
        # screenrecord naturally runs for a bounded duration; timeout includes startup margin.
        try:
            self.shell(serial, ["screenrecord", "--time-limit", str(seconds), remote], timeout=seconds + 20)
            self.run(["-s", serial, "pull", remote, str(folder / name)], timeout=60)
        finally:
            try: self.shell(serial, ["rm", "-f", remote], timeout=5)
            except ADBError: pass
        return str(folder / name)

    def list_files(self, serial, path):
        path = valid_shared_path(path)
        return self.shell(serial, ["ls", "-la", path], timeout=15)

    def pull_file(self, serial, remote, download_dir):
        remote = valid_shared_path(remote)
        folder = Path(download_dir); folder.mkdir(parents=True, exist_ok=True)
        return self.run(["-s", serial, "pull", remote, str(folder)], timeout=60)

    def push_file(self, serial, local, remote):
        remote = valid_shared_path(remote)
        local_path = Path(local).resolve()
        if not local_path.is_file():
            raise ValueError("Choose an existing local file.")
        return self.run(["-s", serial, "push", str(local_path), remote], timeout=60)

    def install(self, serial, local):
        path = Path(local).resolve()
        if not path.is_file() or path.suffix.lower() != ".apk":
            raise ValueError("Choose an existing .apk file.")
        return self.run(["-s", serial, "install", str(path)], timeout=120)

    def uninstall(self, serial, package):
        return self.run(["-s", serial, "uninstall", valid_package(package)], timeout=60)

    def launch(self, serial, package):
        package = valid_package(package)
        return self.shell(serial, ["monkey", "-p", package, "-c",
                                   "android.intent.category.LAUNCHER", "1"], timeout=20)

    def force_stop(self, serial, package):
        return self.shell(serial, ["am", "force-stop", valid_package(package)], timeout=15)

    def settings(self, serial, page):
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

    def logcat(self, serial):
        return self.run(["-s", serial, "logcat", "-d", "-t", "250"], timeout=20)
