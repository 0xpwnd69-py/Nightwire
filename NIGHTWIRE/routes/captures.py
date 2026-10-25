from pathlib import Path
from flask import Blueprint, current_app, jsonify, request, send_from_directory
from ..core.command_runner import CommandRunner

captures_bp = Blueprint("captures", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@captures_bp.post("/api/screenshot")
def take_screenshot():
    service = current_app.extensions["screen_capture_service"]
    def _capture():
        serial = resolve_serial()
        return service.capture_screenshot(serial)

    res = CommandRunner.execute(
        action_name="Capture Screenshot",
        func=_capture,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="screencap -p"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@captures_bp.post("/api/record")
def record_screen():
    service = current_app.extensions["screen_capture_service"]
    data = request.get_json(silent=True) or {}
    seconds = int(data.get("seconds", 30))

    def _record():
        serial = resolve_serial()
        return service.record_screen(serial, seconds=seconds)

    res = CommandRunner.execute(
        action_name=f"Record Screen ({seconds}s)",
        func=_record,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"screenrecord --time-limit {seconds}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@captures_bp.get("/api/captures/list")
def list_captures():
    service = current_app.extensions["screen_capture_service"]
    limit = request.args.get("limit", 50, type=int)
    items = service.list_captures(limit=limit)
    return jsonify(ok=True, captures=items)

@captures_bp.delete("/api/captures/<capture_id>")
def delete_capture(capture_id):
    service = current_app.extensions["screen_capture_service"]
    success = service.delete_capture(capture_id)
    if success:
        return jsonify(ok=True, message="Capture deleted.")
    return jsonify(ok=False, error="Capture not found."), 404

@captures_bp.get("/api/captures/view/<filename>")
def view_capture(filename):
    capture_dir = Path(__file__).resolve().parent.parent.parent / "captures"
    return send_from_directory(capture_dir, filename)
