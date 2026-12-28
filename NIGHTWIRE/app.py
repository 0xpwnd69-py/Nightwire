import json
import os
import socket
from pathlib import Path
from typing import Any, Dict, Optional

from flask import Flask, Response, abort, request

from .database.database import init_database
from .core.adb_manager import ADBManager
from .core.device_manager import DeviceManager
from .core.task_manager import task_runner
from .services.device_info import DeviceInfoService
from .services.file_manager import FileManagerService
from .services.app_manager import AppManagerService
from .services.screen_capture import ScreenCaptureService
from .services.logcat import LogcatService
from .services.diagnostics import DiagnosticsService
from .services.automation import AutomationService
from .services.export_manager import ExportManagerService
from .services.terminal_service import TerminalService
from .services.camera_service import CameraService
from .services.remote_control_service import RemoteControlService
from .services.qr_pairing import QRPairingService

from .routes.dashboard import dashboard_bp
from .routes.devices import devices_bp
from .routes.diagnostics import diagnostics_bp
from .routes.files import files_bp
from .routes.apps import apps_bp
from .routes.captures import captures_bp
from .routes.console import console_bp
from .routes.automation import automation_bp
from .routes.settings import settings_bp
from .routes.terminal import terminal_bp
from .routes.camera import camera_bp
from .routes.remote_control import remote_bp


BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"

def load_config() -> Dict[str, Any]:
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    example_path = BASE_DIR / "config.example.json"
    if example_path.exists():
        try:
            return json.loads(example_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "adb_path": "C:\\platform-tools\\adb.exe",
        "host": "127.0.0.1",
        "port": 8765,
        "command_timeout_seconds": 15,
        "output_limit_chars": 25000,
        "download_dir": "downloads",
        "capture_dir": "captures"
    }

def create_app(test_config: Optional[Dict[str, Any]] = None) -> Flask:
    # Initialize SQLite database
    init_database()

    config = load_config()
    if test_config:
        config.update(test_config)

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024
    app.config["RAW_CONFIG"] = config
    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]

    @app.before_request
    def enforce_browser_origin() -> None:
        origin = request.headers.get("Origin")
        if origin is not None and origin != request.host_url.rstrip("/"):
            abort(403)

        if request.headers.get("Sec-Fetch-Site") in {"same-site", "cross-site"}:
            # A link may open the landing page, but embedded requests may not use the app.
            landing_navigation = (
                request.method in {"GET", "HEAD"}
                and request.path == "/"
                and request.headers.get("Sec-Fetch-Mode") == "navigate"
            )
            if not landing_navigation:
                abort(403)

    @app.after_request
    def protect_browser_response(response: Response) -> Response:
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        response.headers["X-Frame-Options"] = "DENY"
        response.vary.update(("Origin", "Sec-Fetch-Site", "Sec-Fetch-Mode"))
        return response

    # Setup core managers
    adb_mgr = ADBManager(config)
    dev_mgr = DeviceManager(adb_mgr)

    capture_dir = BASE_DIR / config.get("capture_dir", "captures")
    download_dir = BASE_DIR / config.get("download_dir", "downloads")
    capture_dir.mkdir(parents=True, exist_ok=True)
    download_dir.mkdir(parents=True, exist_ok=True)

    # Setup services
    device_info_svc = DeviceInfoService(adb_mgr)
    file_mgr_svc = FileManagerService(adb_mgr, download_dir)
    app_mgr_svc = AppManagerService(adb_mgr)
    screen_cap_svc = ScreenCaptureService(adb_mgr, capture_dir)
    logcat_svc = LogcatService(adb_mgr)
    diag_svc = DiagnosticsService(adb_mgr)
    automation_svc = AutomationService(adb_mgr)
    export_svc = ExportManagerService(download_dir)
    terminal_svc = TerminalService(adb_mgr)
    camera_svc = CameraService(adb_mgr, capture_dir)
    remote_ctrl_svc = RemoteControlService(adb_mgr)
    qr_pairing_svc = QRPairingService(adb_mgr, dev_mgr)

    # Register extensions on Flask app
    app.extensions["adb_manager"] = adb_mgr
    app.extensions["device_manager"] = dev_mgr
    app.extensions["task_runner"] = task_runner
    app.extensions["device_info_service"] = device_info_svc
    app.extensions["file_manager_service"] = file_mgr_svc
    app.extensions["app_manager_service"] = app_mgr_svc
    app.extensions["screen_capture_service"] = screen_cap_svc
    app.extensions["logcat_service"] = logcat_svc
    app.extensions["diagnostics_service"] = diag_svc
    app.extensions["automation_service"] = automation_svc
    app.extensions["export_manager_service"] = export_svc
    app.extensions["terminal_service"] = terminal_svc
    app.extensions["camera_service"] = camera_svc
    app.extensions["remote_control_service"] = remote_ctrl_svc
    app.extensions["qr_pairing_service"] = qr_pairing_svc

    # Register blueprints
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(devices_bp)
    app.register_blueprint(diagnostics_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(apps_bp)
    app.register_blueprint(captures_bp)
    app.register_blueprint(console_bp)
    app.register_blueprint(automation_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(terminal_bp)
    app.register_blueprint(camera_bp)
    app.register_blueprint(remote_bp)

    return app

def local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()

def main():
    config = load_config()
    host = config.get("host", "127.0.0.1")
    if host not in ("127.0.0.1", "localhost"):
        raise SystemExit("Safety check: NIGHTWIRE must bind to 127.0.0.1 / localhost only.")
    port = int(config.get("port", 8765))
    print("=" * 60)
    print("  NIGHTWIRE OMEGA — Android Lab Control Center")
    print(f"  Local Workstation Interface: http://127.0.0.1:{port}")
    print("=" * 60)
    app = create_app()
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)

if __name__ == "__main__":
    main()
