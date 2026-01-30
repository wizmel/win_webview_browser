import sqlite3
import os
import json
from datetime import datetime

DB_DIR = os.path.join(os.path.expanduser("~"), ".win_webview_browser")
DB_PATH = os.path.join(DB_DIR, "browser.db")


def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            title TEXT DEFAULT '',
            visit_count INTEGER DEFAULT 1,
            last_visited TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            title TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            filename TEXT DEFAULT '',
            path TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


# --- History ---

def add_history(url, title=""):
    conn = get_connection()
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute("SELECT id, visit_count FROM history WHERE url = ?", (url,))
    row = c.fetchone()
    if row:
        c.execute(
            "UPDATE history SET title = ?, visit_count = ?, last_visited = ? WHERE id = ?",
            (title or row["title"] if not title else title, row["visit_count"] + 1, now, row["id"]),
        )
    else:
        c.execute(
            "INSERT INTO history (url, title, last_visited) VALUES (?, ?, ?)",
            (url, title, now),
        )
    conn.commit()
    conn.close()


def get_history(limit=100):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, url, title, visit_count, last_visited FROM history ORDER BY last_visited DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_top_sites(limit=8):
    conn = get_connection()
    rows = conn.execute(
        "SELECT url, title, visit_count FROM history ORDER BY visit_count DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_history():
    conn = get_connection()
    conn.execute("DELETE FROM history")
    conn.commit()
    conn.close()


def delete_history_item(item_id):
    conn = get_connection()
    conn.execute("DELETE FROM history WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()


# --- Bookmarks ---

def add_bookmark(url, title=""):
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO bookmarks (url, title, created_at) VALUES (?, ?, ?)",
        (url, title, now),
    )
    conn.commit()
    conn.close()


def get_bookmarks():
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, url, title, created_at FROM bookmarks ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def remove_bookmark(bookmark_id):
    conn = get_connection()
    conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
    conn.commit()
    conn.close()


def is_bookmarked(url):
    conn = get_connection()
    row = conn.execute("SELECT id FROM bookmarks WHERE url = ?", (url,)).fetchone()
    conn.close()
    return row is not None


# --- Settings ---

def get_settings():
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def save_setting(key, value):
    conn = get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()
    conn.close()


def save_settings(data):
    """data is a dict of key-value pairs."""
    conn = get_connection()
    for k, v in data.items():
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (k, str(v)),
        )
    conn.commit()
    conn.close()


# --- Downloads ---

def add_download(url, filename="", path=""):
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO downloads (url, filename, path, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
        (url, filename, path, now),
    )
    conn.commit()
    conn.close()


def get_downloads(limit=50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, url, filename, path, status, created_at FROM downloads ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_download_status(download_id, status, path=""):
    conn = get_connection()
    if path:
        conn.execute(
            "UPDATE downloads SET status = ?, path = ? WHERE id = ?",
            (status, path, download_id),
        )
    else:
        conn.execute(
            "UPDATE downloads SET status = ? WHERE id = ?",
            (status, download_id),
        )
    conn.commit()
    conn.close()
