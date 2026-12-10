"""SQLite storage with FTS5 full-text search (free, local, no server)."""
import os
import re
import shutil
import sqlite3
import time

DB = os.getenv("DOCBRAIN_DB", "docbrain.db")


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, chars INT, added REAL, text TEXT, folder_id INTEGER);
    CREATE TABLE IF NOT EXISTS folders(id INTEGER PRIMARY KEY, name TEXT NOT NULL, parent_id INTEGER);
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(text, doc_id UNINDEXED, tokenize='porter unicode61');
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vocab USING fts5vocab(chunks, 'row');
    """)
    if "folder_id" not in {r["name"] for r in c.execute("PRAGMA table_info(docs)")}:  # databases from before folders
        c.execute("ALTER TABLE docs ADD COLUMN folder_id INTEGER")
    return c


def upload_dir() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(DB)), "uploads")


IMAGE_KINDS = ("jpg", "jpeg", "png")


def original_path(doc_id: int, kind: str) -> str:
    """Where the uploaded original is kept (for the viewer, downloads, and vision models)."""
    return os.path.join(upload_dir(), f"{doc_id}.{kind}")


image_path = original_path


def chunk(text: str, size=800, overlap=100):
    text = text.strip()
    i = 0
    while i < len(text):
        yield text[i:i + size]
        i += size - overlap


def add_doc(name: str, kind: str, text: str, folder_id: int | None = None) -> int:
    with conn() as c:
        cur = c.execute("INSERT INTO docs(name,kind,chars,added,text,folder_id) VALUES(?,?,?,?,?,?)", (name, kind, len(text), time.time(), text, folder_id))
        did = cur.lastrowid
        c.executemany("INSERT INTO chunks(text,doc_id) VALUES(?,?)", [(t, did) for t in chunk(text)])
    return did


def list_docs():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT id,name,kind,chars,added,folder_id FROM docs ORDER BY added DESC")]


def delete_doc(did: int):
    d = get_doc(did)
    if d:
        try: os.unlink(original_path(did, d["kind"]))
        except OSError: pass
    with conn() as c:
        c.execute("DELETE FROM chunks WHERE doc_id=?", (did,))
        c.execute("DELETE FROM docs WHERE id=?", (did,))


STOP = set("a an the of in on at to for from by with about and or but if is are was were be been am do does did has have had it its this that these those "
           "i me my we our you your he she they them his her their what who whom whose which when where why how can could should would will shall may might "
           "tell show give list please also any some there here as into than then so not no yes me us".split())


def understand(q: str, c=None) -> tuple[list[str], dict[str, str]]:
    """Words worth searching for (filler removed) plus likely spelling fixes against words that really occur in the documents."""
    import difflib
    words = [w for w in re.findall(r"[\w']+", q.lower().replace("'s", "")) if w]
    keep = [w for w in words if w not in STOP and len(w) > 1] or words
    fixes: dict[str, str] = {}
    unknown = [w for w in keep if len(w) >= 4 and w.isalpha()]
    if unknown:
        own = c is None
        c = c or conn()
        vocab = {r["term"]: r["doc"] for r in c.execute("SELECT term, doc FROM chunks_vocab")}
        if own: c.close()
        for w in unknown:
            if w in vocab or re.sub(r"(ies|es|s|ing|ed)$", "", w) in vocab:
                continue
            # the right word is one the documents use a lot (3+ chunks), with the same first two letters and similar length; a plain stem (industry -> industri) is not a typo
            near = [t for t, n in vocab.items() if n >= 3 and t[:2] == w[:2] and abs(len(t) - len(w)) <= 2 and not (w.endswith('y') and t == w[:-1] + 'i')]
            m = difflib.get_close_matches(w, near, n=1, cutoff=0.74)
            if m:
                fixes[w] = m[0]
    return keep + list(fixes.values()), fixes


def search(q: str, limit=5, doc_ids: list[int] | None = None):
    terms_list, _ = understand(q)
    terms = " OR ".join(f'"{w}"' for w in dict.fromkeys(terms_list) if w)
    if not terms:
        return []
    scope = ""
    args: list = [terms]
    if doc_ids is not None:
        if not doc_ids:
            return []
        scope = f" AND d.id IN ({','.join('?' * len(doc_ids))})"
        args += list(doc_ids)
    with conn() as c:
        rows = c.execute(
            "SELECT d.id doc_id, d.name, d.kind, snippet(chunks,0,'[',']','…',24) snippet, c.text "
            f"FROM chunks c JOIN docs d ON d.id=c.doc_id WHERE chunks MATCH ?{scope} ORDER BY rank LIMIT ?",
            (*args, limit)).fetchall()
    return [dict(r) for r in rows]


def get_doc(did: int):
    with conn() as c:
        r = c.execute("SELECT * FROM docs WHERE id=?", (did,)).fetchone()
    return dict(r) if r else None


# ---------------- folders ----------------
def list_folders():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT id,name,parent_id FROM folders ORDER BY name COLLATE NOCASE")]


def folder_exists(fid) -> bool:
    with conn() as c:
        return c.execute("SELECT 1 FROM folders WHERE id=?", (fid,)).fetchone() is not None


def add_folder(name: str, parent_id: int | None) -> int:
    with conn() as c:
        return c.execute("INSERT INTO folders(name,parent_id) VALUES(?,?)", (name, parent_id)).lastrowid


def descendants(fid: int) -> list[int]:
    """The folder and every folder below it."""
    kids: dict = {}
    for f in list_folders():
        kids.setdefault(f["parent_id"], []).append(f["id"])
    out, todo = [], [fid]
    while todo:
        x = todo.pop()
        out.append(x)
        todo += kids.get(x, [])
    return out


def update_folder(fid: int, name: str | None = None, parent_id=..., ) -> None:
    with conn() as c:
        if name:
            c.execute("UPDATE folders SET name=? WHERE id=?", (name, fid))
        if parent_id is not ...:
            c.execute("UPDATE folders SET parent_id=? WHERE id=?", (parent_id, fid))


def delete_folder(fid: int):
    """Delete a folder tree; documents inside move up to the deleted folder's parent."""
    with conn() as c:
        row = c.execute("SELECT parent_id FROM folders WHERE id=?", (fid,)).fetchone()
        ids = descendants(fid)
        q = ",".join("?" * len(ids))
        c.execute(f"UPDATE docs SET folder_id=? WHERE folder_id IN ({q})", (row["parent_id"] if row else None, *ids))
        c.execute(f"DELETE FROM folders WHERE id IN ({q})", ids)


def move_doc(did: int, folder_id: int | None):
    with conn() as c:
        c.execute("UPDATE docs SET folder_id=? WHERE id=?", (folder_id, did))


def copy_doc(did: int, folder_id: int | None) -> int | None:
    """Duplicate a document (text, search index and original file) into another folder."""
    d = get_doc(did)
    if not d:
        return None
    new = add_doc(d["name"], d["kind"], d["text"], folder_id)
    try:
        shutil.copyfile(original_path(did, d["kind"]), original_path(new, d["kind"]))
    except OSError:
        pass
    return new


def doc_ids_in(fid: int) -> list[int]:
    ids = descendants(fid)
    with conn() as c:
        return [r["id"] for r in c.execute(f"SELECT id FROM docs WHERE folder_id IN ({','.join('?' * len(ids))})", ids)]


def recent_images(limit=3, doc_ids: list[int] | None = None):
    with conn() as c:
        rows = c.execute("SELECT id,name,kind FROM docs WHERE kind IN ('jpg','jpeg','png') ORDER BY added DESC").fetchall()
    return [dict(r) for r in rows if doc_ids is None or r["id"] in doc_ids][:limit]
