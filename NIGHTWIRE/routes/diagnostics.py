import json
from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner
from ..core.adb_manager import SAFE_SHELL_COMMANDS

diagnostics_bp = Blueprint("diagnostics", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@diagnostics_bp.post("/api/info")
def device_info():
    service = current_app.extensions["device_info_service"]
    device_mgr = current_app.extensions["device_manager"]
    
    def _fetch():
        serial = resolve_serial()
        info = service.get_full_info(serial)
        device_mgr.set_cached_info(serial, info)
        return info

    res = CommandRunner.execute(
        action_name="Device Info Snapshot",
        func=_fetch,
        target_device=device_mgr.get_selected_serial(),
        command_preview="getprop && dumpsys battery && df"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@diagnostics_bp.post("/api/diagnostics/run")
def run_diagnostics():
    service = current_app.extensions["diagnostics_service"]
    device_mgr = current_app.extensions["device_manager"]
    
    res = CommandRunner.execute(
        action_name="System Diagnostic Health Check",
        func=lambda: service.run_system_diagnostics(device_mgr.get_selected_serial()),
        target_device=device_mgr.get_selected_serial(),
        command_preview="Diagnostics check battery, storage, shell latency"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@diagnostics_bp.post("/api/safe-command")
def safe_command():
    adb = current_app.extensions["adb_manager"]
    data = request.get_json(force=True, silent=True) or {}
    key = str(data.get("command", "")).strip()

    if key not in SAFE_SHELL_COMMANDS:
        return jsonify(ok=False, error=f"Command '{key}' is not in the safe diagnostic allowlist."), 400

    def _run():
        serial = resolve_serial()
        args = SAFE_SHELL_COMMANDS[key]
        shell_args = args[1:] if args[0] == "shell" else args
        return adb.shell(serial, shell_args, timeout=20)

    res = CommandRunner.execute(
        action_name=f"Diagnostic: {key}",
        func=_run,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="adb shell " + " ".join(SAFE_SHELL_COMMANDS[key])
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@diagnostics_bp.post("/api/tcp-check")
def tcp_check():
    service = current_app.extensions["diagnostics_service"]
    data = request.get_json(force=True, silent=True) or {}
    host = data.get("host")
    port = data.get("port")

    res = CommandRunner.execute(
        action_name="Private LAN TCP Probe",
        func=lambda: service.tcp_probe(host, port),
        target_device=f"{host}:{port}",
        command_preview=f"TCP Probe to {host}:{port}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@diagnostics_bp.post("/api/reboot")
def reboot():
    adb = current_app.extensions["adb_manager"]
    data = request.get_json(force=True, silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify(ok=False, error="Explicit confirmation required to reboot device."), 400

    def _do_reboot():
        serial = resolve_serial()
        return adb.run(["-s", serial, "reboot"], timeout=10)

    res = CommandRunner.execute(
        action_name="Reboot Device",
        func=_do_reboot,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="adb reboot"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@diagnostics_bp.post("/api/logcat")
def read_logcat():
    service = current_app.extensions["logcat_service"]
    data = request.get_json(silent=True) or {}
    limit = data.get("limit", 250)
    lvl = data.get("level")
    tag = data.get("tag")
    query = data.get("query")

    def _fetch():
        serial = resolve_serial()
        return service.read_logcat(serial, limit=limit, level_filter=lvl, tag_filter=tag, search_query=query)

    res = CommandRunner.execute(
        action_name="Read Logcat",
        func=_fetch,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"adb logcat -t {limit}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@diagnostics_bp.post("/api/logcat/clear")
def clear_logcat():
    service = current_app.extensions["logcat_service"]
    def _clear():
        serial = resolve_serial()
        return service.clear_buffer(serial)

    res = CommandRunner.execute(
        action_name="Clear Logcat Buffer",
        func=_clear,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="adb logcat -c"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code
