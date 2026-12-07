"""find_gauntlet: three rounds of "find benny" in one video, each harder and shorter than the last.

Why this shape: one round is a puzzle, three rising rounds are a game. Viewers stay to see if they can beat the
next round, the score ("0, 1, 2 or 3?") turns into comments, and missing round 3 makes them replay. The sound is an
original synthesized track: a pulse that tightens as the clock runs out, a riser into each reveal, silence and a
bell on the find.

spec: {"format": "find_gauntlet", "rounds": [{"img", "hide": {...}, "secs": 6, "focus": [x, y]}, x3],
       "dare": "bet you miss\nround 3",   # optional: opens on the bright, moving photo with this line instead of a dark title card
       "end": "how many did you get? 0, 1, 2 or 3"}
"""
import math
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from engine import screens as S
from engine.findreel import _scene, PIC_Y, PIC_H
from engine.picreel import _cutout

W, H, FPS, SR = 1080, 1920, 30, 44100
RED, WHITE, YELLOW, BG = (240, 55, 55), (255, 255, 255), (255, 214, 64), (8, 8, 12)
INTRO, REVEAL = 0.7, 1.7
LABELS = ["easy", "harder", "almost impossible"]


def timeline(p):
    t, segs = 0.0, []
    for i, r in enumerate(p["rounds"]):
        intro = 0.35 if i == 0 else INTRO  # round 1: the photo and the challenge are on screen almost at once
        segs.append(("intro", i, t, t + intro)); t += intro
        segs.append(("count", i, t, t + r.get("secs", 6))); t += r.get("secs", 6)
        segs.append(("reveal", i, t, t + REVEAL)); t += REVEAL
    segs.append(("end", None, t, t + 2.4)); t += 2.4
    return segs, t


def _name(p):
    return p.get("who", "benny.webp").split(".")[0]


def _header(img, d, p, ri):
    ref = _cutout(p.get("who", "benny.webp"))
    rw = 150
    th = ref.resize((rw, int(ref.height * rw / ref.width)), Image.LANCZOS)
    d.rounded_rectangle((40, 70, 40 + rw + 16, 70 + th.height + 16), radius=20, fill=WHITE)
    img.paste(th, (48, 78), th)
    f1 = S.font("Bold", 86)
    title = p.get("title", "find benny")
    x0 = 40 + rw + 16
    tx = x0 + (W - x0 - d.textlength(title, font=f1)) / 2
    d.text((tx, 92), title, font=f1, fill=WHITE)
    # round dots: filled = done, ring = current
    for k in range(len(p["rounds"])):
        cx, cy = tx + d.textlength(title, font=f1) / 2 + (k - 1) * 56, 228
        if ri is not None and k < ri:
            d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=YELLOW)
        elif k == ri:
            d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), outline=YELLOW, width=5)
        else:
            d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), outline=(90, 90, 100), width=4)


def _spotlight(pic, cx, cy, r, k):
    """Dim everything except a soft circle around benny (k: 0..1 strength)."""
    mask = Image.new("L", pic.size, 0)
    ImageDraw.Draw(mask).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(r * 0.35))
    dark = Image.eval(pic, lambda v: int(v * (1 - 0.72 * k)))
    return Image.composite(pic, dark, mask)


def _frame(p, scenes, segs, t):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    seg = next(s for s in segs if s[2] <= t < s[3]) if t < segs[-1][3] else segs[-1]
    kind, ri, a, b = seg
    age = t - a
    if kind == "end":
        last_pic, _ = scenes[-1]
        img.paste(Image.eval(last_pic, lambda v: int(v * 0.25)), (0, PIC_Y))
        _header(img, d, p, len(p["rounds"]))
        f = S.font("Bold", 80)
        lines = p.get("end", "how many did you get?\n0, 1, 2 or 3").split("\n")
        y = PIC_Y + PIC_H / 2 - len(lines) * 60
        for ln in lines:
            k = min(age / 0.3, 1)
            d.text(((W - d.textlength(ln, font=f)) / 2, y + 20 * (1 - k)), ln, font=f, fill=YELLOW if "0" in ln else WHITE)
            y += 118
        tag = f"{_name(p)} lives in bemellou, our free app"
        f5 = S.font("Regular", 44)
        d.text(((W - d.textlength(tag, font=f5)) / 2, PIC_Y + PIC_H + 120), tag, font=f5, fill=(205, 205, 212))
        return img
    pic, (cx, cy, sz) = scenes[ri]
    r = p["rounds"][ri]
    _header(img, d, p, ri)
    if kind == "intro" and ri == 0 and p.get("dare"):
        # frame 1: the photo at full brightness, already moving, with the dare on top
        z = 1.16 - 0.16 * (age / INTRO)
        vw, vh = W / z, PIC_H / z
        crop = pic.crop((int((W - vw) / 2), int((PIC_H - vh) / 2), int((W + vw) / 2), int((PIC_H + vh) / 2)))
        img.paste(crop.resize((W, PIC_H), Image.BILINEAR), (0, PIC_Y))
        f = S.font("Bold", 124)
        lines = p["dare"].split("\n")
        y = PIC_Y + PIC_H / 2 - len(lines) * 75
        for ln in lines:
            d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=WHITE, stroke_width=9, stroke_fill=(0, 0, 0))
            y += 150
    elif kind == "intro":
        k = min(age / 0.25, 1)
        lift = 0.55 if ri == 0 else 0.15
        img.paste(Image.eval(pic, lambda v: int(v * (lift + 0.3 * k))), (0, PIC_Y))
        f = S.font("Bold", 130)
        s1 = f"ROUND {ri + 1}"
        d.text(((W - d.textlength(s1, font=f)) / 2, PIC_Y + PIC_H / 2 - 150), s1, font=f, fill=WHITE)
        f2 = S.font("Bold", 64)
        s2 = LABELS[ri] if ri < len(LABELS) else "harder"
        d.text(((W - d.textlength(s2, font=f2)) / 2, PIC_Y + PIC_H / 2 + 20), s2, font=f2, fill=YELLOW)
    elif kind == "count":
        # a slow breathing push-in keeps the frame alive while people search
        z = 1 + 0.04 * (age / (b - a))
        vw, vh = W / z, PIC_H / z
        crop = pic.crop((int((W - vw) / 2), int((PIC_H - vh) / 2), int((W + vw) / 2), int((PIC_H + vh) / 2)))
        img.paste(crop.resize((W, PIC_H), Image.BILINEAR), (0, PIC_Y))
        left = b - t
        by = PIC_Y + PIC_H + 50
        d.rounded_rectangle((80, by, W - 80, by + 26), radius=13, fill=(55, 55, 62))
        col = RED if left < 2.5 else WHITE
        d.rounded_rectangle((80, by, 80 + (W - 160) * max(left / (b - a), 0.001), by + 26), radius=13, fill=col)
        f3 = S.font("Bold", 130)
        num = str(math.ceil(left))
        pulse = 1 + (0.12 * max(0, 1 - (left % 1) * 4) if left < 3 else 0)
        f3 = S.font("Bold", int(130 * pulse))
        d.text(((W - d.textlength(num, font=f3)) / 2, by + 50), num, font=f3, fill=col)
    elif kind == "reveal":
        k = min(age / 0.75, 1)
        k = 1 - (1 - k) ** 3
        z = 1 + (r.get("dive", 2.4) - 1) * k
        vw, vh = W / z, PIC_H / z
        x0 = min(max((cx - vw / 2) * k + (W - vw) / 2 * (1 - k), 0), W - vw)
        y0 = min(max((cy - vh / 2) * k + (PIC_H - vh) / 2 * (1 - k), 0), PIC_H - vh)
        src = Image.blend(pic, r["_clear"], k) if r.get("_clear") else pic  # the camouflage fades as the spotlight lands
        view = src.crop((int(x0), int(y0), int(x0 + vw), int(y0 + vh))).resize((W, PIC_H), Image.LANCZOS)
        sx, sy = (cx - x0) * z, (cy - y0) * z
        rad = sz * z * 0.8
        view = _spotlight(view, sx, sy, rad * 1.25, k)
        img.paste(view, (0, PIC_Y))
        if k >= 0.98:
            sweep = min((age - 0.75) / 0.3, 1) * 360
            d.arc((sx - rad, sy - rad + PIC_Y, sx + rad, sy + rad + PIC_Y), -90, -90 + sweep, fill=RED, width=12)
        f4 = S.font("Bold", 92)
        msg = f"found {_name(p)}?"
        d.text(((W - d.textlength(msg, font=f4)) / 2, PIC_Y + PIC_H + 70), msg, font=f4, fill=YELLOW)
    return img


# ---------- original music ----------
def _kick(L=0.32):
    x = np.arange(int(L * SR)) / SR
    return (np.sin(2 * np.pi * (48 + 110 * np.exp(-x * 30)) * x) * np.exp(-x * 9)).astype(np.float32)


def _hat(rng, L=0.05):
    n = rng.standard_normal(int(L * SR))
    n = np.diff(n, prepend=0)  # crude high-pass
    return (n * np.exp(-np.arange(len(n)) / SR * 70) * 0.22).astype(np.float32)


def _music(segs, total, path, seed):
    rng = np.random.default_rng(seed)
    n = int(total * SR) + SR
    buf = np.zeros(n, np.float32)

    def add(at, s, g=1.0):
        i = int(at * SR); L = max(0, min(len(s), n - i)); buf[i:i + L] += s[:L] * g

    kick = _kick()
    for kind, ri, a, b in segs:
        if kind == "intro":
            L = int(0.5 * SR); x = np.arange(L) / SR  # whoosh
            add(a, (rng.standard_normal(L) * np.sin(np.pi * x / x[-1]) * 0.16).astype(np.float32))
            add(a + 0.05, kick, 0.8)
        elif kind == "count":
            bpm = 118 + 12 * ri
            beat = 60 / bpm
            t = a
            while t < b:
                left = b - t
                add(t, kick, 0.75)
                for sub in ((0.5,) if left > 2.5 else (0.25, 0.5, 0.75)):
                    add(t + beat * sub, _hat(rng), 1.0)
                # bass pulse on the root, a semitone up in the last 2.5s for tension
                L = int(beat * 0.9 * SR); x = np.arange(L) / SR
                f = 55 * (2 ** (1 / 12) if left < 2.5 else 1)
                add(t, (np.sign(np.sin(2 * np.pi * f * x)) * 0.05 * np.exp(-x * 3)).astype(np.float32))
                t += beat
            # riser over the final 2 seconds
            L = int(2.0 * SR); x = np.arange(L) / SR
            sweep = np.sin(2 * np.pi * (200 * x + 400 * x ** 2)) * (x / 2.0) ** 2 * 0.08
            noise = rng.standard_normal(L) * (x / 2.0) ** 2 * 0.06
            add(b - 2.0, (sweep + noise).astype(np.float32))
        elif kind == "reveal":
            L = int(1.6 * SR); x = np.arange(L) / SR
            bell = sum(np.sin(2 * np.pi * f * x) * g for f, g in ((659.3, 1), (987.8, .6), (1318.5, .35)))
            add(a + 0.75, (bell * np.exp(-x * 2.6) * 0.14).astype(np.float32))
            add(a + 0.75, kick, 0.5)
        elif kind == "end":
            for k, f in enumerate((261.6, 329.6, 392.0, 523.3)):
                L = int(1.8 * SR); x = np.arange(L) / SR
                add(a + k * 0.12, (np.sin(2 * np.pi * f * x) * np.exp(-x * 2) * 0.09).astype(np.float32))
    buf = np.tanh(buf[: int(total * SR)] * 1.4) * 0.8
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())


def render_gauntlet(p, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    segs, total = timeline(p)
    p = {**p, "rounds": [{**r, "hide": {**r["hide"], "img": r["hide"].get("img", p.get("who", "benny.webp"))}}
                         for r in p["rounds"]]}
    scenes = [_scene(r) for r in p["rounds"]]
    for r in p["rounds"]:  # same spot, no camouflage: what the reveal fades to
        r["_clear"] = _scene({**r, "hide": {**r["hide"], "blend": 0.0, "lum": 1.0, "soft": 0.4}})[0]
    out = out_dir / f"{p['id']}.mp4"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        vid, wav = td / "v.mp4", td / "a.wav"
        _music(segs, total, wav, sum(map(ord, p["id"])))
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                                 "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        for fi in range(int(total * FPS)):
            proc.stdin.write(_frame(p, scenes, segs, fi / FPS).tobytes())
        proc.stdin.close(); proc.wait()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(out)], check=True)
    return out
