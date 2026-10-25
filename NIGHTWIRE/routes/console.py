import json
from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner
from ..database.repositories import PresetRepository
from ..core.adb_manager import SAFE_SHELL_COMMANDS

console_bp = Blueprint("console", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@console_bp.get("/api/console/presets")
def list_presets():
    presets = PresetRepository.list_presets()
    return jsonify(ok=True, presets=presets)

@console_bp.post("/api/console/presets")
def create_preset():
    data = request.get_json(force=True, silent=True) or {}
    name = str(data.get("name", "")).strip()
    desc = str(data.get("description", "")).strip()
    category = str(data.get("category", "Custom")).strip()
    args = data.get("args", [])
    if not name or not args or not isinstance(args, list):
        return jsonify(ok=False, error="Preset name and argument list are required."), 400
    
    pid = PresetRepository.create_preset(name, desc, category, args)
    return jsonify(ok=True, id=pid, message="Preset created.")

@console_bp.delete("/api/console/presets/<preset_id>")
def delete_preset(preset_id):
    deleted = PresetRepository.delete_preset(preset_id)
    if deleted:
        return jsonify(ok=True, message="Preset deleted.")
    return jsonify(ok=False, error="Preset not found or is read-only."), 400

@console_bp.post("/api/console/run")
def run_command():
    adb = current_app.extensions["adb_manager"]
    data = request.get_json(force=True, silent=True) or {}
    preset_id = data.get("preset_id")
    raw_args = data.get("args")

    args = []
    cmd_name = "Console Command"
    if preset_id:
        preset = PresetRepository.get_preset(preset_id)
        if not preset:
            return jsonify(ok=False, error="Preset not found."), 404
        args = json.loads(preset["command_args"])
        cmd_name = f"Preset: {preset['name']}"
    elif raw_args and isinstance(raw_args, list):
        args = [str(a) for a in raw_args]
        cmd_name = "Custom Shell Command"
    elif data.get("command_str"):
        cmd_str = str(data["command_str"]).strip()
        # Parse into args safely
        import shlex
        try:
            args = shlex.split(cmd_str)
        except Exception:
            args = cmd_str.split()
        cmd_name = f"Command: {args[0] if args else ''}"
    else:
        return jsonify(ok=False, error="Must specify preset_id, args, or command_str."), 400

    def _execute():
        serial = resolve_serial()
        return adb.shell(serial, args, timeout=30)

    res = CommandRunner.execute(
        action_name=cmd_name,
        func=_execute,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="adb shell " + " ".join(args)
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code
