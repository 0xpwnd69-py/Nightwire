import json
from pathlib import Path
from flask import Blueprint, current_app, jsonify, request
from ..database.repositories import ActionRepository, SettingsRepository
from ..core.command_runner import CommandRunner

settings_bp = Blueprint("settings", __name__)

CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config.json"

@settings_bp.get("/api/settings/all")
def get_all_settings():
    stored = SettingsRepository.get_all()
    # Also read active config file
    config = current_app.config.get("RAW_CONFIG", {})
    merged = {**config, **stored}
    return jsonify(ok=True, settings=merged)

@settings_bp.post("/api/settings/save")
def save_settings():
    data = request.get_json(force=True, silent=True) or {}
    for k, v in data.items():
        SettingsRepository.set(k, str(v))
    
    # Update config.json if adb_path or timeouts changed
    try:
        if CONFIG_PATH.is_file():
            cur_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        else:
            cur_cfg = {}
        for key in ("adb_path", "command_timeout_seconds", "output_limit_chars", "download_dir", "capture_dir"):
            if key in data:
                cur_cfg[key] = data[key]
        CONFIG_PATH.write_text(json.dumps(cur_cfg, indent=2), encoding="utf-8")
        current_app.config["RAW_CONFIG"] = cur_cfg
    except Exception:
        pass

    return jsonify(ok=True, message="Settings saved successfully.")

@settings_bp.post("/api/config/adb")
def set_adb_path():
    data = request.get_json(force=True, silent=True) or {}
    path = str(data.get("path", "")).strip()
    if path and not Path(path).is_file():
        return jsonify(ok=False, error="That file does not exist on PC."), 400

    SettingsRepository.set("adb_path", path)
    try:
        cur_cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.is_file() else {}
        cur_cfg["adb_path"] = path
        CONFIG_PATH.write_text(json.dumps(cur_cfg, indent=2), encoding="utf-8")
        current_app.config["RAW_CONFIG"] = cur_cfg
        current_app.extensions["adb_manager"].config["adb_path"] = path
    except Exception:
        pass

    return jsonify(ok=True, result="ADB path saved.")

@settings_bp.get("/api/history/list")
def list_history():
    limit = request.args.get("limit", 50, type=int)
    offset = request.args.get("offset", 0, type=int)
    status = request.args.get("status")
    device = request.args.get("device")
    query = request.args.get("q")

    actions = ActionRepository.list_actions(
        limit=limit,
        offset=offset,
        status=status if status else None,
        target_device=device if device else None,
        query=query if query else None
    )
    stats = ActionRepository.get_stats()
    return jsonify(ok=True, actions=actions, stats=stats)

@settings_bp.post("/api/history/clear")
def clear_history():
    data = request.get_json(force=True, silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify(ok=False, error="Confirmation required to clear history."), 400

    deleted = ActionRepository.clear_history()
    return jsonify(ok=True, deleted_count=deleted, message=f"Cleared {deleted} action records.")

@settings_bp.post("/api/export")
def export_data():
    service = current_app.extensions["export_manager_service"]
    data = request.get_json(force=True, silent=True) or {}
    export_type = data.get("type", "actions") # 'actions', 'packages', 'diagnostics'
    fmt = data.get("format", "json") # 'json', 'csv', 'txt'

    if export_type == "actions":
        res = service.export_actions(format_type=fmt)
    elif export_type == "packages":
        pkgs = data.get("packages", [])
        res = service.export_packages(pkgs, format_type=fmt)
    elif export_type == "diagnostics":
        rep = data.get("report", {})
        res = service.export_diagnostics(rep, format_type=fmt)
    else:
        return jsonify(ok=False, error=f"Unknown export type '{export_type}'."), 400

    return jsonify(ok=True, export=res)
