import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join("data", "posted_deals.db")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posted_deals (
            deal_id TEXT PRIMARY KEY,
            title TEXT,
            url TEXT,
            posted_at TEXT
        )
    ''')
    conn.commit()
    conn.close()


def is_deal_posted(deal_id: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM posted_deals WHERE deal_id = ?", (deal_id,))
    exists = cursor.fetchone() is not None
    conn.close()
    return exists


def mark_deal_posted(deal_id: str, title: str, url: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO posted_deals (deal_id, title, url, posted_at) VALUES (?, ?, ?, ?)",
        (deal_id, title, url, datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()
