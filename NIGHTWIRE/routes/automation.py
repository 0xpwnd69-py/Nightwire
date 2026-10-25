import json
from flask import Blueprint, current_app, jsonify, request
from ..database.repositories import TaskRepository
from ..core.task_manager import task_runner

automation_bp = Blueprint("automation", __name__)

def resolve_serial():
    device_mgr = current_app.extensions["device_manager"]
    payload = request.get_json(silent=True) or {}
    explicit = request.values.get("serial") or payload.get("serial")
    return device_mgr.resolve_target(explicit)

@automation_bp.get("/api/automation/tasks")
def list_tasks():
    defs = TaskRepository.list_definitions()
    return jsonify(ok=True, tasks=defs)

@automation_bp.post("/api/automation/tasks")
def create_task():
    data = request.get_json(force=True, silent=True) or {}
    name = str(data.get("name", "")).strip()
    desc = str(data.get("description", "")).strip()
    category = str(data.get("category", "custom")).strip()
    workflow = data.get("workflow", [])

    if not name or not workflow:
        return jsonify(ok=False, error="Task name and workflow steps are required."), 400

    tid = TaskRepository.create_definition(name, desc, category, json.dumps(workflow))
    return jsonify(ok=True, id=tid, message="Task created.")

@automation_bp.delete("/api/automation/tasks/<task_id>")
def delete_task(task_id):
    deleted = TaskRepository.delete_definition(task_id)
    if deleted:
        return jsonify(ok=True, message="Task deleted.")
    return jsonify(ok=False, error="Task not found."), 404

@automation_bp.post("/api/automation/run")
def run_task():
    service = current_app.extensions["automation_service"]
    data = request.get_json(force=True, silent=True) or {}
    task_id = data.get("task_id")
    if not task_id:
        return jsonify(ok=False, error="task_id is required."), 400

    try:
        serial = resolve_serial()
        run_id = service.run_task_definition(task_id, serial)
        return jsonify(ok=True, run_id=run_id, message="Task launched in background.")
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 400

@automation_bp.get("/api/automation/runs")
def list_runs():
    limit = request.args.get("limit", 30, type=int)
    runs = TaskRepository.list_runs(limit=limit)
    return jsonify(ok=True, runs=runs)

@automation_bp.get("/api/automation/active")
def list_active():
    active = task_runner.list_active_tasks()
    return jsonify(ok=True, active_tasks=active)

@automation_bp.post("/api/automation/cancel")
def cancel_task():
    data = request.get_json(force=True, silent=True) or {}
    run_id = data.get("run_id")
    if not run_id:
        return jsonify(ok=False, error="run_id is required."), 400
    success = task_runner.cancel_task(run_id)
    if success:
        return jsonify(ok=True, message="Cancellation signal sent.")
    return jsonify(ok=False, error="Task not found or already completed."), 404
