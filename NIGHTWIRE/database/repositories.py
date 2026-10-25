import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from .database import get_db_connection

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

class ActionRepository:
    @staticmethod
    def create_action(action_name: str, target_device: Optional[str] = None, command_preview: Optional[str] = None) -> str:
        action_id = str(uuid.uuid4())
        start_time = now_iso()
        conn = get_db_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO actions (id, action_name, target_device, status, start_time, command_preview, created_at)
                VALUES (?, ?, ?, 'RUNNING', ?, ?, ?)
                """,
                (action_id, action_name, target_device, start_time, command_preview or "", start_time)
            )
        conn.close()
        return action_id

    @staticmethod
    def update_action(
        action_id: str,
        status: str,
        result: Optional[str] = None,
        error_details: Optional[str] = None,
        stdout: Optional[str] = None,
        stderr: Optional[str] = None
    ) -> None:
        completion_time = now_iso()
        conn = get_db_connection()
        with conn:
            cur = conn.cursor()
            cur.execute("SELECT start_time FROM actions WHERE id = ?", (action_id,))
            row = cur.fetchone()
            duration_ms = 0
            if row and row["start_time"]:
                try:
                    start_dt = datetime.fromisoformat(row["start_time"])
                    end_dt = datetime.fromisoformat(completion_time)
                    duration_ms = int((end_dt - start_dt).total_seconds() * 1000)
                except Exception:
                    pass
            
            cur.execute(
                """
                UPDATE actions
                SET status = ?, completion_time = ?, duration_ms = ?,
                    result = ?, error_details = ?, stdout = ?, stderr = ?
                WHERE id = ?
                """,
                (
                    status,
                    completion_time,
                    duration_ms,
                    str(result or "") if result is not None else None,
                    str(error_details or "") if error_details is not None else None,
                    str(stdout or "") if stdout is not None else None,
                    str(stderr or "") if stderr is not None else None,
                    action_id
                )
            )
        conn.close()

    @staticmethod
    def get_action(action_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM actions WHERE id = ?", (action_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def list_actions(
        limit: int = 50,
        offset: int = 0,
        status: Optional[str] = None,
        target_device: Optional[str] = None,
        query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        sql = "SELECT * FROM actions WHERE 1=1"
        params: List[Any] = []

        if status:
            sql += " AND status = ?"
            params.append(status)
        if target_device:
            sql += " AND target_device = ?"
            params.append(target_device)
        if query:
            sql += " AND (action_name LIKE ? OR result LIKE ? OR error_details LIKE ?)"
            q = f"%{query}%"
            params.extend([q, q, q])

        sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cur.execute(sql, params)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def clear_history() -> int:
        conn = get_db_connection()
        with conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM actions")
            deleted = cur.rowcount
        conn.close()
        return deleted

    @staticmethod
    def get_stats() -> Dict[str, int]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT status, COUNT(*) as cnt FROM actions GROUP BY status")
        rows = cur.fetchall()
        conn.close()
        stats = {"total": 0, "succeeded": 0, "failed": 0, "running": 0, "timed_out": 0}
        for r in rows:
            st = str(r["status"]).lower()
            cnt = int(r["cnt"])
            stats["total"] += cnt
            if st in stats:
                stats[st] = cnt
        return stats


class DeviceProfileRepository:
    @staticmethod
    def upsert_profile(
        serial: str,
        nickname: Optional[str] = None,
        model: Optional[str] = None,
        manufacturer: Optional[str] = None,
        android_version: Optional[str] = None,
        sdk_version: Optional[str] = None,
        ip: Optional[str] = None,
        port: Optional[int] = None
    ) -> None:
        conn = get_db_connection()
        with conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO device_profiles (
                    serial, nickname, model, manufacturer, android_version, sdk_version,
                    last_known_ip, last_known_port, last_connected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(serial) DO UPDATE SET
                    nickname = COALESCE(excluded.nickname, device_profiles.nickname),
                    model = COALESCE(excluded.model, device_profiles.model),
                    manufacturer = COALESCE(excluded.manufacturer, device_profiles.manufacturer),
                    android_version = COALESCE(excluded.android_version, device_profiles.android_version),
                    sdk_version = COALESCE(excluded.sdk_version, device_profiles.sdk_version),
                    last_known_ip = COALESCE(excluded.last_known_ip, device_profiles.last_known_ip),
                    last_known_port = COALESCE(excluded.last_known_port, device_profiles.last_known_port),
                    last_connected_at = datetime('now')
                """,
                (serial, nickname, model, manufacturer, android_version, sdk_version, ip, port)
            )
        conn.close()

    @staticmethod
    def get_profile(serial: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM device_profiles WHERE serial = ?", (serial,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def list_profiles() -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM device_profiles ORDER BY last_connected_at DESC")
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def update_nickname(serial: str, nickname: str) -> None:
        conn = get_db_connection()
        with conn:
            conn.execute("UPDATE device_profiles SET nickname = ? WHERE serial = ?", (nickname, serial))
        conn.close()


class TaskRepository:
    @staticmethod
    def list_definitions() -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM task_definitions ORDER BY name ASC")
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def get_definition(task_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM task_definitions WHERE id = ?", (task_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def create_definition(name: str, description: str, category: str, workflow_json: str) -> str:
        tid = "t_" + str(uuid.uuid4())[:8]
        conn = get_db_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO task_definitions (id, name, description, category, workflow_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, datetime('now'), datetime('now'))
                """,
                (tid, name, description, category, workflow_json)
            )
        conn.close()
        return tid

    @staticmethod
    def delete_definition(task_id: str) -> bool:
        conn = get_db_connection()
        with conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM task_definitions WHERE id = ?", (task_id,))
            deleted = cur.rowcount > 0
        conn.close()
        return deleted

    @staticmethod
    def start_run(task_id: Optional[str], task_name: str, target_device: Optional[str]) -> str:
        run_id = str(uuid.uuid4())
        started_at = now_iso()
        conn = get_db_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO task_runs (id, task_id, task_name, target_device, status, started_at)
                VALUES (?, ?, ?, ?, 'RUNNING', ?)
                """,
                (run_id, task_id, task_name, target_device, started_at)
            )
        conn.close()
        return run_id

    @staticmethod
    def complete_run(run_id: str, status: str, output: str, error: Optional[str] = None) -> None:
        completed_at = now_iso()
        conn = get_db_connection()
        with conn:
            cur = conn.cursor()
            cur.execute("SELECT started_at FROM task_runs WHERE id = ?", (run_id,))
            row = cur.fetchone()
            duration_ms = 0
            if row and row["started_at"]:
                try:
                    s = datetime.fromisoformat(row["started_at"])
                    e = datetime.fromisoformat(completed_at)
                    duration_ms = int((e - s).total_seconds() * 1000)
                except Exception:
                    pass
            cur.execute(
                """
                UPDATE task_runs
                SET status = ?, completed_at = ?, duration_ms = ?, output = ?, error = ?
                WHERE id = ?
                """,
                (status, completed_at, duration_ms, output, error, run_id)
            )
        conn.close()

    @staticmethod
    def list_runs(limit: int = 30) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM task_runs ORDER BY started_at DESC LIMIT ?", (limit,))
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]


class PresetRepository:
    @staticmethod
    def list_presets() -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM command_presets ORDER BY category ASC, name ASC")
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def get_preset(preset_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM command_presets WHERE id = ?", (preset_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def create_preset(name: str, description: str, category: str, command_args: List[str]) -> str:
        pid = "p_" + str(uuid.uuid4())[:8]
        conn = get_db_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO command_presets (id, name, description, category, command_args, is_readonly, created_at)
                VALUES (?, ?, ?, ?, ?, 0, datetime('now'))
                """,
                (pid, name, description, category, json.dumps(command_args))
            )
        conn.close()
        return pid

    @staticmethod
    def delete_preset(preset_id: str) -> bool:
        conn = get_db_connection()
        with conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM command_presets WHERE id = ? AND is_readonly = 0", (preset_id,))
            deleted = cur.rowcount > 0
        conn.close()
        return deleted


class CaptureRepository:
    @staticmethod
    def add_capture(
        capture_type: str,
        filename: str,
        filepath: str,
        filesize: int,
        duration_seconds: float = 0.0,
        serial: Optional[str] = None
    ) -> str:
        cid = str(uuid.uuid4())
        conn = get_db_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO captures (id, capture_type, filename, filepath, filesize, duration_seconds, serial, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (cid, capture_type, filename, filepath, filesize, duration_seconds, serial)
            )
        conn.close()
        return cid

    @staticmethod
    def list_captures(limit: int = 50, capture_type: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        cur = conn.cursor()
        if capture_type:
            cur.execute("SELECT * FROM captures WHERE capture_type = ? ORDER BY created_at DESC LIMIT ?", (capture_type, limit))
        else:
            cur.execute("SELECT * FROM captures ORDER BY created_at DESC LIMIT ?", (limit,))
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def delete_capture(cid: str) -> Optional[str]:
        conn = get_db_connection()
        filepath = None
        with conn:
            cur = conn.cursor()
            cur.execute("SELECT filepath FROM captures WHERE id = ?", (cid,))
            row = cur.fetchone()
            if row:
                filepath = row["filepath"]
                cur.execute("DELETE FROM captures WHERE id = ?", (cid,))
        conn.close()
        return filepath


class SettingsRepository:
    @staticmethod
    def get(key: str, default: Optional[str] = None) -> Optional[str]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cur.fetchone()
        conn.close()
        return row["value"] if row else default

    @staticmethod
    def set(key: str, value: str) -> None:
        conn = get_db_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, datetime('now'))
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
                """,
                (key, str(value))
            )
        conn.close()

    @staticmethod
    def get_all() -> Dict[str, str]:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT key, value FROM settings")
        rows = cur.fetchall()
        conn.close()
        return {r["key"]: r["value"] for r in rows}
