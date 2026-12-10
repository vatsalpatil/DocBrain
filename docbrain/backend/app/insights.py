"""Insights from stored text: keywords, table statistics, and an optional AI summary."""
import re
import statistics
from collections import Counter

STOP = set("the a an and or but to of in on for with is are was were be it this that i you we they at as by from not have has".split())


def keywords(text: str, n=8):
    words = [w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP]
    return [w for w, _ in Counter(words).most_common(n)]


def table_stats(text: str):
    """Treat 'a | b | c' lines as rows (first row = header); describe numeric columns."""
    rows = [l.split(" | ") for l in text.splitlines() if " | " in l]
    if len(rows) < 2:
        return None
    head, body = rows[0], rows[1:]
    cols = {}
    for i, h in enumerate(head):
        vals = []
        for r in body:
            try:
                vals.append(float(r[i].replace(",", "")))
            except (ValueError, IndexError):
                pass
        if len(vals) >= max(1, len(body) // 2):
            cols[h] = {"count": len(vals), "min": min(vals), "max": max(vals),
                       "mean": round(statistics.mean(vals), 3), "sum": round(sum(vals), 3)}
    return {"rows": len(body), "columns": head, "numeric": cols}


def build(doc: dict) -> dict:
    text = doc["text"]
    return {"id": doc["id"], "name": doc["name"], "chars": len(text), "keywords": keywords(text),
            "table": table_stats(text) if doc["kind"] in ("csv", "tsv", "xlsx", "xlsm") else None,
            "preview": text[:300]}
