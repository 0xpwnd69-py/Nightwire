import json
import time
from typing import Any, Dict, List, Optional
from ..core.adb_manager import ADBManager, ADBError, SAFE_SHELL_COMMANDS
from ..core.task_manager import task_runner
from ..database.repositories import TaskRepository
from ..validation import valid_serial

class AutomationService:
    def __init__(self, adb: ADBManager):
        self.adb = adb

    def run_task_definition(self, task_id: str, target_serial: str) -> str:
        s = valid_serial(target_serial)
        definition = TaskRepository.get_definition(task_id)
        if not definition:
            raise ValueError(f"Task definition '{task_id}' not found.")

        task_name = definition["name"]
        workflow = json.loads(definition["workflow_json"])

        def _execute_workflow(cancel_event) -> str:
            results = []
            for idx, step in enumerate(workflow):
                if cancel_event.is_set():
                    results.append(f"Step {idx+1} skipped (task cancelled).")
                    break

                step_name = step.get("name", f"Step {idx+1}")
                cmd_key = step.get("command")
                results.append(f"--- Running: {step_name} ---")

                if cmd_key in SAFE_SHELL_COMMANDS:
                    args = SAFE_SHELL_COMMANDS[cmd_key]
                    shell_args = args[1:] if args[0] == "shell" else args
                    try:
                        out = self.adb.shell(s, shell_args, timeout=20)
                        results.append(out.strip())
                    except Exception as e:
                        results.append(f"ERROR: {e}")
                else:
                    results.append(f"Unsupported command key: {cmd_key}")
                
                time.sleep(0.3)

            return "\n\n".join(results)

        run_id = task_runner.submit_task(
            task_name=task_name,
            func=_execute_workflow,
            task_id=task_id,
            target_device=s
        )
        return run_id
