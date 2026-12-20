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
    CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, topic TEXT, fact TEXT, sources TEXT, origin TEXT, created REAL, used INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, title TEXT, updated REAL, json TEXT);
    CREATE TABLE IF NOT EXISTS voice_reports(doc_id INTEGER PRIMARY KEY, created REAL, json TEXT);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, detail TEXT, tokens INT DEFAULT 0, ms INT DEFAULT 0);
    CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(text, mem_id UNINDEXED, tokenize='porter unicode61');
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
        c.execute("DELETE FROM voice_reports WHERE doc_id=?", (did,))


# function words of Hindi and Gujarati, so a question in those languages is searched by its content words
STOP_INDIC = set("की का के कि है हैं था थी थे हुई हुआ हुए और से में पर को ने कब क्या कौन किसने कैसे कहाँ यह वह इस उस एक भी तो ही कर करता करती किया गया गई गए रहा रही रहे "
                 "आहे आहेत होता होती होते आणि किंवा काय कधी कोण कसे कुठे हे ते या त्या मी तू तुम्ही आम्ही केले केली झाले झाली मध्ये साठी पासून वर ला चा ची चे चं ना "
                 "છે છો હતો હતી હતા અને ના ની નો નું નાં માં થી પર ને કે કોણ ક્યારે શું કેવી કેવો કેવું આ તે એક પણ કરે કર્યું કરી થયું હતું".split())
STOP = set("a an the of in on at to for from by with about and or but if is are was were be been am do does did has have had many much it its this that these those "
           "i me my we our you your he she they them his her their what who whom whose which when where why how can could should would will shall may might "
           "tell show give list please also any some there here as into than then so not no yes me us".split())


# everyday words for things files call by another name ("how many people work" -> the file says "employees"/"headcount")
SYNONYMS = {"people": ["employees", "headcount"], "persons": ["employees", "headcount"], "person": ["employee"], "workers": ["employees", "headcount"], "staff": ["employees", "headcount"], "manpower": ["employees", "headcount"],
            "workforce": ["employees", "headcount"], "owner": ["founder", "chairman"], "boss": ["chairman", "founder"], "started": ["founded", "established"], "begin": ["founded"],
            "income": ["revenue", "turnover", "sales"], "earn": ["revenue", "turnover"], "earnings": ["revenue", "turnover"], "make": ["products", "manufacturing"], "makes": ["products", "manufacturing"],
            "located": ["headquarters"], "address": ["headquarters"], "office": ["headquarters"], "countries": ["exports"], "abroad": ["exports"], "sell": ["products", "sales"]}


def understand(q: str, c=None) -> tuple[list[str], dict[str, str]]:
    """Words worth searching for (filler removed) plus likely spelling fixes against words that really occur in the documents."""
    import difflib
    words = [w for w in re.findall(r"[\w'\u0900-\u097F\u0A80-\u0AFF]+", q.lower().replace("'s", "")) if w]  # keep Hindi and Gujarati vowel signs inside their words
    keep = [w for w in words if w not in STOP and w not in STOP_INDIC and len(w) > 1] or words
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
    extra = [x for w in keep for x in SYNONYMS.get(w, [])]
    return list(dict.fromkeys(keep + list(fixes.values()) + extra)), fixes


def _name_words(name: str) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9]+", name.lower()) if w}


def search(q: str, limit=5, doc_ids: list[int] | None = None):
    """Full-text hits first; then chunks of files whose NAME matches the question (a sales_2026.csv answers "sales report" even if the
    cells never say "sales"). Files are ranked by how many question words their name shares."""
    terms_list, _ = understand(q)
    words = [w for w in dict.fromkeys(terms_list) if w]
    if not words:
        return []
    if doc_ids is not None and not doc_ids:
        return []
    scope, args = "", []
    if doc_ids is not None:
        scope = f" AND d.id IN ({','.join('?' * len(doc_ids))})"
        args = list(doc_ids)
    match = " OR ".join(f'"{w}"' for w in words)
    with conn() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT d.id doc_id, d.name, d.kind, snippet(chunks,0,'[',']','…',24) snippet, c.text "
            f"FROM chunks c JOIN docs d ON d.id=c.doc_id WHERE chunks MATCH ?{scope} ORDER BY rank LIMIT ?",
            (match, *args, max(limit * 8, 30))).fetchall()]
        if len(rows) > limit:  # rerank: a chunk with a rare question word ("employees") beats one that only repeats common ones ("hari krishna")
            import math
            n = max(1, c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
            idf = {}
            for w in words:
                df = c.execute("SELECT MAX(doc) FROM chunks_vocab WHERE term LIKE ?", (w[:5].replace("%", "") + "%",)).fetchone()[0] or 0
                idf[w] = math.log((n + 1) / (df + 1)) + 0.1
            def score(r):
                low = r["text"].lower()
                nw = _name_words(r["name"])
                body = sum(idf[w] * (1 + math.log(1 + min(low.count(w[:5]), 3))) for w in words if w[:5] in low)
                named = sum(2 * idf[w] for w in words if len(w) >= 4 and any(x.startswith(w[:4]) for x in nw))  # a word in the file name says what the file is about
                return (body + named) / (1 + len(r["text"]) / 3000)
            rows = sorted(rows, key=score, reverse=True)[:limit]
        if len(rows) < limit:
            have = {(r["doc_id"], r["text"]) for r in rows}
            pre = {w[:4] for w in words if len(w) >= 3}
            named = []
            for d in c.execute(f"SELECT id, name, kind FROM docs d WHERE 1=1{scope}", args).fetchall():
                score = sum(1 for nw in _name_words(d["name"]) if any(nw.startswith(p) or p.startswith(nw[:4]) for p in pre if len(nw) >= 3))
                if score:
                    named.append((score, d))
            for _, d in sorted(named, key=lambda x: -x[0]):
                for ch in c.execute("SELECT text FROM chunks WHERE doc_id=? LIMIT 2", (d["id"],)).fetchall():
                    if (d["id"], ch["text"]) not in have and len(rows) < limit:
                        rows.append({"doc_id": d["id"], "name": d["name"], "kind": d["kind"], "snippet": ch["text"][:160], "text": ch["text"]}); have.add((d["id"], ch["text"]))
    return rows


def sample(doc_ids: list[int], limit=4):
    """The opening content of each chosen file. Used when the user explicitly picked files/folders but no word matched:
    their choice is the context, so let the model look at it rather than answering 'nothing found'."""
    if not doc_ids:
        return []
    with conn() as c:
        rows = c.execute(f"SELECT d.id doc_id, d.name, d.kind, c.text FROM docs d JOIN chunks c ON c.doc_id=d.id WHERE d.id IN ({','.join('?' * len(doc_ids))}) "
                         "AND c.rowid IN (SELECT MIN(rowid) FROM chunks GROUP BY doc_id) ORDER BY d.name LIMIT ?", (*doc_ids, limit)).fetchall()
    return [{**dict(r), "snippet": r["text"][:160]} for r in rows]


VOICE_WORDS = re.compile(r"\b(sentiment|emotion\w*|tone|mood|feel\w*|conversation\w*|calls?|recordings?|recorded|voices?|audio|speak(?:er|ers|ing)?|spoken|said|customer calls?|angry|happy|upset|satisf\w+)\b", re.I)


def voice_hits(question: str, doc_ids: list[int] | None = None, limit: int = 4) -> list[dict]:
    """Questions about the sentiment, emotion or tone of conversations are about the analysed recordings, whose reports are saved with them.
    Returns their summaries and tone as excerpts (the plain word search cannot find them: the question says "sentiment", the text says "Excited")."""
    if not VOICE_WORDS.search(question):
        return []
    import json
    with conn() as c:
        rows = c.execute("SELECT v.doc_id, d.name, v.json FROM voice_reports v JOIN docs d ON d.id=v.doc_id ORDER BY v.created DESC").fetchall()
    out = []
    for r in rows:
        if doc_ids is not None and r["doc_id"] not in doc_ids:
            continue
        j = json.loads(r["json"]); o, st = j["overall"], j["stats"]
        lines = [f"Voice recording analysis. Language: {j['language_name']}. Length {j['duration']} s. Overall tone of voice: {o['emotion']} ({o['energy_trend']} energy). Sentiment of the words: {o['sentiment']}.",
                 f"Pace {st['words_per_minute']} words per minute, pitch {st['pitch_hz']} Hz.", f"Summary: {j.get('summary', '')}"]
        lines += [f"[{int(sg['start'] // 60):02d}:{int(sg['start'] % 60):02d}] {sg['emotion']} ({int(sg['confidence'] * 100)}%): {sg['en'] or sg['text']}" for sg in j["segments"][:14]]
        for m in j.get("mismatches", []):
            lines.append(f"Tone and words disagree at {m['time']}: the words are {m['words']} but the voice sounds {m['tone']}: {m['text']}")
        text = "\n".join(lines)
        out.append({"doc_id": r["doc_id"], "name": r["name"], "kind": "audio", "text": text, "snippet": text[:160]})
        if len(out) >= limit:
            break
    return out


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


# ---------------- memory: what DocBrain has learned from earlier answers ----------------
def _norm_topic(q: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", q.lower()))[:200]


def mem_add(question: str, fact: str, sources: list[str], origin: str) -> int:
    """Remember a finished answer (one note per topic: asking the same thing again refreshes the note)."""
    import json, time
    topic = _norm_topic(question)
    with conn() as c:
        old = c.execute("SELECT id FROM memory WHERE topic=?", (topic,)).fetchone()
        if old:
            c.execute("UPDATE memory SET fact=?, sources=?, origin=?, created=? WHERE id=?", (fact, json.dumps(sources), origin, time.time(), old["id"]))
            c.execute("DELETE FROM memory_fts WHERE mem_id=?", (old["id"],))
            mid = old["id"]
        else:
            mid = c.execute("INSERT INTO memory(topic,fact,sources,origin,created) VALUES(?,?,?,?,?)", (topic, fact, json.dumps(sources), origin, time.time())).lastrowid
        c.execute("INSERT INTO memory_fts(text, mem_id) VALUES(?,?)", (f"{question}\n{fact}", mid))
        extra = c.execute("SELECT id FROM memory ORDER BY created DESC LIMIT -1 OFFSET 500").fetchall()  # keep the newest 500
        for r in extra:
            c.execute("DELETE FROM memory WHERE id=?", (r["id"],)); c.execute("DELETE FROM memory_fts WHERE mem_id=?", (r["id"],))
    return mid


def mem_search(q: str, limit: int = 2) -> list[dict]:
    terms_list, _ = understand(q)
    words = [w for w in dict.fromkeys(terms_list) if w]
    if not words:
        return []
    with conn() as c:
        rows = c.execute("SELECT m.id, m.topic, m.fact, m.sources, m.origin, m.created FROM memory_fts f JOIN memory m ON m.id=f.mem_id "
                         "WHERE memory_fts MATCH ? ORDER BY rank LIMIT ?", (" OR ".join(f'"{w}"' for w in words), limit)).fetchall()
        for r in rows:
            c.execute("UPDATE memory SET used=used+1 WHERE id=?", (r["id"],))
    return [dict(r) for r in rows]


def mem_list() -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT id, topic, fact, sources, origin, created, used FROM memory ORDER BY created DESC")]


def mem_delete(mid: int | None = None):
    with conn() as c:
        if mid is None:
            c.execute("DELETE FROM memory"); c.execute("DELETE FROM memory_fts")
        else:
            c.execute("DELETE FROM memory WHERE id=?", (mid,)); c.execute("DELETE FROM memory_fts WHERE mem_id=?", (mid,))


# ---------------- activity tracking (local only; can be switched off and cleared) ----------------
def ev_add(kind: str, detail: str = "", tokens: int = 0, ms: int = 0):
    import time
    with conn() as c:
        c.execute("INSERT INTO events(ts,kind,detail,tokens,ms) VALUES(?,?,?,?,?)", (time.time(), kind, detail[:160], int(tokens or 0), int(ms or 0)))
        c.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 2000)")


def ev_recent(limit: int = 40) -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT ts, kind, detail, tokens, ms FROM events ORDER BY id DESC LIMIT ?", (limit,))]


def ev_clear():
    with conn() as c:
        c.execute("DELETE FROM events")


def _dir_size(path: str) -> int:
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try: total += os.path.getsize(os.path.join(root, f))
            except OSError: pass
    return total


def ev_summary() -> dict:
    """What is stored and how the app has been used."""
    import time
    day = time.time() - 86400
    with conn() as c:
        by = {r["kind"]: dict(n=r["n"], tokens=r["t"], today=r["d"]) for r in c.execute(
            "SELECT kind, COUNT(*) n, COALESCE(SUM(tokens),0) t, SUM(ts > ?) d FROM events GROUP BY kind", (day,))}
        one = lambda q: c.execute(q).fetchone()[0]
        out = {"documents": one("SELECT COUNT(*) FROM docs"), "folders": one("SELECT COUNT(*) FROM folders"), "chunks": one("SELECT COUNT(*) FROM chunks"),
               "characters": one("SELECT COALESCE(SUM(chars),0) FROM docs"), "memory_notes": one("SELECT COUNT(*) FROM memory"), "events": by}
    out["storage_bytes"] = (os.path.getsize(DB) if os.path.exists(DB) else 0) + _dir_size(upload_dir())
    return out


# ---------------- voice reports (tone and language analysis of a saved recording) ----------------
def voice_save(did: int, report: dict):
    import json, time
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO voice_reports(doc_id, created, json) VALUES(?,?,?)", (did, time.time(), json.dumps(report, ensure_ascii=False)))


def voice_get(did: int) -> dict | None:
    import json
    with conn() as c:
        r = c.execute("SELECT json FROM voice_reports WHERE doc_id=?", (did,)).fetchone()
    return json.loads(r["json"]) if r else None


# ---- chat history, kept on the server so everyone who signs in sees the same conversations ----
def chats_list() -> list[dict]:
    import json
    with conn() as c:
        rows = c.execute("SELECT id, title, updated, json FROM chats ORDER BY updated DESC LIMIT 500").fetchall()
    out = []
    for r in rows:
        try:
            msgs = json.loads(r["json"])
        except ValueError:
            msgs = []
        out.append({"id": r["id"], "title": r["title"], "updated": r["updated"], "msgs": msgs})
    return out


def chat_put(cid: str, title: str, updated: float, msgs: list):
    import json
    with conn() as c:
        c.execute("INSERT INTO chats(id,title,updated,json) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title, updated=excluded.updated, json=excluded.json",
                  (cid[:80], title[:200], float(updated), json.dumps(msgs)))
        c.execute("DELETE FROM chats WHERE id NOT IN (SELECT id FROM chats ORDER BY updated DESC LIMIT 500)")


def chat_delete(cid: str | None = None):
    with conn() as c:
        c.execute("DELETE FROM chats WHERE id=?", (cid,)) if cid else c.execute("DELETE FROM chats")
