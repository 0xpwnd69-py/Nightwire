import time
from typing import Any, Callable, Dict, Optional
from ..database.repositories import ActionRepository
from .adb_manager import ADBError
from .event_manager import event_bus

class CommandRunner:
    @staticmethod
    def execute(
        action_name: str,
        func: Callable[[], Any],
        target_device: Optional[str] = None,
        command_preview: Optional[str] = None
    ) -> Dict[str, Any]:
        action_id = ActionRepository.create_action(
            action_name=action_name,
            target_device=target_device,
            command_preview=command_preview
        )
        t0 = time.time()
        try:
            res = func()
            duration_ms = int((time.time() - t0) * 1000)
            result_str = res if isinstance(res, str) else ("Completed" if res is None else str(res))
            
            ActionRepository.update_action(
                action_id=action_id,
                status="SUCCEEDED",
                result=result_str,
                stdout=result_str
            )
            event_bus.emit(
                event_type="action_completed",
                title=f"{action_name} succeeded",
                message=f"Completed in {duration_ms}ms",
                severity="success",
                data={"action_id": action_id, "duration_ms": duration_ms}
            )
            return {
                "ok": True,
                "result": res,
                "error": None,
                "action_id": action_id,
                "duration_ms": duration_ms
            }
        except ADBError as exc:
            duration_ms = int((time.time() - t0) * 1000)
            err_msg = str(exc)
            status = "TIMED_OUT" if "timed out" in err_msg.lower() else "FAILED"
            ActionRepository.update_action(
                action_id=action_id,
                status=status,
                error_details=err_msg,
                stdout=exc.stdout,
                stderr=exc.stderr
            )
            event_bus.emit(
                event_type="action_failed",
                title=f"{action_name} failed",
                message=err_msg[:120],
                severity="error",
                data={"action_id": action_id, "duration_ms": duration_ms, "error": err_msg}
            )
            return {
                "ok": False,
                "result": None,
                "error": err_msg,
                "action_id": action_id,
                "duration_ms": duration_ms,
                "stdout": exc.stdout,
                "stderr": exc.stderr
            }
        except Exception as exc:
            duration_ms = int((time.time() - t0) * 1000)
            err_msg = str(exc)
            ActionRepository.update_action(
                action_id=action_id,
                status="FAILED",
                error_details=err_msg
            )
            event_bus.emit(
                event_type="action_failed",
                title=f"{action_name} error",
                message=err_msg[:120],
                severity="error",
                data={"action_id": action_id, "duration_ms": duration_ms}
            )
            return {
                "ok": False,
                "result": None,
                "error": err_msg,
                "action_id": action_id,
                "duration_ms": duration_ms
            }
