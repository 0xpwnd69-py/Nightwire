import json
import os
import socket
import time
from pathlib import Path
from threading import Lock

from flask import Flask, jsonify, render_template, request, send_file
from .adb import ADB, ADBError, SAFE_SHELL
from .validation import valid_host, valid_port, valid_private_ipv4, valid_package, valid_shared_path

BASE = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE / "config.json"
log_lock = Lock()
action_log = []

def load_config():
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return json.loads((BASE / "config.example.json").read_text(encoding="utf-8"))

def log_action(action, status, detail=""):
    with log_lock:
        action_log.insert(0, {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "action": action,
                              "status": status, "detail": str(detail)[:350]})
        del action_log[100:]

def create_app():
    config = load_config()
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024
    adb = ADB(config)
    capture_dir = BASE / config.get("capture_dir", "captures")
    download_dir = BASE / config.get("download_dir", "downloads")

    def selected():
        serial = request.values.get("serial", "").strip()
        if not serial:
            payload = request.get_json(silent=True) or {}
            serial = str(payload.get("serial", "")).strip()
        return adb.target(serial or None)

    def perform(name, fn):
        try:
            result = fn()
            log_action(name, "OK", result if isinstance(result, str) else "Completed")
            return jsonify(ok=True, result=result)
        except (ADBError, ValueError, OSError) as exc:
            log_action(name, "ERROR", exc)
            return jsonify(ok=False, error=str(exc)), 400

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        try:
            version = adb.version()
            devices = adb.devices()
            try:
                serial = adb.target()
                info = adb.info(serial)
            except ADBError:
                serial, info = None, None
            return jsonify(ok=True, adb=version, devices=devices, serial=serial, info=info,
                           actions=action_log[:30], laptop_ip=local_ip())
        except ADBError as exc:
            return jsonify(ok=False, error=str(exc), devices=[], actions=action_log[:30],
                           laptop_ip=local_ip())

    @app.post("/api/config/adb")
    def set_adb():
        path = str(request.json.get("path", "")).strip()
        if path and not Path(path).is_file():
            return jsonify(ok=False, error="That file does not exist."), 400
        config["adb_path"] = path
        CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")
        log_action("Configure ADB path", "OK", "Path updated")
        return jsonify(ok=True, result="ADB path saved.")

    @app.post("/api/pair")
    def pair():
        data = request.get_json(force=True)
        return perform("Wireless pair", lambda: adb.pair(data.get("host"), data.get("port"), data.get("code")))

    @app.post("/api/connect")
    def connect():
        data = request.get_json(force=True)
        return perform("Wireless connect", lambda: adb.connect(data.get("host"), data.get("port")))

    @app.post("/api/disconnect")
    def disconnect():
        serial = (request.json or {}).get("serial", "").strip() or None
        return perform("Disconnect", lambda: adb.disconnect(serial))

    @app.post("/api/restart-adb")
    def restart_adb():
        return perform("Restart ADB server", lambda: adb.run(["kill-server"], timeout=10) + "\n" + adb.run(["start-server"], timeout=10))

    @app.post("/api/info")
    def info():
        return perform("Refresh device info", lambda: json.dumps(adb.info(selected()), indent=2))

    @app.post("/api/screenshot")
    def screenshot():
        return perform("Screenshot", lambda: adb.screenshot(selected(), capture_dir))

    @app.post("/api/record")
    def record():
        data = request.get_json(force=True)
        return perform("Screen recording", lambda: adb.record_screen(selected(), capture_dir, data.get("seconds", 30)))

    @app.post("/api/files/list")
    def list_files():
        data = request.get_json(force=True)
        return perform("List shared-storage files", lambda: adb.list_files(selected(), data.get("path", "/sdcard/Download")))

    @app.post("/api/files/pull")
    def pull_file():
        data = request.get_json(force=True)
        return perform("Pull file", lambda: adb.pull_file(selected(), data.get("path", ""), download_dir))

    @app.post("/api/files/push")
    def push_file():
        data = request.get_json(force=True)
        return perform("Push file", lambda: adb.push_file(selected(), data.get("local", ""), data.get("remote", "/sdcard/Download/")))

    @app.post("/api/apps")
    def apps():
        return perform("List packages", lambda: adb.packages(selected()))

    @app.post("/api/launchables")
    def launchables():
        return perform("List launchable activities", lambda: adb.launchables(selected()))

    @app.post("/api/launch")
    def launch():
        data = request.get_json(force=True)
        return perform("Launch app", lambda: adb.launch(selected(), data.get("package", "")))

    @app.post("/api/force-stop")
    def force_stop():
        data = request.get_json(force=True)
        if data.get("confirm") is not True:
            return jsonify(ok=False, error="Confirmation required."), 400
        return perform("Force-stop app", lambda: adb.force_stop(selected(), data.get("package", "")))

    @app.post("/api/settings")
    def settings():
        data = request.get_json(force=True)
        return perform("Open Settings", lambda: adb.settings(selected(), data.get("page", "settings")))

    @app.post("/api/install")
    def install():
        data = request.get_json(force=True)
        if data.get("confirm") is not True:
            return jsonify(ok=False, error="Confirmation required."), 400
        return perform("Install APK", lambda: adb.install(selected(), data.get("path", "")))

    @app.post("/api/uninstall")
    def uninstall():
        data = request.get_json(force=True)
        if data.get("confirm") is not True:
            return jsonify(ok=False, error="Confirmation required."), 400
        return perform("Uninstall package", lambda: adb.uninstall(selected(), data.get("package", "")))

    @app.post("/api/reboot")
    def reboot():
        data = request.get_json(force=True)
        if data.get("confirm") is not True:
            return jsonify(ok=False, error="Confirmation required."), 400
        return perform("Reboot device", lambda: adb.run(["-s", selected(), "reboot"], timeout=10))

    @app.post("/api/logcat")
    def logcat():
        return perform("Read recent logcat", lambda: adb.logcat(selected()))

    @app.post("/api/safe-command")
    def safe_command():
        data = request.get_json(force=True)
        key = str(data.get("command", ""))
        if key not in SAFE_SHELL:
            return jsonify(ok=False, error="Command is not in the safe diagnostic allowlist."), 400
        def run_safe():
            serial = selected()
            args = SAFE_SHELL[key]
            return adb.shell(serial, args[1:] if args[0] == "shell" else args, timeout=15)
        return perform("Safe command: " + key, run_safe)

    @app.post("/api/tcp-check")
    def tcp_check():
        data = request.get_json(force=True)
        try:
            host = valid_private_ipv4(data.get("host", ""))
            port = valid_port(data.get("port", ""))
            with socket.create_connection((host, port), timeout=2.0):
                result = f"TCP connection succeeded to {host}:{port}."
            log_action("Private LAN TCP check", "OK", result)
            return jsonify(ok=True, result=result)
        except (ValueError, OSError) as exc:
            log_action("Private LAN TCP check", "ERROR", exc)
            return jsonify(ok=False, error=str(exc)), 400

    @app.get("/api/download")
    def download():
        path = Path(request.args.get("path", "")).resolve()
        allowed = [capture_dir.resolve(), download_dir.resolve()]
        if not path.is_file() or not any(path == base or base in path.parents for base in allowed):
            return jsonify(ok=False, error="File is not in NIGHTWIRE's capture/download folders."), 400
        return send_file(path, as_attachment=True)

    @app.get("/api/log")
    def get_log():
        return jsonify(actions=action_log[:100])

    return app

def local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "Unavailable"
    finally:
        sock.close()

def main():
    config = load_config()
    host = config.get("host", "127.0.0.1")
    if host not in ("127.0.0.1", "localhost"):
        raise SystemExit("Safety check: NIGHTWIRE must bind to 127.0.0.1 / localhost only.")
    port = int(config.get("port", 8765))
    print(f"NIGHTWIRE is local-only: http://127.0.0.1:{port}")
    create_app().run(host="127.0.0.1", port=port, debug=False, threaded=True)

if __name__ == "__main__":
    main()
