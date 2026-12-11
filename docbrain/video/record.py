"""Records the tutorial scenes from the real app (a clean demo copy on http://localhost:8200) as high-quality frame sequences.

Uses Edge through Playwright and Chrome DevTools screencast (JPEG frames with timestamps), so every animation and the live streaming answer are captured.
Output: work/clips/<scene>.mp4 (silent) and work/clips/<scene>.json (lengths). Run:  python record.py [scene ...]
"""
import asyncio
import base64
import json
import os
import subprocess
import sys
import time

from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work"); CLIPS = os.path.join(WORK, "clips"); os.makedirs(CLIPS, exist_ok=True)
APP = os.environ.get("DEMO_URL", "http://localhost:8200")
W, H = 1280, 720          # layout size
SCALE = 1.5                # rendered at 1.5x, so the video is a true 1920x1080 (sharp text), not an enlarged 720p
OW, OH = int(W * SCALE), int(H * SCALE)
DUR = json.load(open(os.path.join(WORK, "audio", "durations.json")))

INIT = r"""
(() => {
  const css = document.createElement('style');
  css.textContent = `
  #__cur{position:fixed;left:-40px;top:-40px;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:#ffffffd0;border:2px solid #6d5cf0;box-shadow:0 0 0 6px #6d5cf033,0 4px 14px #0008;z-index:2147483647;pointer-events:none;transition:transform .12s}
  #__cur.down{transform:scale(.7)}
  .__rip{position:fixed;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;border:3px solid #22d3ee;z-index:2147483646;pointer-events:none;animation:__rip .6s ease-out forwards}
  @keyframes __rip{to{transform:scale(4);opacity:0}}
  #__cap{position:fixed;left:50%;top:62px;transform:translateX(-50%) translateY(-24px);opacity:0;z-index:2147483645;pointer-events:none;padding:12px 26px;border-radius:999px;
    background:#0c0c18e6;border:1px solid #6d5cf0aa;color:#fff;font:600 18px system-ui,Segoe UI,sans-serif;letter-spacing:.2px;box-shadow:0 10px 40px #000a;transition:all .5s cubic-bezier(.2,.9,.3,1);white-space:nowrap}
  #__cap.on{opacity:1;transform:translateX(-50%)}`;
  const mk = () => {
    document.head.appendChild(css);
    const c = document.createElement('div'); c.id = '__cur'; document.body.appendChild(c);
    const p = document.createElement('div'); p.id = '__cap'; document.body.appendChild(p);
    addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', e => { c.classList.add('down'); const r = document.createElement('div'); r.className = '__rip'; r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px'; document.body.appendChild(r); setTimeout(() => r.remove(), 700); }, true);
    addEventListener('mouseup', () => c.classList.remove('down'), true);
    let hide; window.__cap = t => { clearTimeout(hide); p.textContent = t || ''; p.classList.toggle('on', !!t); if (t) hide = setTimeout(() => p.classList.remove('on'), 4600); };
  };
  if (document.body) mk(); else addEventListener('DOMContentLoaded', mk);
})();
"""


class Cam:
    """Collects screencast frames (jpeg + timestamp) for one page."""
    def __init__(self, page):
        self.page, self.frames, self.cdp = page, [], None
        self.speed: list[tuple[float, float, float]] = []   # (from, to, factor): long waits for the AI are shown time-lapsed

    async def start(self):
        self.cdp = await self.page.context.new_cdp_session(self.page)
        self.cdp.on("Page.screencastFrame", self._frame)
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": OW, "maxHeight": OH, "everyNthFrame": 1})

    def _frame(self, p):
        self.frames.append((p["metadata"]["timestamp"], base64.b64decode(p["data"])))
        asyncio.ensure_future(self._ack(p["sessionId"]))

    async def _ack(self, sid):
        try: await self.cdp.send("Page.screencastFrameAck", {"sessionId": sid})
        except Exception: pass

    async def stop(self):
        try: await self.cdp.send("Page.stopScreencast")
        except Exception: pass

    def factor(self, t: float) -> float:
        return next((f for a, b, f in self.speed if a <= t < b), 1.0)

    def eff(self, t0: float) -> float:
        """Seconds of finished video since t0 (real time minus what the time-lapse saved)."""
        now = time.time()
        return (now - t0) - sum((min(b, now) - max(a, t0)) * (1 - 1 / f) for a, b, f in self.speed if min(b, now) > max(a, t0))

    def clip(self, t0: float, t1: float, out: str) -> float:
        """Writes frames between t0 and t1 (epoch seconds) as a 30 fps mp4."""
        d = os.path.join(WORK, "frames", os.path.basename(out)[:-4]); os.makedirs(d, exist_ok=True)
        for f in os.listdir(d): os.remove(os.path.join(d, f))
        sel = [(t, b) for t, b in self.frames if t <= t1]
        if not sel: raise RuntimeError("no frames")
        prev = [x for x in sel if x[0] <= t0]
        start_ix = sel.index(prev[-1]) if prev else 0
        sel = sel[start_ix:]
        lines, total = [], 0.0
        for i, (t, b) in enumerate(sel):
            with open(os.path.join(d, f"{i:05d}.jpg"), "wb") as f: f.write(b)
            nxt = sel[i + 1][0] if i + 1 < len(sel) else t1
            a = max(t, t0)
            total += max(0.001, min(nxt, t1) - a) / self.factor(a)
            lines.append(f"file '{i:05d}.jpg'\nduration {max(0.001, min(nxt, t1) - a) / self.factor(a):.4f}")
        lines.append(f"file '{len(sel) - 1:05d}.jpg'")
        with open(os.path.join(d, "list.txt"), "w") as f: f.write("\n".join(lines))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(d, "list.txt"), "-vf", f"fps=30,scale={OW}:{OH}:flags=lanczos,format=yuv420p",
                        "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-r", "30", out], check=True)
        for f in os.listdir(d):
            if f.endswith(".jpg"): os.remove(os.path.join(d, f))
        return total


# ---------- helpers (all waits go through the page so screencast events keep flowing) ----------
async def pause(pg, s): await pg.wait_for_timeout(int(s * 1000))
async def cap(pg, text): await pg.evaluate("t => window.__cap && window.__cap(t)", text)


async def move(pg, loc, steps=28):
    await loc.scroll_into_view_if_needed()
    b = await loc.bounding_box()
    await pg.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, steps=steps)
    await pause(pg, 0.25)


async def click(pg, loc, after=0.5):
    await move(pg, loc); await pg.mouse.down(); await pause(pg, 0.08); await pg.mouse.up(); await pause(pg, after)


async def ask(pg, text, delay=48):
    ta = pg.locator('textarea[aria-label="Question"]')
    await click(pg, ta, 0.3)
    await pg.keyboard.type(text, delay=delay)
    await pause(pg, 0.5)
    await pg.keyboard.press("Enter")
    return time.time()


async def first_text(pg, cam, t_send):
    """Waits until the answer starts to appear. A long wait for a slow AI model is shown time-lapsed so the video stays watchable."""
    try:
        await pg.wait_for_function("() => document.querySelectorAll('.md p:not([class])').length > 0", timeout=150000)
    except Exception:
        pass
    t1 = time.time()
    if t1 - t_send > 12:
        cam.speed.append((t_send + 8, t1 - 0.8, 6.0))


async def wait_answer(pg, seconds=100):
    try:
        await pg.locator('button[aria-label="Stop"]').wait_for(state="visible", timeout=15000)
        await pg.locator('button[aria-label="Stop"]').wait_for(state="detached", timeout=seconds * 1000)
    except Exception:
        pass
    await pause(pg, 1.2)


async def smooth_scroll(pg, sel_or_js, to, secs=2.0):
    await pg.evaluate("""([sel, to, ms]) => new Promise(res => {
        const el = sel ? document.querySelector(sel) : document.scrollingElement; const from = el.scrollTop, t0 = performance.now();
        const f = n => { const k = Math.min(1, (n - t0) / ms), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; el.scrollTop = from + (to - from) * e; k < 1 ? requestAnimationFrame(f) : res(); };
        requestAnimationFrame(f); })""", [sel_or_js, to, int(secs * 1000)])


def need(name, delay=0.8):
    """Scene length: at least as long as the narration (+ delay) and a little tail."""
    return DUR[name] + delay + 0.9


# ---------- scenes ----------
async def sc_title(pg, rec):
    await pg.goto("file:///" + os.path.join(HERE, "cards.html").replace("\\", "/") + "#title")
    marks = {"title": (time.time(), None)}
    await pause(pg, need("title", 0.6))
    return {"title": (marks["title"][0], time.time())}


async def sc_outro(pg, rec):
    await pg.goto("file:///" + os.path.join(HERE, "cards.html").replace("\\", "/") + "#outro")
    t0 = time.time()
    await pause(pg, need("outro", 0.6))
    return {"outro": (t0, time.time())}


async def sc_data(pg, rec):
    await pg.goto(APP); await pause(pg, 1.0)
    t0 = time.time()
    await cap(pg, "Any file type · nested folders · built-in viewer")
    await click(pg, pg.get_by_role("button", name="Data sources"), 1.0)
    await click(pg, pg.get_by_text("All Formats", exact=True).first, 1.6)
    await click(pg, pg.get_by_text("Hari Krishna Exports", exact=True).first, 1.4)
    await click(pg, pg.get_by_role("region", name="Files").get_by_role("button", name="Preview awards_and_key_figures.xlsx"), 3.2)   # a spreadsheet shown as a table
    await pg.keyboard.press("Escape"); await pause(pg, 0.9)
    await click(pg, pg.get_by_role("region", name="Files").get_by_role("button", name="Preview 03f_facts_and_figures.md"), 3.0)
    await pg.keyboard.press("Escape"); await pause(pg, 0.8)
    await pause(pg, max(0.1, need("data", 0.6) - rec.eff(t0)))
    return {"data": (t0, time.time())}


async def sc_chat(pg, rec):
    await pg.goto(APP); await pause(pg, 1.4)
    t0 = time.time()
    await cap(pg, "Ask in plain language · watch the steps · sources on every answer")
    ts = await ask(pg, "How many employees does Hari Krishna have, and how much does it produce per month?")
    await first_text(pg, rec, ts)
    await wait_answer(pg)
    await smooth_scroll(pg, "[aria-live=polite]", 5000, 1.5)
    await pause(pg, max(0.1, need("chat", 0.5) - rec.eff(t0)))
    return {"chat": (t0, time.time())}


async def sc_scope(pg, rec):
    await pg.goto(APP); await pause(pg, 1.4)
    t0 = time.time()
    await cap(pg, "Pick folders and files like a tree")
    await click(pg, pg.get_by_role("button", name="Add", exact=True).first, 0.9)
    await click(pg, pg.locator('button[aria-label="Open Jewellery Business"]'), 0.9)
    await click(pg, pg.locator('div[role=option]:has-text("Sales") >> button >> nth=1'), 0.8)
    await click(pg, pg.get_by_role("button", name="Done"), 0.7)
    ts = await ask(pg, "What is the gross margin of sales in 2026?")
    await first_text(pg, rec, ts)
    await wait_answer(pg)
    await smooth_scroll(pg, "[aria-live=polite]", 5000, 1.5)
    await pause(pg, 1.0)
    t1 = time.time()
    await pause(pg, max(0.1, need("scope", 0.6) - rec.eff(t0)))
    t_mid = time.time()
    # download: same page, next narration block
    await cap(pg, "Excel or CSV by default · other formats on request")
    await ask(pg, "I want to download this report")
    await pause(pg, 1.6)
    await smooth_scroll(pg, "[aria-live=polite]", 9000, 1.2)
    await pause(pg, 1.0)
    await click(pg, pg.get_by_role("button", name="Need another format?"), 1.0)
    await pause(pg, max(0.1, need("download", 0.5) - (rec.eff(t_mid))))
    return {"scope": (t0, t_mid), "download": (t_mid, time.time())}


async def sc_web(pg, rec):
    await pg.goto(APP); await pause(pg, 1.4)
    t0 = time.time()
    await cap(pg, "Web search when you ask")
    await click(pg, pg.locator('button[aria-label="Search the web too"]'), 0.8)
    ts = await ask(pg, "Search the web for Savji Dholakia and what he is known for")
    await first_text(pg, rec, ts)
    await wait_answer(pg)
    await smooth_scroll(pg, "[aria-live=polite]", 5000, 1.5)
    await pause(pg, 1.0)
    await pause(pg, max(0.1, need("web", 0.5) - rec.eff(t0)))
    return {"web": (t0, time.time())}


async def sc_memory(pg, rec):
    await pg.goto(APP); await pause(pg, 1.2)
    t0 = time.time()
    await cap(pg, "Learns from answers · you stay in control")
    await click(pg, pg.locator('aside >> button:has-text("Settings")'), 1.0)
    await click(pg, pg.get_by_role("button", name="Memory").first, 3.6)
    await click(pg, pg.get_by_role("button", name="Data & activity").first, 4.0)
    await pause(pg, max(0.1, need("memory", 0.6) - rec.eff(t0)))
    return {"memory": (t0, time.time())}


async def sc_mcp(pg, rec):
    await pg.goto(APP); await pause(pg, 1.2)
    t0 = time.time()
    await cap(pg, "Connect Claude with one address")
    await click(pg, pg.locator('aside >> button:has-text("Settings")'), 1.0)
    await click(pg, pg.get_by_role("button", name="MCP").first, 2.8)
    await smooth_scroll(pg, None, 520, 3.2)
    await pause(pg, max(0.1, need("mcp", 0.6) - rec.eff(t0)))
    return {"mcp": (t0, time.time())}


async def sc_how(pg, rec):
    await pg.goto(APP); await pause(pg, 1.2)
    t0 = time.time()
    await cap(pg, "A living map of the whole system")
    await click(pg, pg.get_by_role("button", name="How it works"), 1.6)
    await smooth_scroll(pg, None, 110, 1.0)
    await click(pg, pg.get_by_role("button", name="Ask a question", exact=True), 0.5)
    await pause(pg, max(0.1, need("how", 0.6) - rec.eff(t0)))
    return {"how": (t0, time.time())}


MAIN = "div.overflow-auto.pb-3"   # the scrolling content area of the Voice Lab page


async def sc_voice(pg, rec):
    await pg.goto(APP); await pause(pg, 1.2)
    t0 = time.time()
    await cap(pg, "Hindi · Gujarati · English: words in their own script, plus English")
    await click(pg, pg.get_by_role("button", name="Voice Lab"), 1.0)
    await click(pg, pg.get_by_role("radio", name="हिन्दी"), 0.9)
    await click(pg, pg.get_by_role("radio", name="ગુજરાતી"), 0.9)
    await click(pg, pg.locator("select"), 0.4)
    await pg.locator("select").select_option(label="gujarati_review.mp3"); await pause(pg, 1.2)
    await pg.wait_for_selector("text=Overall tone of voice")
    await smooth_scroll(pg, MAIN, 640, 2.6)
    await pause(pg, 2.2)
    await smooth_scroll(pg, MAIN, 1300, 2.4)
    await pause(pg, max(0.1, need("voice", 0.6) - rec.eff(t0)))
    return {"voice": (t0, time.time())}


async def sc_tone(pg, rec):
    await pg.goto(APP); await pause(pg, 1.2)
    await click(pg, pg.get_by_role("button", name="Voice Lab"), 1.0)
    await pg.locator("select").select_option(label="call.mp3"); await pg.wait_for_selector("text=Overall tone of voice"); await pause(pg, 0.8)
    t0 = time.time()
    await cap(pg, "Tone of voice: emotion for every sentence, and where it clashes with the words")
    await smooth_scroll(pg, MAIN, 150, 1.4)
    await pause(pg, 1.2)
    await smooth_scroll(pg, MAIN, 560, 1.8)
    svg = pg.locator('svg[aria-label="Emotion over time"]')
    box = await svg.bounding_box()
    for frac in (0.12, 0.38, 0.62, 0.9):                       # click along the timeline: the playhead jumps
        await pg.mouse.move(box["x"] + box["width"] * frac, box["y"] + box["height"] / 2, steps=18)
        await pg.mouse.down(); await pause(pg, 0.08); await pg.mouse.up(); await pause(pg, 1.1)
    await smooth_scroll(pg, MAIN, 980, 2.2)
    await pause(pg, 2.0)
    await smooth_scroll(pg, MAIN, 1500, 2.2)
    await pause(pg, max(0.1, need("tone", 0.6) - rec.eff(t0)))
    return {"tone": (t0, time.time())}


async def sc_hindiq(pg, rec):
    await pg.goto(APP); await pause(pg, 1.4)
    t0 = time.time()
    await cap(pg, "Ask in Hindi or Gujarati, get the answer in your language")
    await click(pg, pg.get_by_role("button", name="Speech language", exact=False), 0.7)
    await click(pg, pg.get_by_role("menuitemradio", name="हिन्दी"), 0.7)
    ts = await ask(pg, "कंपनी की स्थापना कब हुई और किसने की?", delay=70)
    await first_text(pg, rec, ts)
    await wait_answer(pg)
    await smooth_scroll(pg, "[aria-live=polite]", 5000, 1.2)
    await move(pg, pg.get_by_role("button", name="Read the answer aloud"))
    await pause(pg, 1.0)
    await pause(pg, max(0.1, need("hindiq", 0.5) - rec.eff(t0)))
    return {"hindiq": (t0, time.time())}


SCENES = {"title": sc_title, "data": sc_data, "chat": sc_chat, "scope": sc_scope, "web": sc_web, "voice": sc_voice, "tone": sc_tone, "hindiq": sc_hindiq, "memory": sc_memory, "mcp": sc_mcp, "how": sc_how, "outro": sc_outro}


async def main(names):
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True, args=[])
        for n in names:
            ctx = await browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE)
            await ctx.add_init_script(INIT)
            pg = await ctx.new_page()
            cam = Cam(pg); await cam.start()
            print("recording", n, flush=True)
            try:
                marks = await SCENES[n](pg, cam)
            finally:
                await pause(pg, 0.2)
                await cam.stop()
            for sub, (a, b) in marks.items():
                out = os.path.join(CLIPS, f"{sub}.mp4")
                L = cam.clip(a, b, out)
                json.dump({"len": round(L, 2)}, open(os.path.join(CLIPS, f"{sub}.json"), "w"))
                print("  clip", sub, round(L, 1), "s (real", round(b - a, 1), "s)", flush=True)
            await ctx.close()
        await browser.close()


if __name__ == "__main__":
    names = sys.argv[1:] or list(SCENES)
    asyncio.run(main(names))
