"""Free web search for answers that need more than the uploaded files (no API key).

DuckDuckGo's plain-HTML page first, Wikipedia's search API as a fallback. The top pages are fetched and reduced to text so the model gets real
content, not only snippets. Fetching is guarded: only http(s), only public addresses (the server must not be tricked into reading its own network).
"""
import html
import ipaddress
import re
import socket
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx

UA = "Mozilla/5.0 (compatible; DocBrain/1.0; +https://github.com/vatsalpatil/voice-insights-ai-workflow)"
# "search the web", "look it up online", "google it", "on the internet", "web search", "latest news"
INTENT = re.compile(r"\b(?:search|look\s*(?:it\s*)?up|google|find|check|browse)\b[^.?!]{0,30}\b(?:web|online|internet|google)\b|\b(?:on|from|using)\s+(?:the\s+)?(?:web|internet)\b|\bweb\s*search\b|\bsearch\s+online\b|\bgoogle\s+(?:it|this|that)\b|\blatest\s+news\b", re.I)
STRIP = re.compile(r"\b(?:please\s+)?(?:search|look\s*(?:it\s*)?up|google|find|check|browse)\b[^.?!]{0,12}?\b(?:the\s+)?(?:web|online|internet|google)\b(?:\s+(?:for|about|on))?|\b(?:on|from|using)\s+(?:the\s+)?(?:web|internet)\b|\bweb\s*search\b", re.I)


def wants_web(question: str) -> bool:
    return bool(INTENT.search(question))


def clean_query(q: str) -> str:
    return re.sub(r"\s+", " ", STRIP.sub(" ", q)).strip(" ?.,") or q


def _public(url: str) -> bool:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    try:
        for fam, _, _, _, addr in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80)):
            ip = ipaddress.ip_address(addr[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
                return False
    except OSError:
        return False
    return True


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _ddg(q: str, n: int) -> list[dict]:
    r = httpx.post("https://html.duckduckgo.com/html/", data={"q": q}, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"}, timeout=12)
    out = []
    blocks = re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>(?:.*?class="result__snippet"[^>]*>(.*?)</a>)?', r.text, re.S)
    for href, title, snip in blocks:
        if href.startswith("//"):
            href = "https:" + href
        qs = parse_qs(urlparse(href).query)
        url = unquote(qs["uddg"][0]) if "uddg" in qs else href
        if urlparse(url).netloc.endswith("duckduckgo.com"):
            continue  # ads and internal links
        out.append({"title": _text(title), "url": url, "snippet": _text(snip or "")})
        if len(out) >= n:
            break
    return out


def _wikipedia(q: str, n: int) -> list[dict]:
    r = httpx.get("https://en.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": n, "utf8": 1},
                  headers={"User-Agent": UA}, timeout=12).json()
    return [{"title": h["title"], "url": "https://en.wikipedia.org/wiki/" + quote_plus(h["title"].replace(" ", "_"), safe="_"), "snippet": _text(h["snippet"])}
            for h in r.get("query", {}).get("search", [])]


def page_text(url: str, limit: int = 1500) -> str:
    """Readable text of a page (empty on any problem)."""
    try:
        if not _public(url):
            return ""
        with httpx.stream("GET", url, headers={"User-Agent": UA}, timeout=10, follow_redirects=False) as r:
            if r.status_code != 200 or "html" not in r.headers.get("content-type", "") and "text" not in r.headers.get("content-type", ""):
                return ""
            raw = b""
            for chunk in r.iter_bytes():
                raw += chunk
                if len(raw) > 300_000:
                    break
        body = raw.decode(r.encoding or "utf-8", "replace")
        body = re.sub(r"(?is)<(script|style|nav|header|footer|aside|form|noscript)[^>]*>.*?</\1>", " ", body)
        return _text(body)[:limit]
    except Exception:
        return ""


def search(query: str, n: int = 5, read_pages: int = 2) -> list[dict]:
    """[{title, url, snippet, text}] - `text` (page content) only for the first `read_pages` results."""
    results: list[dict] = []
    for engine in (_ddg, _wikipedia):
        try:
            results = engine(query, n)
        except Exception:
            results = []
        if results:
            break
    for r in results[:read_pages]:
        r["text"] = page_text(r["url"])
    return results


def as_hits(results: list[dict]) -> list[dict]:
    """Shape web results like document hits so the answer step can treat them the same (named by site, e.g. [en.wikipedia.org])."""
    hits = []
    for r in results:
        host = (urlparse(r["url"]).hostname or "web").removeprefix("www.")
        body = f'{r["title"]}\n{r["snippet"]}' + (f'\n{r["text"]}' if r.get("text") else "")
        hits.append({"doc_id": None, "name": host, "kind": "web", "snippet": r["snippet"], "text": body, "url": r["url"], "title": r["title"]})
    return hits
