"""Mixes work/music.wav quietly under the narration: the music is levelled low and ducks further whenever the voice speaks."""
import os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
src, dst = f"{OUT}/DocBrain_Tutorial_voice_only.mp4", f"{OUT}/DocBrain_Tutorial.mp4"
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout)
fc = ("[0:a]asplit=2[voice][key];"
      f"[1:a]atrim=0:{dur},loudnorm=I=-33:TP=-5:LRA=6,afade=t=in:st=0:d=2.5,afade=t=out:st={dur - 5:.2f}:d=5[music];"
      "[music][key]sidechaincompress=threshold=0.015:ratio=7:attack=40:release=700:makeup=1[ducked];"
      "[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", f"{HERE}/work/music.wav", "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", dst], check=True)
r = subprocess.run(["ffmpeg", "-i", dst, "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
print([l.strip() for l in r.splitlines() if "I:" in l][-1:], "->", dst)
