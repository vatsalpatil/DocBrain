"""YouTube links for Voice Lab: check the video (title, length) without downloading it, then fetch only its audio.
Only YouTube addresses are accepted (the server must not fetch arbitrary URLs), and only short videos: MAX_SECONDS."""
from __future__ import annotations

import os
import re
import tempfile
from urllib.parse import urlparse

MAX_SECONDS = 5 * 60          # longer videos are refused, not processed
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}


class VideoRefused(ValueError):
    """The link cannot be used; the message says why in plain words."""


def clean_url(url: str) -> str:
    u = (url or "").strip()
    if u and "://" not in u:
        u = "https://" + u
    p = urlparse(u)
    if p.scheme not in ("http", "https") or (p.hostname or "").lower() not in HOSTS:
        raise VideoRefused("Please paste a YouTube link (youtube.com or youtu.be).")
    return u


def fmt(sec: float) -> str:
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


def _ydl(opts: dict):
    try:
        import yt_dlp
    except ImportError as e:                      # pragma: no cover
        raise VideoRefused("YouTube support is not installed on this server.") from e
    ck = os.getenv("DOCBRAIN_YT_COOKIES", "")           # optional: a cookies.txt the owner chooses to provide, for servers that YouTube treats as bots
    if ck and os.path.isfile(ck):
        opts = {"cookiefile": ck, **opts}
    return yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True, "socket_timeout": 20, "retries": 2, **opts})


def _explain(e: Exception) -> str:
    m = str(e).lower()
    if "sign in" in m or "bot" in m or "confirm you" in m:
        return "YouTube refused to share this video with the server (it asks for a sign-in). Try another video, or download it and use Upload."
    if "private" in m or "unavailable" in m or "removed" in m or "not available" in m:
        return "That video is private, removed or not available."
    if "age" in m and "restrict" in m:
        return "That video is age-restricted, so it cannot be fetched."
    return "Could not read that YouTube video. Check the link, or download it and use Upload."


def info(url: str) -> dict:
    """{title, duration, ok, message}: raises VideoRefused only for a bad link or a video that cannot be read; a too-long video comes back with ok False."""
    u = clean_url(url)
    try:
        with _ydl({"skip_download": True}) as y:
            d = y.extract_info(u, download=False)
    except VideoRefused:
        raise
    except Exception as e:  # noqa: BLE001 - yt-dlp raises many kinds
        raise VideoRefused(_explain(e)) from e
    if not d or d.get("_type") == "playlist":
        raise VideoRefused("Please paste the link of a single video, not a playlist.")
    if d.get("is_live"):
        raise VideoRefused("Live streams cannot be analysed. Paste a normal video.")
    dur = float(d.get("duration") or 0)
    if not dur:
        raise VideoRefused("Could not find the length of that video.")
    ok = dur <= MAX_SECONDS
    return {"title": d.get("title") or "YouTube video", "duration": dur, "ok": ok, "limit": MAX_SECONDS,
            "message": "" if ok else f"This video is {fmt(dur)} long. Voice Lab only accepts videos up to {fmt(MAX_SECONDS)}, so it was not processed."}


def download_audio(url: str) -> tuple[str, str]:
    """Check the length again, then fetch the audio only. Returns (file path, a file name made from the video title)."""
    meta = info(url)
    if not meta["ok"]:
        raise VideoRefused(meta["message"])
    d = tempfile.mkdtemp(prefix="yt_")
    try:
        with _ydl({"format": "bestaudio[ext=m4a]/bestaudio/best", "outtmpl": os.path.join(d, "a.%(ext)s"), "max_filesize": 80 * 1024 * 1024}) as y:
            y.download([clean_url(url)])
    except Exception as e:  # noqa: BLE001
        raise VideoRefused(_explain(e)) from e
    files = os.listdir(d)
    if not files:
        raise VideoRefused("The audio of that video could not be downloaded.")
    path = os.path.join(d, files[0])
    base = re.sub(r"[^\w\- ]+", "", meta["title"], flags=re.U).strip()[:60] or "youtube"
    return path, f"{base}{os.path.splitext(path)[1] or '.m4a'}"
