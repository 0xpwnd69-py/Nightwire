import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..validation import valid_host, valid_port, valid_pairing_code, valid_package, valid_shared_path, valid_serial

SAFE_SHELL_COMMANDS = {
    "battery": ["shell", "dumpsys", "battery"],
    "memory": ["shell", "cat", "/proc/meminfo"],
    "uptime": ["shell", "cat", "/proc/uptime"],
    "screen": ["shell", "wm", "size"],
    "density": ["shell", "wm", "density"],
    "build": ["shell", "getprop"],
    "wifi": ["shell", "cmd", "wifi", "status"],
    "ip_addr": ["shell", "ip", "addr"],
    "packages": ["shell", "pm", "list", "packages", "-3"],
    "storage": ["shell", "df", "-h", "/data", "/sdcard"],
    "cpu": ["shell", "getprop", "ro.product.cpu.abi"],
}

class ADBError(RuntimeError):
    def __init__(self, message: str, stderr: str = "", stdout: str = "", returncode: int = -1):
        super().__init__(message)
        self.stderr = stderr
        self.stdout = stdout
        self.returncode = returncode


class ADBManager:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.timeout = int(config.get("command_timeout_seconds", 15))
        self.output_limit = int(config.get("output_limit_chars", 25000))

    def discover_executable(self) -> Tuple[Optional[str], List[str]]:
        configured = str(self.config.get("adb_path", "")).strip()
        candidates: List[str] = []
        if configured:
            candidates.append(configured)
        
        candidates.extend([
            "C:\\platform-tools\\adb.exe",
            shutil.which("adb"),
            str(Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe"),
            str(Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Android" / "platform-tools" / "adb.exe"),
            str(Path(os.environ.get("USERPROFILE", "C:\\Users")) / "platform-tools" / "adb.exe"),
        ])
        
        valid_candidates = [c for c in candidates if c and Path(c).is_file()]
        if valid_candidates:
            return valid_candidates[0], valid_candidates
        return None, []

    def executable(self) -> str:
        exe, _ = self.discover_executable()
        if exe:
            return str(Path(exe).resolve())
        raise ADBError(
            "adb.exe not found on system. Install Android Platform-Tools or specify adb_path in Settings."
        )

    def run_raw(
        self,
        args: List[str],
        timeout: Optional[int] = None,
        input_text: Optional[str] = None
    ) -> Tuple[int, str, str]:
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
            return res.returncode, res.stdout or "", res.stderr or ""
        except subprocess.TimeoutExpired as exc:
            partial_out = (exc.stdout or "") if hasattr(exc, "stdout") else ""
            partial_err = (exc.stderr or "") if hasattr(exc, "stderr") else ""
            raise ADBError(
                f"ADB command timed out after {to}s: {' '.join(args[:4])}",
                stderr=partial_err,
                stdout=partial_out,
                returncode=-99
            )
        except OSError as exc:
            raise ADBError(f"Operating system failed to start ADB: {exc}")

    def run_binary(
        self,
        args: List[str],
        timeout: Optional[int] = None
    ) -> bytes:
        cmd = [self.executable(), *[str(a) for a in args]]
        to = timeout or self.timeout
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                timeout=to,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            if res.returncode != 0:
                err_text = res.stderr.decode("utf-8", errors="ignore")
                raise ADBError(f"ADB command failed: {err_text}", stderr=err_text, returncode=res.returncode)
            return res.stdout
        except subprocess.TimeoutExpired:
            raise ADBError(f"ADB command timed out after {to}s", returncode=-99)
        except OSError as exc:
            raise ADBError(f"Operating system failed to start ADB: {exc}")

    def run(
        self,
        args: List[str],
        timeout: Optional[int] = None,
        input_text: Optional[str] = None
    ) -> str:
        code, stdout, stderr = self.run_raw(args, timeout=timeout, input_text=input_text)
        merged = ((stdout or "") + (("\n" + stderr) if stderr else "")).strip()
        if code != 0:
            raise ADBError(merged or f"ADB exited with code {code}", stderr=stderr, stdout=stdout, returncode=code)
        if len(merged) > self.output_limit:
            return merged[:self.output_limit] + f"\n... [Output truncated at {self.output_limit} characters]"
        return merged

    def version_info(self) -> Dict[str, Any]:
        try:
            exe = self.executable()
            code, stdout, _ = self.run_raw(["version"], timeout=5)
            version_line = stdout.splitlines()[0] if stdout else "Unknown"
            return {"available": True, "executable": exe, "version_raw": stdout.strip(), "version_line": version_line}
        except ADBError as e:
            return {"available": False, "executable": None, "error": str(e)}

    def devices(self) -> List[Dict[str, str]]:
        code, stdout, stderr = self.run_raw(["devices", "-l"], timeout=10)
        rows: List[Dict[str, str]] = []
        for line in stdout.splitlines()[1:]:
            line = line.strip()
            if not line or line.startswith("*"):
                continue
            parts = line.split()
            if len(parts) >= 2:
                serial = parts[0]
                state = parts[1]
                details = " ".join(parts[2:])
                model_match = re.search(r"model:([^\s]+)", details)
                device_match = re.search(r"device:([^\s]+)", details)
                rows.append({
                    "serial": serial,
                    "state": state,
                    "details": details,
                    "model": model_match.group(1) if model_match else "Unknown",
                    "device": device_match.group(1) if device_match else "Unknown",
                    "transport_id": re.search(r"transport_id:([^\s]+)", details).group(1) if "transport_id:" in details else ""
                })
        return rows

    def target(self, serial: Optional[str] = None) -> str:
        rows = self.devices()
        usable = [r for r in rows if r["state"] == "device"]
        if serial:
            valid = [r for r in usable if r["serial"] == serial]
            if not valid:
                all_matching = [r for r in rows if r["serial"] == serial]
                if all_matching:
                    st = all_matching[0]["state"]
                    raise ADBError(f"No authorized device is connected with serial '{serial}' (current state: '{st}').")
                raise ADBError(f"No authorized device is connected with serial '{serial}'.")
            return valid[0]["serial"]
        
        if not usable:
            unauth = [r for r in rows if r["state"] == "unauthorized"]
            if unauth:
                raise ADBError("No authorized device is connected. Connected device is UNAUTHORIZED. Unlock the phone and tap 'Allow USB debugging'.")
            offline = [r for r in rows if r["state"] == "offline"]
            if offline:
                raise ADBError("No authorized device is connected. Connected device is OFFLINE. Try reconnecting or restarting ADB.")
            raise ADBError("No authorized device is connected. Connect and accept the Android authorization prompt.")
        
        if len(usable) > 1 and not serial:
            return usable[0]["serial"]
        return usable[0]["serial"]

    def pair(self, host: str, port: Any, code: str) -> str:
        h = valid_host(host)
        p = valid_port(port)
        c = valid_pairing_code(code)
        return self.run(["pair", f"{h}:{p}"], timeout=30, input_text=c + "\n")

    def pair_qr(self, host: str, port: Any, password: str) -> str:
        h = valid_host(host)
        p = valid_port(port)
        pw = str(password or "").strip()
        if not pw or not re.fullmatch(r"[\x21-\x7e]{1,64}", pw):
            raise ValueError("Invalid QR pairing password.")
        return self.run(["pair", f"{h}:{p}"], timeout=30, input_text=pw + "\n")

    def mdns_services(self) -> List[Dict[str, Any]]:
        code, stdout, _ = self.run_raw(["mdns", "services"], timeout=5)
        if code != 0 or not stdout:
            return []
        services: List[Dict[str, Any]] = []
        for raw_line in stdout.splitlines():
            line = raw_line.strip()
            if not line or line.lower().startswith("list of discovered"):
                continue
            parts = line.split()
            if len(parts) < 3:
                continue
            name, svc_type, endpoint = parts[0], parts[1], parts[2]
            if endpoint.startswith("["):
                m = re.fullmatch(r"\[([^\]]+)\]:(\d+)", endpoint)
                if not m:
                    continue
                host, port_str = m.group(1), m.group(2)
            elif ":" in endpoint:
                host, port_str = endpoint.rsplit(":", 1)
                if not port_str.isdigit():
                    continue
            else:
                continue
            services.append({
                "name": name,
                "type": svc_type,
                "host": host,
                "port": int(port_str),
            })
        return services

    def connect(self, host: str, port: Any) -> str:
        h = valid_host(host)
        p = valid_port(port)
        return self.run(["connect", f"{h}:{p}"], timeout=20)

    def disconnect(self, serial: Optional[str] = None) -> str:
        if serial:
            s = valid_serial(serial)
            return self.run(["disconnect", s], timeout=10)
        return self.run(["disconnect"], timeout=10)

    def restart_server(self) -> str:
        out1 = self.run(["kill-server"], timeout=10)
        time.sleep(0.5)
        out2 = self.run(["start-server"], timeout=10)
        return f"{out1}\n{out2}".strip()

    def shell(self, serial: str, args: List[str], timeout: Optional[int] = None) -> str:
        s = valid_serial(serial)
        return self.run(["-s", s, "shell", *args], timeout=timeout)
