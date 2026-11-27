import sqlite3
from pathlib import Path

DB_PATH = Path("subscriptions.db")
TXT_PATH = Path("users.txt")

def main():
    if not DB_PATH.exists():
        raise FileNotFoundError("File not found")

    if not TXT_PATH.exists():
        raise FileNotFoundError("File users.txt not found")


    with open(TXT_PATH, "r", encoding="utf-8") as f:
        ids = [
            int(line.strip())
            for line in f
            if line.strip().isdigit()
        ]

    ids = list(set(ids))

    if not ids:
        print("ID not found")
        return

    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute("BEGIN")

        cur.executemany(
            """
            INSERT INTO subscriptions (user_id, subscription)
            VALUES (?, 0)
            ON CONFLICT(user_id) DO NOTHING
            """,
            [(uid,) for uid in ids]
        )

        conn.commit()
        print(f"Good. Add ID: {len(ids)}")
    finally:
        conn.close()
