"""SQLite storage with FTS5 full-text search (free, local, no server)."""
import os
import sqlite3
import time

DB = os.getenv("DOCBRAIN_DB", "docbrain.db")


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, chars INT, added REAL, text TEXT);
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(text, doc_id UNINDEXED, tokenize='porter unicode61');
    """)
    return c


def chunk(text: str, size=800, overlap=100):
    text = text.strip()
    i = 0
    while i < len(text):
        yield text[i:i + size]
        i += size - overlap


def add_doc(name: str, kind: str, text: str) -> int:
    with conn() as c:
        cur = c.execute("INSERT INTO docs(name,kind,chars,added,text) VALUES(?,?,?,?,?)", (name, kind, len(text), time.time(), text))
        did = cur.lastrowid
        c.executemany("INSERT INTO chunks(text,doc_id) VALUES(?,?)", [(t, did) for t in chunk(text)])
    return did


def list_docs():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT id,name,kind,chars,added FROM docs ORDER BY added DESC")]


def delete_doc(did: int):
    with conn() as c:
        c.execute("DELETE FROM chunks WHERE doc_id=?", (did,))
        c.execute("DELETE FROM docs WHERE id=?", (did,))


def search(q: str, limit=5):
    terms = " OR ".join(f'"{w}"' for w in q.replace('"', " ").split() if w)
    if not terms:
        return []
    with conn() as c:
        rows = c.execute(
            "SELECT d.id doc_id, d.name, snippet(chunks,0,'[',']','…',24) snippet, c.text "
            "FROM chunks c JOIN docs d ON d.id=c.doc_id WHERE chunks MATCH ? ORDER BY rank LIMIT ?",
            (terms, limit)).fetchall()
    return [dict(r) for r in rows]


def get_doc(did: int):
    with conn() as c:
        r = c.execute("SELECT * FROM docs WHERE id=?", (did,)).fetchone()
    return dict(r) if r else None
