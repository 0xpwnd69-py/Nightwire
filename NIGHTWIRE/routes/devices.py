from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner
from ..database.repositories import DeviceProfileRepository

devices_bp = Blueprint("devices", __name__)

@devices_bp.post("/api/pair")
def pair():
    adb = current_app.extensions["adb_manager"]
    data = request.get_json(force=True, silent=True) or {}
    host = data.get("host")
    port = data.get("port")
    code = data.get("code")

    res = CommandRunner.execute(
        action_name="Wireless Pair",
        func=lambda: adb.pair(host, port, code),
        target_device=f"{host}:{port}",
        command_preview=f"adb pair {host}:{port} [CODE_HIDDEN]"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@devices_bp.post("/api/pair/qr/start")
def pair_qr_start():
    qr_svc = current_app.extensions["qr_pairing_service"]
    try:
        session = qr_svc.start_session()
        return jsonify(ok=True, session=session), 200
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 500

@devices_bp.get("/api/pair/qr/status")
def pair_qr_status():
    qr_svc = current_app.extensions["qr_pairing_service"]
    session_id = (request.args.get("session_id") or "").strip() or None
    session = qr_svc.get_status(session_id=session_id)
    return jsonify(ok=True, session=session), 200

@devices_bp.post("/api/pair/qr/cancel")
def pair_qr_cancel():
    qr_svc = current_app.extensions["qr_pairing_service"]
    data = request.get_json(force=True, silent=True) or {}
    session_id = (data.get("session_id") or "").strip() or None
    session = qr_svc.cancel_session(session_id=session_id)
    return jsonify(ok=True, session=session), 200

@devices_bp.post("/api/connect")
def connect():
    adb = current_app.extensions["adb_manager"]
    device_mgr = current_app.extensions["device_manager"]
    data = request.get_json(force=True, silent=True) or {}
    host = data.get("host")
    port = data.get("port")

    def _do_connect():
        out = adb.connect(host, port)
        device_mgr.refresh_devices()
        return out

    res = CommandRunner.execute(
        action_name="Wireless Connect",
        func=_do_connect,
        target_device=f"{host}:{port}",
        command_preview=f"adb connect {host}:{port}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@devices_bp.post("/api/disconnect")
def disconnect():
    adb = current_app.extensions["adb_manager"]
    device_mgr = current_app.extensions["device_manager"]
    data = request.get_json(force=True, silent=True) or {}
    serial = (data.get("serial") or "").strip() or None

    def _do_disconnect():
        out = adb.disconnect(serial)
        device_mgr.refresh_devices()
        device_mgr.clear_cache(serial)
        return out

    res = CommandRunner.execute(
        action_name="Disconnect ADB",
        func=_do_disconnect,
        target_device=serial,
        command_preview=f"adb disconnect {serial or ''}".strip()
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@devices_bp.post("/api/restart-adb")
def restart_adb():
    adb = current_app.extensions["adb_manager"]
    device_mgr = current_app.extensions["device_manager"]

    def _do_restart():
        out = adb.restart_server()
        device_mgr.refresh_devices()
        device_mgr.clear_cache()
        return out

    res = CommandRunner.execute(
        action_name="Restart ADB Server",
        func=_do_restart,
        command_preview="adb kill-server && adb start-server"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@devices_bp.post("/api/devices/select")
def select_device():
    device_mgr = current_app.extensions["device_manager"]
    data = request.get_json(force=True, silent=True) or {}
    serial = str(data.get("serial", "")).strip()
    device_mgr.set_selected_serial(serial if serial else None)
    return jsonify(ok=True, selected=serial)

@devices_bp.get("/api/devices/list")
def list_devices():
    device_mgr = current_app.extensions["device_manager"]
    devs = device_mgr.refresh_devices()
    return jsonify(ok=True, devices=devs, selected=device_mgr.get_selected_serial())

@devices_bp.get("/api/devices/profiles")
def list_profiles():
    profiles = DeviceProfileRepository.list_profiles()
    return jsonify(ok=True, profiles=profiles)

@devices_bp.post("/api/devices/profile")
def update_profile():
    data = request.get_json(force=True, silent=True) or {}
    serial = data.get("serial")
    nickname = data.get("nickname")
    if not serial:
        return jsonify(ok=False, error="Serial is required."), 400
    DeviceProfileRepository.update_nickname(serial, nickname or "")
    return jsonify(ok=True, message="Profile updated.")
