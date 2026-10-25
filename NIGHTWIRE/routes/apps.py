from flask import Blueprint, current_app, jsonify, request
from ..core.command_runner import CommandRunner

apps_bp = Blueprint("apps", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@apps_bp.post("/api/apps")
def list_apps():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    filter_type = data.get("filter", "all")

    def _list():
        serial = resolve_serial()
        return service.list_packages(serial, filter_type=filter_type)

    res = CommandRunner.execute(
        action_name=f"List Packages ({filter_type})",
        func=_list,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"pm list packages {filter_type}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/launchables")
def list_launchables():
    service = current_app.extensions["app_manager_service"]
    def _list():
        serial = resolve_serial()
        return service.list_launchables(serial)

    res = CommandRunner.execute(
        action_name="List Launchable Activities",
        func=_list,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview="cmd package query-activities --brief -a android.intent.action.MAIN"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/apps/details")
def app_details():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    pkg = data.get("package", "").strip()

    def _details():
        serial = resolve_serial()
        return service.get_package_info(serial, pkg)

    res = CommandRunner.execute(
        action_name=f"Inspect Package: {pkg}",
        func=_details,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"dumpsys package {pkg}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/launch")
def launch_app():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    pkg = data.get("package", "").strip()

    def _launch():
        serial = resolve_serial()
        return service.launch(serial, pkg)

    res = CommandRunner.execute(
        action_name=f"Launch App: {pkg}",
        func=_launch,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"monkey -p {pkg} 1"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/force-stop")
def force_stop_app():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    pkg = data.get("package", "").strip()
    confirm = data.get("confirm", False)

    def _stop():
        serial = resolve_serial()
        return service.force_stop(serial, pkg, confirm=confirm)

    res = CommandRunner.execute(
        action_name=f"Force-Stop: {pkg}",
        func=_stop,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"am force-stop {pkg}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/install")
def install_apk():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    path = data.get("path", "").strip()
    confirm = data.get("confirm", False)

    def _install():
        serial = resolve_serial()
        return service.install_apk(serial, path, confirm=confirm)

    res = CommandRunner.execute(
        action_name="Install APK",
        func=_install,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"adb install -r {path}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/uninstall")
def uninstall_app():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    pkg = data.get("package", "").strip()
    keep_data = data.get("keep_data", False)
    confirm = data.get("confirm", False)

    def _uninstall():
        serial = resolve_serial()
        return service.uninstall_package(serial, pkg, keep_data=keep_data, confirm=confirm)

    res = CommandRunner.execute(
        action_name=f"Uninstall: {pkg}",
        func=_uninstall,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"adb uninstall {pkg}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code

@apps_bp.post("/api/settings")
def open_settings():
    service = current_app.extensions["app_manager_service"]
    data = request.get_json(silent=True) or {}
    page = data.get("page", "settings")

    def _open():
        serial = resolve_serial()
        return service.open_settings_page(serial, page)

    res = CommandRunner.execute(
        action_name=f"Open Settings: {page}",
        func=_open,
        target_device=current_app.extensions["device_manager"].get_selected_serial(),
        command_preview=f"am start -a android.settings.{page.upper()}"
    )
    status_code = 200 if res["ok"] else 400
    return jsonify(res), status_code
