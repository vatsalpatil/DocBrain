import asyncio, json, os, subprocess
import edge_tts
from narration import RATE, SCENES, VOICE
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "audio"); os.makedirs(OUT, exist_ok=True)
async def one(name, text):
    for t in range(6):
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(f"{OUT}/{name}.mp3"); return
        except Exception as e:
            print("retry", name, t + 1, type(e).__name__); await asyncio.sleep(2 + t * 2)
    raise SystemExit(f"failed {name}")
async def main():
    for n, t in SCENES: await one(n, t); await asyncio.sleep(0.8)
asyncio.run(main())
d = {}
for n, _ in SCENES:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{OUT}/{n}.mp3"], capture_output=True, text=True)
    d[n] = round(float(r.stdout.strip()), 2)
json.dump(d, open(f"{OUT}/durations.json", "w")); print(d, "total", round(sum(d.values()), 1))
