"""
app/memory.py — Memória persistente SQLite
J.A.R.V.I.S. v4.0
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "jarvis_memory.db"

def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            ts TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS preferences (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            content TEXT NOT NULL,
            tags TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            summary TEXT,
            date TEXT NOT NULL
        );
        """)

def save_message(role: str, content: str):
    with _conn() as c:
        c.execute("INSERT INTO history (role, content, ts) VALUES (?,?,?)",
                  (role, content, datetime.now().isoformat()))

def get_recent_history(n: int = 30) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT role, content FROM history ORDER BY id DESC LIMIT ?", (n,)
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

def set_preference(key: str, value):
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO preferences (key, value, updated_at) VALUES (?,?,?)",
            (key, json.dumps(value), datetime.now().isoformat())
        )

def get_preference(key: str, default=None):
    with _conn() as c:
        row = c.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
    if row:
        return json.loads(row["value"])
    return default

def get_all_preferences() -> dict:
    with _conn() as c:
        rows = c.execute("SELECT key, value FROM preferences").fetchall()
    return {r["key"]: json.loads(r["value"]) for r in rows}

# ── Notes ─────────────────────────────────────────────────────────────────────

def save_note(content: str, title: str = "", tags: str = "") -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO notes (title, content, tags, created_at) VALUES (?,?,?,?)",
            (title, content, tags, datetime.now().strftime("%d/%m/%Y %H:%M"))
        )
        return cur.lastrowid

def list_notes(search: str = "") -> list:
    with _conn() as c:
        if search:
            rows = c.execute(
                "SELECT * FROM notes WHERE content LIKE ? OR title LIKE ? ORDER BY id DESC",
                (f"%{search}%", f"%{search}%")
            ).fetchall()
        else:
            rows = c.execute("SELECT * FROM notes ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]

def delete_note(note_id: int) -> bool:
    with _conn() as c:
        c.execute("DELETE FROM notes WHERE id=?", (note_id,))
    return True

def export_notes(fmt: str = "md") -> str:
    notes = list_notes()
    if not notes:
        return ""
    lines = []
    for n in notes:
        if fmt == "md":
            lines.append(f"## {n['title'] or 'Nota'} — {n['created_at']}")
            lines.append(n["content"])
            if n["tags"]:
                lines.append(f"*Tags: {n['tags']}*")
            lines.append("")
        else:
            lines.append(f"[{n['created_at']}] {n['title'] or 'Nota'}")
            lines.append(n["content"])
            lines.append("")
    return "\n".join(lines)

# ── Context summary ───────────────────────────────────────────────────────────

def get_context_summary() -> str:
    """Retorna um resumo do contexto para injetar no system prompt."""
    prefs = get_all_preferences()
    recent = get_recent_history(6)
    notes = list_notes()[:3]

    parts = []
    if prefs:
        parts.append("PREFERÊNCIAS DO USUÁRIO: " + json.dumps(prefs, ensure_ascii=False))
    if notes:
        titles = [n["title"] or n["content"][:40] for n in notes]
        parts.append("ÚLTIMAS NOTAS: " + "; ".join(titles))
    if recent:
        last = recent[-1]
        parts.append(f"ÚLTIMA INTERAÇÃO: {last['content'][:100]}")
    return "\n".join(parts)

init_db()
