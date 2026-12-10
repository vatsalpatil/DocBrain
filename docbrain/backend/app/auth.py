"""Sign-in for a public DocBrain server.

Set DOCBRAIN_PASSWORD and:
  * browsers get a login page (a cookie keeps you signed in for 30 days),
  * MCP apps that support OAuth (Claude Desktop / claude.ai custom connectors, Claude Code) open that same page in the browser when you
    add  https://<host>/mcp  and finish the connection after you sign in,
  * scripts can still send  Authorization: Bearer <password>  or HTTP Basic.
Unset = open (local use). Registered apps and tokens are kept in oauth.json next to the settings file.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import threading
import time
from urllib.parse import urlencode, urlparse

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from . import settings

router = APIRouter()
COOKIE = "docbrain_auth"
ACCESS_TTL, REFRESH_TTL, CODE_TTL = 24 * 3600, 90 * 24 * 3600, 300
_lock = threading.Lock()
_codes: dict[str, dict] = {}  # short-lived authorization codes (memory only)
OPEN_PATHS = ("/login", "/logout", "/.well-known/", "/oauth/")  # reachable without being signed in (the OAuth pages check the password themselves)


def password() -> str | None:
    return os.getenv("DOCBRAIN_PASSWORD") or None


def username() -> str | None:
    """The sign-in asks for a user ID as well as the password. It is DOCBRAIN_USER, or "admin" when only DOCBRAIN_PASSWORD is set."""
    return (os.getenv("DOCBRAIN_USER") or "admin") if password() else None


def creds_ok(user: str, pw: str) -> bool:
    p, u = password(), username()
    if not p:
        return True
    return hmac.compare_digest(pw.encode(), p.encode()) and (not u or hmac.compare_digest(user.strip().lower().encode(), u.lower().encode()))


def base_url(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc).split(",")[0].strip()
    return f"{proto}://{host}"


def _store_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(settings._path())), "oauth.json")


def _load() -> dict:
    try:
        with open(_store_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("clients", {}); d.setdefault("access", {}); d.setdefault("refresh", {})
    return d


def _save(d: dict):
    now = time.time()
    d["access"] = {k: v for k, v in d["access"].items() if v["exp"] > now}
    d["refresh"] = {k: v for k, v in d["refresh"].items() if v["exp"] > now}
    with open(_store_path(), "w", encoding="utf-8") as f:
        json.dump(d, f)


def _session_value(pw: str) -> str:
    return hmac.new((pw + "|" + (username() or "")).encode(), b"docbrain-browser-session", hashlib.sha256).hexdigest()


def is_authorized(request: Request) -> bool:
    pw = password()
    if not pw:
        return True
    if hmac.compare_digest(request.cookies.get(COOKIE, ""), _session_value(pw)):
        return True
    auth = request.headers.get("authorization", "")
    given = ""
    if auth.lower().startswith("bearer "):
        given = auth[7:].strip()
        if hmac.compare_digest(given.encode(), pw.encode()):
            return True
        with _lock:
            t = _load()["access"].get(given)
        return bool(t and t["exp"] > time.time())
    if auth.lower().startswith("basic "):
        try:
            who, _, given = base64.b64decode(auth[6:]).decode().partition(":")
        except Exception:
            who, given = "", ""
        return creds_ok(who, given)
    return False


def reject(request: Request) -> Response:
    """What a request that is not signed in gets: browsers go to the login page, MCP apps are told how to start OAuth, others get 401."""
    path = request.url.path
    if path.startswith("/mcp"):
        meta = f"{base_url(request)}/.well-known/oauth-protected-resource"
        return Response("Sign in required", status_code=401, headers={"WWW-Authenticate": f'Bearer realm="DocBrain", resource_metadata="{meta}"'})
    if request.method == "GET" and "text/html" in request.headers.get("accept", "") and not path.startswith("/api/"):
        nxt = path + (("?" + request.url.query) if request.url.query else "")
        return RedirectResponse("/login?" + urlencode({"next": nxt}), status_code=302)
    return JSONResponse({"detail": "Sign in required"}, status_code=401, headers={"WWW-Authenticate": 'Basic realm="DocBrain"'})


# ---------------- pages ----------------
PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in - DocBrain</title><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:radial-gradient(1200px 600px at 20% 0%,#2a1f5a55,transparent),#0b0b14;color:#e8e8f2;font:15px/1.5 system-ui,Segoe UI,sans-serif}
main{width:min(92vw,380px);background:#14141f;border:1px solid #2a2a3c;border-radius:18px;padding:28px;box-shadow:0 20px 60px #0008}
.logo{width:44px;height:44px;border-radius:12px;background:linear-gradient(135deg,#7c6cf6,#22d3ee);margin-bottom:14px}
h1{font-size:20px;margin:0 0 4px}p{margin:0 0 16px;color:#9a9ab0;font-size:13.5px}
input[type=text],input[type=password]{width:100%;margin-bottom:10px;padding:11px 12px;border-radius:10px;border:1px solid #33334a;background:#0e0e18;color:inherit;font:inherit;outline:none}
input[type=text]:focus,input[type=password]:focus{border-color:#7c6cf6}button{width:100%;margin-top:12px;padding:11px;border:0;border-radius:10px;background:#7c6cf6;color:#fff;font:600 15px system-ui;cursor:pointer}
button:hover{background:#8b7dff}.err{color:#ff7b7b;font-size:13px;margin:10px 0 0}.app{background:#0e0e18;border:1px solid #2a2a3c;border-radius:10px;padding:9px 12px;margin-bottom:14px;font-size:13px;color:#c8c8dc;word-break:break-all}
</style></head><body><main><div class="logo"></div><h1>@@title@@</h1><p>@@sub@@</p>@@app@@<form method="post" action="@@action@@">@@hidden@@
@@userfield@@<input type="password" name="password" placeholder="Password" autocomplete="current-password" required><button type="submit">@@button@@</button>@@err@@</form></main></body></html>"""


def _page(title: str, sub: str, action: str, hidden: str = "", button: str = "Sign in", err: str = "", app: str = "", status: int = 200) -> HTMLResponse:
    body = PAGE.replace("@@userfield@@", '<input type="text" name="username" placeholder="User ID" autocomplete="username" autofocus required>' if username() else "")
    for k, v in {"title": html.escape(title), "sub": html.escape(sub), "action": html.escape(action, quote=True), "hidden": hidden, "button": html.escape(button),
                 "err": f'<p class="err" role="alert">{html.escape(err)}</p>' if err else "", "app": app}.items():
        body = body.replace(f"@@{k}@@", v)
    return HTMLResponse(body, status_code=status, headers={"Cache-Control": "no-store"})


def _safe_next(n: str) -> str:
    return n if n.startswith("/") and not n.startswith("//") and "\\" not in n else "/"


@router.get("/login")
def login_page(next: str = "/"):
    return _page("Sign in to DocBrain", "Enter your user ID and password to open your documents." if username() else "Enter the password to open your documents.", "/login?" + urlencode({"next": _safe_next(next)}))


@router.post("/logout")
def logout():
    """Signs this browser out (clears the cookie). Apps connected through MCP keep their own tokens."""
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE, path="/", samesite="lax")
    return r


@router.get("/api/whoami")
def whoami():
    return {"auth": bool(password()), "user": username()}


@router.post("/login")
async def login_submit(request: Request, next: str = "/"):
    form = await request.form()
    pw = password()
    if pw and not creds_ok(str(form.get("username", "")), str(form.get("password", ""))):
        time.sleep(1)  # slows down guessing
        return _page("Sign in to DocBrain", "Enter your user ID and password to open your documents." if username() else "Enter the password to open your documents.", "/login?" + urlencode({"next": _safe_next(next)}), err="That user ID or password is not right." if username() else "That password is not right.", status=401)
    r = RedirectResponse(_safe_next(next), status_code=303)
    if pw:
        r.set_cookie(COOKIE, _session_value(pw), max_age=30 * 24 * 3600, httponly=True, samesite="lax", secure=base_url(request).startswith("https"))
    return r


# ---------------- OAuth 2.1 (authorization code + PKCE, dynamic client registration) ----------------
@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
def protected_resource(request: Request):
    b = base_url(request)
    return {"resource": f"{b}/mcp", "authorization_servers": [b], "bearer_methods_supported": ["header"]}


@router.get("/.well-known/oauth-authorization-server")
@router.get("/.well-known/oauth-authorization-server/mcp")
def server_metadata(request: Request):
    b = base_url(request)
    return {"issuer": b, "authorization_endpoint": f"{b}/oauth/authorize", "token_endpoint": f"{b}/oauth/token", "registration_endpoint": f"{b}/oauth/register",
            "response_types_supported": ["code"], "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"], "token_endpoint_auth_methods_supported": ["none"], "scopes_supported": ["docbrain"]}


def _oauth_error(status: int, error: str, desc: str = "") -> JSONResponse:
    return JSONResponse({"error": error, "error_description": desc}, status_code=status, headers={"Cache-Control": "no-store"})


@router.post("/oauth/register")
async def register(request: Request):
    try:
        meta = await request.json()
    except ValueError:
        return _oauth_error(400, "invalid_client_metadata", "JSON body required")
    uris = meta.get("redirect_uris")
    if not isinstance(uris, list) or not uris or not all(isinstance(u, str) and urlparse(u).scheme and urlparse(u).scheme not in ("javascript", "data", "file") for u in uris):
        return _oauth_error(400, "invalid_redirect_uri", "redirect_uris must be a list of absolute URIs")
    cid = secrets.token_urlsafe(18)
    info = {"client_id": cid, "client_name": str(meta.get("client_name") or "An app")[:80], "redirect_uris": uris, "created": time.time()}
    with _lock:
        d = _load()
        if len(d["clients"]) > 200:  # bound growth from anonymous registrations
            for k in sorted(d["clients"], key=lambda k: d["clients"][k]["created"])[:50]:
                d["clients"].pop(k)
        d["clients"][cid] = info
        _save(d)
    return JSONResponse({"client_id": cid, "client_id_issued_at": int(info["created"]), "client_name": info["client_name"], "redirect_uris": uris,
                         "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "token_endpoint_auth_method": "none"}, status_code=201)


def _client_for(client_id: str, redirect_uri: str) -> dict | None:
    with _lock:
        c = _load()["clients"].get(client_id)
    return c if c and redirect_uri in c["redirect_uris"] else None


def _authorize_page(q: dict, client: dict, err: str = "", status: int = 200) -> HTMLResponse:
    hidden = "".join(f'<input type="hidden" name="{k}" value="{html.escape(q.get(k, ""), quote=True)}">' for k in ("client_id", "redirect_uri", "code_challenge", "state", "resource"))
    app = f'<div class="app"><b>{html.escape(client["client_name"])}</b> wants to read and search your DocBrain documents.<br><small>Returns to {html.escape(urlparse(q["redirect_uri"]).netloc or q["redirect_uri"])}</small></div>'
    return _page("Connect to DocBrain", "Sign in to allow this app.", "/oauth/authorize", hidden, "Sign in and allow", err, app, status)


@router.get("/oauth/authorize")
def authorize_page(request: Request):
    q = dict(request.query_params)
    client = _client_for(q.get("client_id", ""), q.get("redirect_uri", ""))
    if not client:
        return HTMLResponse("Unknown app or redirect address.", status_code=400)
    if q.get("response_type") != "code" or q.get("code_challenge_method", "S256") != "S256" or not q.get("code_challenge"):
        return HTMLResponse("This app did not send a valid request (code and S256 PKCE are required).", status_code=400)
    return _authorize_page(q, client)


@router.post("/oauth/authorize")
async def authorize_submit(request: Request):
    q = {k: str(v) for k, v in (await request.form()).items()}
    client = _client_for(q.get("client_id", ""), q.get("redirect_uri", ""))
    if not client or not q.get("code_challenge"):
        return HTMLResponse("Unknown app or redirect address.", status_code=400)
    pw = password()
    if pw and not creds_ok(q.get("username", ""), q.get("password", "")):
        time.sleep(1)
        return _authorize_page(q, client, "That user ID or password is not right." if username() else "That password is not right.", 401)
    code = secrets.token_urlsafe(32)
    _codes[code] = {"client_id": q["client_id"], "redirect_uri": q["redirect_uri"], "challenge": q["code_challenge"], "exp": time.time() + CODE_TTL}
    for k in [k for k, v in _codes.items() if v["exp"] < time.time()]:
        _codes.pop(k, None)
    dest = q["redirect_uri"] + ("&" if "?" in q["redirect_uri"] else "?") + urlencode({"code": code, **({"state": q["state"]} if q.get("state") else {})})
    r = RedirectResponse(dest, status_code=302)
    if pw:  # signing in here also signs this browser in to the site
        r.set_cookie(COOKIE, _session_value(pw), max_age=30 * 24 * 3600, httponly=True, samesite="lax", secure=base_url(request).startswith("https"))
    return r


def _issue(client_id: str) -> dict:
    at, rt = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        d = _load()
        d["access"][at] = {"client_id": client_id, "exp": now + ACCESS_TTL}
        d["refresh"][rt] = {"client_id": client_id, "exp": now + REFRESH_TTL}
        _save(d)
    return {"access_token": at, "token_type": "Bearer", "expires_in": ACCESS_TTL, "refresh_token": rt, "scope": "docbrain"}


@router.post("/oauth/token")
async def token(request: Request):
    f = {k: str(v) for k, v in (await request.form()).items()}
    gt, cid = f.get("grant_type"), f.get("client_id", "")
    headers = {"Cache-Control": "no-store"}
    if gt == "authorization_code":
        c = _codes.pop(f.get("code", ""), None)
        if not c or c["exp"] < time.time() or c["client_id"] != cid or c["redirect_uri"] != f.get("redirect_uri", c["redirect_uri"]):
            return _oauth_error(400, "invalid_grant", "The code is wrong or expired.")
        want = base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
        if not hmac.compare_digest(want, c["challenge"]):
            return _oauth_error(400, "invalid_grant", "PKCE check failed.")
        return JSONResponse(_issue(cid), headers=headers)
    if gt == "refresh_token":
        with _lock:
            d = _load()
            r = d["refresh"].pop(f.get("refresh_token", ""), None)
            if r:
                _save(d)
        if not r or r["exp"] < time.time() or r["client_id"] != cid:
            return _oauth_error(400, "invalid_grant", "The refresh token is wrong or expired.")
        return JSONResponse(_issue(cid), headers=headers)
    return _oauth_error(400, "unsupported_grant_type")
