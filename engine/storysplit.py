"""story_split: a text-message story on top (the chat, keyboard cropped off) and an original satisfying physics
loop underneath. The story carries the meaning, the loop keeps eyes on screen between messages."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from engine import reels, satisfying

CHAT_H = 1280  # top of a 1920 frame: header, hook, thread and the compose bar; the keyboard starts at 1280


def _duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def render_story_split(p, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = sum(map(ord, p["id"]))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        chat = reels.render_reel(dict(p, format="thread_reel", hook_until=p.get("hook_until", 3.0)), td / "chat")
        secs = _duration(chat)
        sim, wav = satisfying.render(secs, td / "sim.mp4", 1080, 1920 - CHAT_H, seed=seed)
        out = out_dir / f"{p['id']}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(chat), "-i", str(sim), "-i", str(wav),
            "-filter_complex",
            f"[0:v]crop=1080:{CHAT_H}:0:0[a];[1:v]setsar=1[b];[a][b]vstack=inputs=2[v];"
            "[0:a]volume=1.0[ca];[2:a]volume=0.6[pa];[ca][pa]amix=inputs=2:duration=first:normalize=0[aout]",
            "-map", "[v]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-t", f"{secs:.2f}",
            str(out)], check=True)
    return out
