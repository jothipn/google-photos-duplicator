import sqlite3
import os
from datetime import datetime, timezone

DB_PATH = os.environ.get("CACHE_DB_PATH", "cache.db")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS photo_hashes (
                media_id TEXT PRIMARY KEY,
                filename TEXT,
                creation_time TEXT,
                dhash TEXT,
                product_url TEXT,
                scanned_at TEXT
            )
        """)
        conn.commit()


def upsert_hash(media_id, filename, creation_time, dhash, product_url):
    scanned_at = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO photo_hashes (media_id, filename, creation_time, dhash, product_url, scanned_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(media_id) DO UPDATE SET
                filename=excluded.filename,
                creation_time=excluded.creation_time,
                dhash=excluded.dhash,
                product_url=excluded.product_url,
                scanned_at=excluded.scanned_at
            """,
            (media_id, filename, creation_time, dhash, product_url, scanned_at),
        )
        conn.commit()


def get_all_hashes():
    with _connect() as conn:
        rows = conn.execute(
            "SELECT media_id, filename, creation_time, dhash, product_url FROM photo_hashes ORDER BY creation_time"
        ).fetchall()
    return [dict(r) for r in rows]


def get_hashes_in_range(start_iso, end_iso):
    """
    Return hashes whose creation_time falls within [start_iso, end_iso].
    Both are ISO 8601 date strings (YYYY-MM-DD or full datetime).
    """
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT media_id, filename, creation_time, dhash, product_url
            FROM photo_hashes
            WHERE creation_time >= ? AND creation_time <= ?
            ORDER BY creation_time
            """,
            (start_iso, end_iso + "T23:59:59Z"),
        ).fetchall()
    return [dict(r) for r in rows]


def get_cached_ids():
    with _connect() as conn:
        rows = conn.execute("SELECT media_id FROM photo_hashes").fetchall()
    return {r["media_id"] for r in rows}


def get_scan_summary():
    with _connect() as conn:
        count = conn.execute("SELECT COUNT(*) as cnt FROM photo_hashes").fetchone()["cnt"]
        latest = conn.execute("SELECT MAX(scanned_at) as ts FROM photo_hashes").fetchone()["ts"]
    return {"total_cached": count, "last_scanned": latest}
