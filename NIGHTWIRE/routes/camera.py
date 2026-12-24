from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner

camera_bp = Blueprint("camera", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@camera_bp.post("/api/camera/snap")
def snap_photo():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    camera_id = str(data.get("camera_id", "0"))
    method = str(data.get("method", "auto"))

    def _snap():
        serial = resolve_serial()
        return service.take_camera_photo(serial=serial, camera_id=camera_id, method=method)

    res = CommandRunner.execute(
        action_name=f"Camera Snapshot (Cam {camera_id})",
        func=_snap,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="termux-camera-photo / am start STILL_IMAGE_CAMERA"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/torch")
def toggle_torch():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    state = str(data.get("state", "on"))

    def _torch():
        serial = resolve_serial()
        return service.toggle_torch(serial=serial, state=state)

    res = CommandRunner.execute(
        action_name=f"Flashlight Torch: {state.upper()}",
        func=_torch,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"cmd media.camera set-torch 0 {state}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/vibrate")
def trigger_vibrate():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    duration_ms = int(data.get("duration_ms", 500))

    def _vib():
        serial = resolve_serial()
        return service.vibrate(serial=serial, duration_ms=duration_ms)

    res = CommandRunner.execute(
        action_name=f"Device Haptic Pulse ({duration_ms}ms)",
        func=_vib,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"cmd vibrator vibrate {duration_ms}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/tts")
def trigger_tts():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "Alert detected on CCTV")).strip()

    def _tts():
        serial = resolve_serial()
        return service.tts_speak(serial=serial, text=text)

    res = CommandRunner.execute(
        action_name="Spoken Audio Announcement",
        func=_tts,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"termux-tts-speak '{text}'"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/sound-alert")
def trigger_sound_alert():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    sound_type = str(data.get("sound", "alarm"))

    def _alert():
        serial = resolve_serial()
        return service.play_alert_sound(serial=serial, sound_type=sound_type)

    res = CommandRunner.execute(
        action_name=f"Speaker Sound Alert: {sound_type.upper()}",
        func=_alert,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"play alert sound {sound_type}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/stop-audio")
def stop_audio():
    service = current_app.extensions["camera_service"]

    def _stop():
        serial = resolve_serial()
        return service.stop_audio(serial=serial)

    res = CommandRunner.execute(
        action_name="Stop Speaker Audio",
        func=_stop,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="silence / stop media player"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/cctv-mode")
def set_cctv_mode():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get("enabled", True))

    def _mode():
        serial = resolve_serial()
        return service.set_cctv_mode(serial=serial, enabled=enabled)

    action_label = "Activate CCTV Sentinel Mode" if enabled else "Deactivate CCTV Sentinel Mode"
    res = CommandRunner.execute(
        action_name=action_label,
        func=_mode,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="svc power stayon + screen_brightness"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/screen")
def toggle_screen():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    action = str(data.get("action", "wake")).lower()

    def _scr():
        serial = resolve_serial()
        if action == "sleep":
            return service.sleep_screen(serial)
        return service.wake_screen(serial)

    res = CommandRunner.execute(
        action_name=f"Screen Control: {action.upper()}",
        func=_scr,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"input keyevent {'223' if action == 'sleep' else '224'}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/flip-lens")
def flip_camera_lens():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    lens = str(data.get("lens", "toggle"))

    def _flip():
        serial = resolve_serial()
        return service.flip_lens(serial=serial, lens=lens)

    res = CommandRunner.execute(
        action_name=f"Switch Camera Lens ({lens})",
        func=_flip,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="am start STILL_IMAGE_CAMERA --ei CAMERA_FACING"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@camera_bp.post("/api/camera/open")
def open_camera():
    service = current_app.extensions["camera_service"]
    data = request.get_json(silent=True) or {}
    lens = str(data.get("lens", "0"))

    def _open():
        serial = resolve_serial()
        return service.open_camera(serial=serial, lens=lens)

    res = CommandRunner.execute(
        action_name="Launch Camera App",
        func=_open,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="am start STILL_IMAGE_CAMERA"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code


