"""Joins the silent scene clips with the narration into out/DocBrain_Tutorial.mp4."""
import json, os, subprocess
from narration import SCENES
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, "work"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
DELAY, TAIL = 0.7, 0.7
dur = json.load(open(f"{WORK}/audio/durations.json"))
parts = []
for n, _ in SCENES:
    v, a = f"{WORK}/clips/{n}.mp4", f"{WORK}/audio/{n}.mp3"
    if not os.path.exists(v): print("missing clip", n); continue
    L = json.load(open(f"{WORK}/clips/{n}.json"))["len"]
    T = round(max(L, DELAY + dur[n] + TAIL), 2)
    out = f"{WORK}/scene_{n}.mp4"
    fc = (f"[0:v]tpad=stop_mode=clone:stop_duration={max(0, T - L) + 0.5:.2f},trim=0:{T},setpts=PTS-STARTPTS,fps=30,fade=t=in:st=0:d=0.35,fade=t=out:st={T - 0.35:.2f}:d=0.35[v];"
          f"[1:a]adelay={int(DELAY * 1000)}|{int(DELAY * 1000)},apad=whole_dur={T},atrim=0:{T},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.2,afade=t=out:st={T - 0.35:.2f}:d=0.35,aresample=48000,aformat=channel_layouts=stereo[a]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-i", a, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-r", "30", "-c:a", "aac", "-b:a", "160k", "-t", str(T), out], check=True)
    parts.append(out); print(n, "video", L, "-> scene", T)
with open(f"{WORK}/concat.txt", "w") as f:
    f.write("\n".join(f"file '{p}'" for p in parts))
final = f"{OUT}/DocBrain_Tutorial_voice_only.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{WORK}/concat.txt", "-c", "copy", "-movflags", "+faststart", final], check=True)
r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", final], capture_output=True, text=True)
print("final", final, r.stdout.strip())
