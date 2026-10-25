import os
import platform
import socket
import sys
from pathlib import Path
from flask import Blueprint, current_app, jsonify, render_template, request, send_file
from ..core.event_manager import event_bus
from ..database.repositories import ActionRepository

dashboard_bp = Blueprint("dashboard", __name__)

def get_local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()

@dashboard_bp.get("/")
def index():
    return render_template("index.html")

@dashboard_bp.get("/api/status")
def status():
    adb = current_app.extensions["adb_manager"]
    device_mgr = current_app.extensions["device_manager"]
    
    try:
        vinfo = adb.version_info()
        version_str = vinfo.get("version_raw", "ADB Ready") if vinfo.get("available") else "ADB Unavailable"
        devices = device_mgr.refresh_devices()
        
        serial = None
        info = None
        try:
            serial = device_mgr.resolve_target()
            info = device_mgr.get_cached_info(serial)
            if not info:
                dev_service = current_app.extensions["device_info_service"]
                info = dev_service.get_full_info(serial)
                device_mgr.set_cached_info(serial, info)
        except Exception:
            serial, info = None, None

        recent_actions = ActionRepository.list_actions(limit=30)
        action_log = [
            {
                "id": a["id"],
                "time": a["start_time"][:19].replace("T", " ") if a["start_time"] else "",
                "action": a["action_name"],
                "status": "OK" if a["status"] == "SUCCEEDED" else a["status"],
                "detail": (a["result"] or a["error_details"] or "")[:250]
            }
            for a in recent_actions
        ]

        return jsonify(
            ok=True,
            adb=version_str,
            devices=devices,
            serial=serial,
            info=info,
            actions=action_log,
            laptop_ip=get_local_ip()
        )
    except Exception as exc:
        recent_actions = ActionRepository.list_actions(limit=30)
        return jsonify(
            ok=False,
            error=str(exc),
            devices=[],
            actions=[
                {
                    "id": a["id"],
                    "time": a["start_time"][:19].replace("T", " ") if a["start_time"] else "",
                    "action": a["action_name"],
                    "status": a["status"],
                    "detail": (a["error_details"] or "")[:250]
                }
                for a in recent_actions
            ],
            laptop_ip=get_local_ip()
        )

@dashboard_bp.get("/api/events")
def get_events():
    since_id = request.args.get("since_id", 0, type=int)
    limit = request.args.get("limit", 50, type=int)
    events = event_bus.get_events(since_id=since_id, limit=limit)
    return jsonify(ok=True, events=events)

@dashboard_bp.get("/api/download")
def download_file():
    path_str = request.args.get("path", "").strip()
    if not path_str:
        return jsonify(ok=False, error="Path is required."), 400

    path = Path(path_str).resolve()
    base_dir = Path(__file__).resolve().parent.parent.parent
    allowed_dirs = [
        (base_dir / "captures").resolve(),
        (base_dir / "downloads").resolve()
    ]

    is_allowed = False
    for allowed in allowed_dirs:
        try:
            path.relative_to(allowed)
            is_allowed = True
            break
        except ValueError:
            pass

    if not is_allowed or not path.is_file():
        return jsonify(ok=False, error="File does not exist or is outside NIGHTWIRE download folders."), 403

    return send_file(path, as_attachment=True)

@dashboard_bp.get("/api/log")
def get_log():
    limit = request.args.get("limit", 50, type=int)
    actions = ActionRepository.list_actions(limit=limit)
    return jsonify(actions=actions)

@dashboard_bp.get("/api/system/health")
def system_health():
    adb = current_app.extensions["adb_manager"]
    vinfo = adb.version_info()
    task_runner = current_app.extensions["task_runner"]
    stats = ActionRepository.get_stats()
    
    db_file = Path(__file__).resolve().parent.parent.parent / "data" / "nightwire.db"
    db_size = db_file.stat().st_size if db_file.is_file() else 0

    return jsonify(
        ok=True,
        python_version=platform.python_version(),
        os_platform=platform.platform(),
        adb_status=vinfo,
        database_size_bytes=db_size,
        active_background_tasks=len(task_runner.list_active_tasks()),
        action_stats=stats,
        local_ip=get_local_ip()
    )
