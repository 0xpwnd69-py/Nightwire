from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner

files_bp = Blueprint("files", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@files_bp.post("/api/files/list")
def list_files():
    service = current_app.extensions["file_manager_service"]
    data = request.get_json(silent=True) or {}
    remote_path = data.get("path") or "/sdcard/Download"

    def _list():
        serial = resolve_serial()
        return service.list_directory(serial, remote_path)

    res = CommandRunner.execute(
        action_name="List Directory",
        func=_list,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"ls -la {remote_path}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@files_bp.post("/api/files/pull")
def pull_file():
    service = current_app.extensions["file_manager_service"]
    data = request.get_json(silent=True) or {}
    remote_path = data.get("path", "").strip()

    def _pull():
        serial = resolve_serial()
        return service.pull_file(serial, remote_path)

    res = CommandRunner.execute(
        action_name="Pull File to PC",
        func=_pull,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"adb pull {remote_path}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@files_bp.post("/api/files/push")
def push_file():
    service = current_app.extensions["file_manager_service"]
    data = request.get_json(silent=True) or {}
    local_path = data.get("local", "").strip()
    remote_dest = data.get("remote", "/sdcard/Download/").strip()

    def _push():
        serial = resolve_serial()
        return service.push_file(serial, local_path, remote_dest)

    res = CommandRunner.execute(
        action_name="Push File to Device",
        func=_push,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"adb push {local_path} {remote_dest}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@files_bp.post("/api/files/mkdir")
def make_directory():
    service = current_app.extensions["file_manager_service"]
    data = request.get_json(silent=True) or {}
    path = data.get("path", "").strip()

    def _mkdir():
        serial = resolve_serial()
        return service.make_directory(serial, path)

    res = CommandRunner.execute(
        action_name="Create Directory",
        func=_mkdir,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"mkdir -p {path}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@files_bp.post("/api/files/delete")
def delete_file():
    service = current_app.extensions["file_manager_service"]
    data = request.get_json(silent=True) or {}
    path = data.get("path", "").strip()
    confirm = data.get("confirm", False)

    def _del():
        serial = resolve_serial()
        return service.delete_path(serial, path, confirm=confirm)

    res = CommandRunner.execute(
        action_name="Delete Path",
        func=_del,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"rm -rf {path}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@files_bp.post("/api/files/rename")
def rename_file():
    service = current_app.extensions["file_manager_service"]
    data = request.get_json(silent=True) or {}
    old_path = data.get("old_path", "").strip()
    new_name = data.get("new_name", "").strip()

    def _rename():
        serial = resolve_serial()
        return service.rename_path(serial, old_path, new_name)

    res = CommandRunner.execute(
        action_name="Rename Path",
        func=_rename,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"mv {old_path} -> {new_name}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code
