import os
import sqlite3
import threading
from pathlib import Path
from typing import Optional

DB_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "nightwire.db"

_local = threading.local()

def get_db_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target_path = Path(db_path) if db_path else DB_FILE
    target_path.parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(
        str(target_path),
        check_same_thread=False,
        timeout=15.0
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def init_database(db_path: Optional[Path] = None) -> None:
    conn = get_db_connection(db_path)
    with conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS schema_versions (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS actions (
            id TEXT PRIMARY KEY,
            action_name TEXT NOT NULL,
            target_device TEXT,
            status TEXT NOT NULL, -- QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED, TIMED_OUT
            start_time TEXT NOT NULL,
            completion_time TEXT,
            duration_ms INTEGER DEFAULT 0,
            result TEXT,
            error_details TEXT,
            stdout TEXT,
            stderr TEXT,
            command_preview TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_actions_created ON actions(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_actions_status ON actions(status);
        CREATE INDEX IF NOT EXISTS idx_actions_device ON actions(target_device);

        CREATE TABLE IF NOT EXISTS device_profiles (
            serial TEXT PRIMARY KEY,
            nickname TEXT,
            model TEXT,
            manufacturer TEXT,
            android_version TEXT,
            sdk_version TEXT,
            last_known_ip TEXT,
            last_known_port INTEGER,
            last_connected_at TEXT,
            auto_connect INTEGER DEFAULT 0,
            notes TEXT
        );

        CREATE TABLE IF NOT EXISTS task_definitions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            category TEXT NOT NULL, -- diagnostic, backup, cleanup, custom
            workflow_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS task_runs (
            id TEXT PRIMARY KEY,
            task_id TEXT,
            task_name TEXT NOT NULL,
            target_device TEXT,
            status TEXT NOT NULL, -- RUNNING, SUCCEEDED, FAILED, CANCELLED
            started_at TEXT NOT NULL,
            completed_at TEXT,
            duration_ms INTEGER DEFAULT 0,
            output TEXT,
            error TEXT,
            FOREIGN KEY(task_id) REFERENCES task_definitions(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_task_runs_started ON task_runs(started_at DESC);

        CREATE TABLE IF NOT EXISTS command_presets (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            category TEXT NOT NULL,
            command_args TEXT NOT NULL, -- JSON array of args
            is_readonly INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS captures (
            id TEXT PRIMARY KEY,
            capture_type TEXT NOT NULL, -- screenshot, recording
            filename TEXT NOT NULL,
            filepath TEXT NOT NULL,
            filesize INTEGER DEFAULT 0,
            duration_seconds REAL DEFAULT 0,
            serial TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_captures_created ON captures(created_at DESC);

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)

        # Insert default command presets if empty
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM command_presets")
        if cur.fetchone()[0] == 0:
            presets = [
                ("p1", "Battery Dump", "Detailed battery diagnostics via dumpsys", "Battery", '["dumpsys", "battery"]', 1),
                ("p2", "Memory Info", "System memory statistics from /proc/meminfo", "System", '["cat", "/proc/meminfo"]', 1),
                ("p3", "Uptime & Load", "Device uptime and idle times", "System", '["cat", "/proc/uptime"]', 1),
                ("p4", "Screen Dimensions", "Current physical and override screen resolution", "Display", '["wm", "size"]', 1),
                ("p5", "Screen Density", "Display density (DPI)", "Display", '["wm", "density"]', 1),
                ("p6", "Build Properties", "Complete Android build properties", "System", '["getprop"]', 1),
                ("p7", "Wi-Fi Status", "Current Wi-Fi connection and interface state", "Network", '["cmd", "wifi", "status"]', 1),
                ("p8", "Network Interfaces", "Active network interfaces and IP addresses", "Network", '["ip", "addr"]', 1),
                ("p9", "Third-party Packages", "List all non-system user installed packages", "Applications", '["pm", "list", "packages", "-3"]', 1),
                ("p10", "Storage Partitions", "Disk space usage of /data and /sdcard", "Storage", '["df", "-h", "/data", "/sdcard"]', 1),
                ("p11", "CPU Architecture", "CPU hardware and ABI info", "System", '["getprop", "ro.product.cpu.abi"]', 1),
                ("p12", "Installed Features", "System features supported by the device", "System", '["pm", "list", "features"]', 1),
            ]
            cur.executemany(
                "INSERT INTO command_presets (id, name, description, category, command_args, is_readonly, created_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now'))",
                presets
            )

        # Insert default task definitions if empty
        cur.execute("SELECT COUNT(*) FROM task_definitions")
        if cur.fetchone()[0] == 0:
            tasks = [
                ("t1", "Full Diagnostic Snapshot", "Collects battery, memory, storage, uptime, and network stats", "diagnostic",
                 '[{"name":"Battery","command":"battery"},{"name":"Storage","command":"storage"},{"name":"Memory","command":"memory"},{"name":"Uptime","command":"uptime"}]'),
                ("t2", "Package Inventory", "Extracts full list of third-party user applications", "inventory",
                 '[{"name":"Third-party Packages","command":"packages"}]'),
                ("t3", "Quick Health Check", "Verifies device response, screen state, and battery status", "diagnostic",
                 '[{"name":"Screen","command":"screen"},{"name":"Battery","command":"battery"}]'),
            ]
            cur.executemany(
                "INSERT INTO task_definitions (id, name, description, category, workflow_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, datetime('now'), datetime('now'))",
                tasks
            )

    conn.close()
