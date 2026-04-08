import sqlite3

DB_PATH = "memory/memory.db"


def init_memory():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user TEXT,
        assistant TEXT
    )
    """)

    conn.commit()
    conn.close()


def save_conversation(user, assistant):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO conversations(user, assistant) VALUES (?, ?)",
        (user, assistant)
    )

    conn.commit()
    conn.close()


def get_last_conversations(limit=5):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT user, assistant FROM conversations ORDER BY id DESC LIMIT ?",
        (limit,)
    )

    rows = cursor.fetchall()
    conn.close()

    return rows[::-1]