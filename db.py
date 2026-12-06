import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / "plantcare.db"


def get_connection():
    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def _managed_connection():
    connection = get_connection()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db():
    with _managed_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS scan_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id TEXT NOT NULL UNIQUE,
                image_name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                confidence REAL NOT NULL,
                timestamp TEXT NOT NULL
            )
        """)


def save_scan(result):
    report_id = str(result.get("report_id") or "").strip()
    class_name = str(result.get("class") or "").strip()
    if not report_id:
        raise ValueError("A scan must have a non-empty report_id.")
    if not class_name:
        raise ValueError("A scan must have a non-empty class.")

    try:
        confidence = float(result["confidence"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("A scan must have a numeric confidence.") from error
    if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
        raise ValueError("A scan confidence must be between 0 and 1.")

    image_name = str(result.get("image_name") or "Uploaded image")
    timestamp = str(result.get("timestamp") or "").strip()
    if not timestamp:
        raise ValueError("A scan must have a non-empty timestamp.")

    with _managed_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO scan_history
            (report_id, image_name, class_name, confidence, timestamp)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(report_id) DO NOTHING
        """, (report_id, image_name, class_name, confidence, timestamp))
        return cursor.rowcount == 1


def get_scans():
    with _managed_connection() as connection:
        rows = connection.execute("""
            SELECT id, report_id, image_name, class_name, confidence, timestamp
            FROM scan_history
            ORDER BY id DESC
        """).fetchall()
        return [dict(row) for row in rows]


def clear_scans():
    with _managed_connection() as connection:
        connection.execute("DELETE FROM scan_history")
