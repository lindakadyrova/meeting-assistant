
import sqlite3
from pathlib import Path

DB_PATH = Path("data/meeting_assistant.db")


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting TEXT NOT NULL,
                method TEXT NOT NULL,
                owner TEXT NOT NULL,
                task TEXT NOT NULL,
                deadline TEXT
            )
        """)

def save_tasks(tasks, meeting, method):
    with sqlite3.connect(DB_PATH) as connection:
        for item in tasks:
            connection.execute("""
                INSERT INTO tasks (meeting, method, owner, task, deadline)
                VALUES (?, ?, ?, ?, ?)
            """, (
                meeting,
                method,
                item["owner"],
                item["task"],
                item["deadline"]
            ))

if __name__ == "__main__":
    init_db()
    print("Datenbank erfolgreich erstellt!")
