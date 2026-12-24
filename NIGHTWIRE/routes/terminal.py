from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner
from ..validation import valid_serial

terminal_bp = Blueprint("terminal", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@terminal_bp.post("/api/terminal/exec")
def execute_terminal_command():
    service = current_app.extensions["terminal_service"]
    data = request.get_json(silent=True) or {}
    command = str(data.get("command", "")).strip()
    cwd = str(data.get("cwd", "/sdcard")).strip() or "/sdcard"
    timeout = int(data.get("timeout", 25))

    if not command:
        return jsonify(ok=True, stdout="", stderr="", returncode=0, cwd=cwd)

    def _exec():
        serial = resolve_serial()
        return service.execute_command(serial=serial, command=command, cwd=cwd, timeout=timeout)

    preview_name = command[:40] + ("…" if len(command) > 40 else "")
    res = CommandRunner.execute(
        action_name=f"Terminal: {preview_name}",
        func=_exec,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"sh -c \"cd '{cwd}' && {command}\""
    )

    if res.get("ok") and isinstance(res.get("result"), dict):
        result_payload = res["result"]
        return jsonify({
            "ok": result_payload.get("ok", True),
            "stdout": result_payload.get("stdout", ""),
            "stderr": result_payload.get("stderr", ""),
            "returncode": result_payload.get("returncode", 0),
            "cwd": result_payload.get("cwd", cwd),
            "duration_ms": res.get("duration_ms", 0),
            "action_id": res.get("action_id")
        }), 200
    
    return jsonify({
        "ok": False,
        "stdout": "",
        "stderr": res.get("error", "Command failed"),
        "returncode": -1,
        "cwd": cwd,
        "duration_ms": res.get("duration_ms", 0)
    }), 400

@terminal_bp.get("/api/terminal/info")
def terminal_info():
    adb = current_app.extensions["adb_manager"]
    try:
        serial = resolve_serial()
        code, stdout, _ = adb.run_raw(["-s", serial, "shell", "id && uname -a && pwd"])
        return jsonify(ok=True, output=stdout.strip())
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 400
