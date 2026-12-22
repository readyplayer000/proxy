import sqlite3
import os
from datetime import datetime
from typing import List, Dict, Any
from core.logger import get_logger

logger = get_logger("antigravity.db")

class Database:
    def __init__(self, db_path: str = "models/antigravity.db"):
        self.db_path = db_path
        # Ensure parent directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        logger.info(f"Initializing SQLite database at {self.db_path}")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Alarms table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alarms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    time TEXT NOT NULL,
                    label TEXT,
                    repeat TEXT,
                    active INTEGER DEFAULT 1
                )
            """)
            
            # Reminders table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    time TEXT NOT NULL,
                    message TEXT NOT NULL,
                    active INTEGER DEFAULT 1
                )
            """)
            
            # Command history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS command_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    command TEXT NOT NULL,
                    intent TEXT,
                    status TEXT
                )
            """)
            
            # Profiles table (key-value settings)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS profiles (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            
            # Custom commands table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS custom_commands (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trigger_word TEXT UNIQUE,
                    command TEXT
                )
            """)

            # Seed default phonetic voice aliases
            cursor.execute("INSERT OR IGNORE INTO custom_commands (trigger_word, command) VALUES ('open obama', 'open youtube')")
            cursor.execute("INSERT OR IGNORE INTO custom_commands (trigger_word, command) VALUES ('open u tube', 'open youtube')")
            cursor.execute("INSERT OR IGNORE INTO custom_commands (trigger_word, command) VALUES ('open you tube', 'open youtube')")
            cursor.execute("INSERT OR IGNORE INTO custom_commands (trigger_word, command) VALUES ('hey proxy open youtube in edge browser', 'open youtube in edge')")
            cursor.execute("INSERT OR IGNORE INTO custom_commands (trigger_word, command) VALUES ('open youtube in edge browser', 'open youtube in edge')")
            
            # Notes table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()

    # --- Alarms Methods ---
    def add_alarm(self, time_str: str, label: str, repeat: str = "once") -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO alarms (time, label, repeat) VALUES (?, ?, ?)",
                (time_str, label, repeat)
            )
            conn.commit()
            return cursor.lastrowid

    def get_active_alarms(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM alarms WHERE active = 1")
            return [dict(row) for row in cursor.fetchall()]

    def deactivate_alarm(self, alarm_id: int):
        with self._get_connection() as conn:
            conn.cursor().execute("UPDATE alarms SET active = 0 WHERE id = ?", (alarm_id,))
            conn.commit()

    # --- Reminders Methods ---
    def add_reminder(self, time_str: str, message: str) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO reminders (time, message) VALUES (?, ?)",
                (time_str, message)
            )
            conn.commit()
            return cursor.lastrowid

    def get_active_reminders(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM reminders WHERE active = 1")
            return [dict(row) for row in cursor.fetchall()]

    def deactivate_reminder(self, reminder_id: int):
        with self._get_connection() as conn:
            conn.cursor().execute("UPDATE reminders SET active = 0 WHERE id = ?", (reminder_id,))
            conn.commit()

    # --- History Methods ---
    def log_command(self, command: str, intent: str, status: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO command_history (timestamp, command, intent, status) VALUES (?, ?, ?, ?)",
                (datetime.now().isoformat(), command, intent, status)
            )
            conn.commit()

    # --- Profiles / Settings Methods ---
    def set_setting(self, key: str, value: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO profiles (key, value) VALUES (?, ?)",
                (key, value)
            )
            conn.commit()

    def get_setting(self, key: str, default: str = None) -> str:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM profiles WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else default

    # --- Custom Commands (Macros) Methods ---
    def add_custom_command(self, trigger_word: str, command: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO custom_commands (trigger_word, command) VALUES (?, ?)",
                (trigger_word.lower().strip(), command.strip())
            )
            conn.commit()

    def get_custom_command(self, trigger_word: str) -> str:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT command FROM custom_commands WHERE trigger_word = ?",
                (trigger_word.lower().strip(),)
            )
            row = cursor.fetchone()
            return row[0] if row else None

    def get_all_custom_commands(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM custom_commands")
            return [dict(row) for row in cursor.fetchall()]

    def delete_custom_command(self, cmd_id: int):
        with self._get_connection() as conn:
            conn.cursor().execute("DELETE FROM custom_commands WHERE id = ?", (cmd_id,))
            conn.commit()

    # --- Notes Methods ---
    def add_note(self, content: str) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO notes (content) VALUES (?)", (content,))
            conn.commit()
            return cursor.lastrowid

    def get_notes(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM notes ORDER BY id DESC")
            return [dict(row) for row in cursor.fetchall()]

    def delete_note(self, note_id: int) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            conn.commit()
            return cursor.rowcount > 0

db = Database()
