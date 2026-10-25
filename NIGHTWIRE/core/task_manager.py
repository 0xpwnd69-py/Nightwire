import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional
from ..database.repositories import TaskRepository
from .event_manager import event_bus

class BackgroundTaskManager:
    def __init__(self, max_workers: int = 4):
        self.executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="nightwire_task")
        self._lock = threading.Lock()
        self._active_tasks: Dict[str, Dict[str, Any]] = {}

    def submit_task(
        self,
        task_name: str,
        func: Callable[[threading.Event], Any],
        task_id: Optional[str] = None,
        target_device: Optional[str] = None
    ) -> str:
        run_id = TaskRepository.start_run(task_id=task_id, task_name=task_name, target_device=target_device)
        cancel_event = threading.Event()

        task_record = {
            "run_id": run_id,
            "task_id": task_id,
            "name": task_name,
            "target_device": target_device,
            "started_at": time.time(),
            "cancel_event": cancel_event,
            "status": "RUNNING",
            "progress": 0,
            "message": "Task started"
        }

        with self._lock:
            self._active_tasks[run_id] = task_record

        event_bus.emit(
            event_type="task_started",
            title=f"Started: {task_name}",
            message="Running in background",
            severity="info",
            data={"run_id": run_id}
        )

        def _worker():
            try:
                res = func(cancel_event)
                if cancel_event.is_set():
                    status = "CANCELLED"
                    out = "Task was cancelled by user."
                    err = "Cancelled"
                else:
                    status = "SUCCEEDED"
                    out = str(res) if res is not None else "Completed successfully"
                    err = None

                TaskRepository.complete_run(run_id=run_id, status=status, output=out, error=err)
                event_bus.emit(
                    event_type="task_finished",
                    title=f"Task {task_name} ({status})",
                    message=out[:100],
                    severity="success" if status == "SUCCEEDED" else "warning",
                    data={"run_id": run_id, "status": status}
                )
            except Exception as exc:
                err_msg = str(exc)
                TaskRepository.complete_run(run_id=run_id, status="FAILED", output="", error=err_msg)
                event_bus.emit(
                    event_type="task_finished",
                    title=f"Task {task_name} failed",
                    message=err_msg[:100],
                    severity="error",
                    data={"run_id": run_id, "status": "FAILED", "error": err_msg}
                )
            finally:
                with self._lock:
                    self._active_tasks.pop(run_id, None)

        self.executor.submit(_worker)
        return run_id

    def cancel_task(self, run_id: str) -> bool:
        with self._lock:
            t = self._active_tasks.get(run_id)
            if t:
                t["cancel_event"].set()
                t["status"] = "CANCELLING"
                return True
        return False

    def list_active_tasks(self) -> List[Dict[str, Any]]:
        with self._lock:
            res = []
            now = time.time()
            for r_id, t in self._active_tasks.items():
                res.append({
                    "run_id": r_id,
                    "name": t["name"],
                    "target_device": t["target_device"],
                    "duration_seconds": int(now - t["started_at"]),
                    "status": t["status"],
                    "progress": t["progress"],
                    "message": t["message"]
                })
            return res

task_runner = BackgroundTaskManager()
