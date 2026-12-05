"""story_split: a text-message story on top (the chat, keyboard cropped off) and an original satisfying physics
loop underneath. The story carries the meaning, the loop keeps eyes on screen between messages."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from engine import reels, satisfying
from engine import screens as S


def _pill(text, path, size=46, fg=(20, 20, 24), bg=(255, 255, 255)):
    f = S.font("Bold", size)
    tw = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(text, font=f))
    im = Image.new("RGBA", (tw + 64, size + 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=im.height // 2, fill=bg)
    d.text((32, 18), text, font=f, fill=fg)
    im.save(path)
    return im.size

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
        sim, wav = satisfying.render_any(secs, td / "sim.mp4", 1080, 1920 - CHAT_H, seed=seed, style=p.get("loop"))
        out = out_dir / f"{p['id']}.mp4"
        # "wait for it" tag while the story runs, then a comment prompt over the loop for the last 1.8s
        wait_w, _ = _pill(p.get("wait_tag", "wait for the last text"), td / "wait.png", 38, (255, 255, 255), (0, 0, 0, 150))
        q_w, q_h = _pill(p.get("end_q", "what would you reply?"), td / "q.png", 50)
        end = max(secs - 1.8, 0)
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(chat), "-i", str(sim), "-i", str(wav),
            "-i", str(td / "wait.png"), "-i", str(td / "q.png"),
            "-filter_complex",
            f"[0:v]crop=1080:{CHAT_H}:0:0[a];[1:v]setsar=1[b];[a][b]vstack=inputs=2[st];"
            f"[st][3:v]overlay=36:{CHAT_H + 24}:enable='lt(t,{end:.2f})'[s1];"
            f"[s1][4:v]overlay={(1080 - q_w) // 2}:{CHAT_H + (1920 - CHAT_H - q_h) // 2}:enable='gte(t,{end:.2f})'[v];"
            "[0:a]volume=1.0[ca];[2:a]volume=0.6[pa];[ca][pa]amix=inputs=2:duration=first:normalize=0[aout]",
            "-map", "[v]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-t", f"{secs:.2f}",
            str(out)], check=True)
    return out
