"""Question bank saved in a local SQLite file so questions can be reused."""
import json
import sqlite3
import uuid
from pathlib import Path

DB = Path(__file__).parent / "question_bank.db"


def _conn():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS questions(
        id TEXT PRIMARY KEY, subject TEXT, type TEXT, difficulty TEXT, marks INTEGER,
        data TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    return c


def save(questions, subject: str) -> int:
    """Insert questions (skips exact duplicates of the same subject + question text)."""
    added = 0
    with _conn() as c:
        have = {(r[0], json.loads(r[1])["question"]) for r in c.execute("SELECT subject, data FROM questions")}
        for q in questions:
            if (subject, q["question"]) in have:
                continue
            c.execute("INSERT INTO questions(id, subject, type, difficulty, marks, data) VALUES(?,?,?,?,?,?)",
                      (uuid.uuid4().hex[:8], subject, q["type"], q["difficulty"], q["marks"], json.dumps(q)))
            added += 1
    return added


def search(subject="", qtype="", difficulty="", text=""):
    sql, args = "SELECT id, subject, data FROM questions WHERE 1=1", []
    for col, val in (("subject", subject), ("type", qtype), ("difficulty", difficulty)):
        if val:
            sql += f" AND {col}=?"
            args.append(val)
    if text:
        sql += " AND data LIKE ?"
        args.append(f"%{text}%")
    with _conn() as c:
        rows = c.execute(sql + " ORDER BY created DESC", args).fetchall()
    return [{"bank_id": r[0], "subject": r[1], **json.loads(r[2])} for r in rows]


def subjects():
    with _conn() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT subject FROM questions ORDER BY subject") if r[0]]


def delete(bank_id: str):
    with _conn() as c:
        c.execute("DELETE FROM questions WHERE id=?", (bank_id,))
