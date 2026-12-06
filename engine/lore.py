"""lore_reel: a short, absurd "documentary" told in big kinetic captions (phrase by phrase, key words pop in yellow)
over an original physics loop. No voice, no faces: the text is the narrator.

spec: {"format": "lore_reel", "beats": ["in *1963* a rocket left mars", {"stamp": "1963"}, ...], "loop": "escape"}
*word* = highlighted word. {"stamp": "1963"} = a full-width title card for 0.9s.
"""
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from engine import satisfying
from engine import screens as S

W, H, FPS, SR = 1080, 1920, 30, 44100
TEXT_TOP, TEXT_BOT = 230, 1130
SIM_Y = 1160
YELLOW, WHITE, BG = (255, 214, 64), (255, 255, 255), (8, 8, 12)


def _words(text):
    out = []
    for w in text.split():
        hi = w.startswith("*") or w.endswith("*") or w.strip("*.,!?'\"").startswith("*")
        out.append((w.replace("*", ""), "*" in w))
    return out


def timeline(p):
    """[(start, end, kind, payload)] where kind is 'sent' (payload = (words, n_visible_fn)) or 'stamp'."""
    t, segs = 0.25, []
    beats = p["beats"]
    for bi, b in enumerate(beats):
        last = bi == len(beats) - 1
        if isinstance(b, dict) and "stamp" in b:
            segs.append((t, t + 0.9, "stamp", b["stamp"]))
            t += 0.9
            continue
        ws = _words(b)
        starts = []
        for w, _ in ws:
            starts.append(t)
            t += 0.15 + 0.012 * len(w)
        hold = 1.7 if last else 0.38 + 0.03 * len(ws)
        segs.append((starts[0], t + hold, "sent", (ws, starts)))
        t += hold
    return segs, t


def _layout(draw, ws, size):
    f = S.font("Bold", size)
    lines, cur, x = [], [], 0
    maxw = W - 140
    space = draw.textlength(" ", font=f)
    for i, (w, hi) in enumerate(ws):
        wl = draw.textlength(w, font=f)
        if cur and x + wl > maxw:
            lines.append(cur)
            cur, x = [], 0
        cur.append((i, w, hi, wl))
        x += wl + space
    if cur:
        lines.append(cur)
    return f, lines, space


def _draw_sentence(img, ws, starts, t):
    d = ImageDraw.Draw(img)
    size = 104
    while True:
        f, lines, space = _layout(d, ws, size)
        lh = int(size * 1.22)
        if len(lines) * lh <= TEXT_BOT - TEXT_TOP or size <= 60:
            break
        size -= 6
    y = TEXT_TOP + (TEXT_BOT - TEXT_TOP - len(lines) * lh) // 2
    for line in lines:
        lw = sum(l[3] for l in line) + space * (len(line) - 1)
        x = (W - lw) / 2
        for i, w, hi, wl in line:
            age = t - starts[i]
            if age >= 0:
                k = min(age / 0.12, 1)
                col = YELLOW if hi else WHITE
                # pop: the word rises 24px into place while fading in (same size, so it never overlaps a neighbour)
                fade = tuple(int(BG[j] + (col[j] - BG[j]) * k) for j in range(3))
                d.text((x, y + 24 * (1 - k)), w, font=f, fill=fade)
            x += wl + space
        y += lh


def _draw_stamp(img, text, age):
    d = ImageDraw.Draw(img)
    k = min(age / 0.15, 1)
    size = int(300 - 60 * k)
    f = S.font("Bold", size)
    tw = d.textlength(text, font=f)
    d.text(((W - tw) / 2, (TEXT_TOP + TEXT_BOT) / 2 - size * 0.6), text, font=f, fill=YELLOW)


def _audio(segs, total, path, seed):
    rng = np.random.default_rng(seed)
    n = int(total * SR) + SR
    buf = rng.standard_normal(n).astype(np.float32) * 0.002
    def add(at, s):
        i = int(at * SR)
        L = max(0, min(len(s), n - i))
        buf[i:i + L] += s[:L]
    for a, b, kind, pl in segs:
        if kind == "stamp":
            L = int(0.5 * SR); tt = np.arange(L) / SR
            add(a, (np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 6) * 0.5).astype(np.float32))  # low boom
        else:
            for (w, hi), s0 in zip(*pl):
                L = int(0.05 * SR); tt = np.arange(L) / SR
                f = 1500 if hi else 900
                add(s0, (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 90) * (0.16 if hi else 0.08)).astype(np.float32))
    buf = np.clip(buf[: int(total * SR)], -1, 1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())


def render_lore(p, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    segs, total = timeline(p)
    seed = sum(map(ord, p["id"]))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        sim, pings = satisfying.render_any(total, td / "sim.mp4", W, H - SIM_Y, seed=seed, style=p.get("loop"))
        words = td / "words.wav"
        _audio(segs, total, words, seed)
        top = td / "top.mp4"
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{W}x{SIM_Y}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                                 "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(top)], stdin=subprocess.PIPE)
        for fi in range(int(total * FPS)):
            t = fi / FPS
            img = Image.new("RGB", (W, SIM_Y), BG)
            for a, b, kind, pl in segs:
                if a <= t < b:
                    if kind == "stamp":
                        _draw_stamp(img, pl, t - a)
                    else:
                        _draw_sentence(img, pl[0], pl[1], t)
            proc.stdin.write(img.tobytes())
        proc.stdin.close(); proc.wait()
        out = out_dir / f"{p['id']}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(top), "-i", str(sim), "-i", str(words),
                        "-i", str(pings), "-filter_complex",
                        "[0:v][1:v]vstack=inputs=2[v];[2:a]volume=1.0[a1];[3:a]volume=0.45[a2];"
                        "[a1][a2]amix=inputs=2:duration=first:normalize=0[aout]",
                        "-map", "[v]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                        "-t", f"{total:.2f}", str(out)], check=True)
    return out
