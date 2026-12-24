from flask import Blueprint, Response, current_app, jsonify, request
from ..core.command_runner import CommandRunner

remote_bp = Blueprint("remote_control", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@remote_bp.get("/api/remote/screen/frame")
def get_screen_frame():
    try:
        serial = resolve_serial()
        service = current_app.extensions["remote_control_service"]
        data = service.get_live_frame(serial)
        return Response(
            data,
            mimetype="image/png",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0"
            }
        )
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 400

@remote_bp.get("/api/remote/screen/size")
def get_screen_size():
    try:
        serial = resolve_serial()
        service = current_app.extensions["remote_control_service"]
        w, h = service.get_screen_size(serial)
        return jsonify(ok=True, width=w, height=h)
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 400

@remote_bp.post("/api/remote/input/tap")
def input_tap():
    service = current_app.extensions["remote_control_service"]
    data = request.get_json(silent=True) or {}
    x = int(data.get("x", 0))
    y = int(data.get("y", 0))

    def _tap():
        serial = resolve_serial()
        return service.tap(serial, x, y)

    res = CommandRunner.execute(
        action_name=f"Touch Tap ({x}, {y})",
        func=_tap,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"input tap {x} {y}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@remote_bp.post("/api/remote/input/swipe")
def input_swipe():
    service = current_app.extensions["remote_control_service"]
    data = request.get_json(silent=True) or {}
    x1 = int(data.get("x1", 0))
    y1 = int(data.get("y1", 0))
    x2 = int(data.get("x2", 0))
    y2 = int(data.get("y2", 0))
    dur = int(data.get("duration_ms", 300))

    def _swipe():
        serial = resolve_serial()
        return service.swipe(serial, x1, y1, x2, y2, dur)

    res = CommandRunner.execute(
        action_name=f"Touch Swipe ({x1},{y1}) -> ({x2},{y2})",
        func=_swipe,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"input swipe {x1} {y1} {x2} {y2} {dur}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@remote_bp.post("/api/remote/input/keyevent")
def input_keyevent():
    service = current_app.extensions["remote_control_service"]
    data = request.get_json(silent=True) or {}
    keycode = int(data.get("keycode", 0))

    def _key():
        serial = resolve_serial()
        return service.keyevent(serial, keycode)

    res = CommandRunner.execute(
        action_name=f"Key Event: {keycode}",
        func=_key,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"input keyevent {keycode}"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code

@remote_bp.post("/api/remote/input/text")
def input_text():
    service = current_app.extensions["remote_control_service"]
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", ""))

    def _txt():
        serial = resolve_serial()
        return service.send_text(serial, text)

    res = CommandRunner.execute(
        action_name="Send Text Input",
        func=_txt,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"input text '{text}'"
    )
    status_code = 200 if res.get("ok") else 400
    return jsonify(res), status_code
