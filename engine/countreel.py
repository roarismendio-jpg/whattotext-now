"""count_reel: "how many bennys are in this photo?" Several Bennys hidden in one detailed photo (different sizes,
different camouflage), a short countdown, then the camera reveals them one by one with a running counter.

Why: the answer is a number, so everyone can comment it before the reveal (and argue after it). People who find 3
need to know if there were 4 or 7, so they stay to the end, and the last one (the hardest) makes them rewatch.
Optional decoys (Vita hidden among the Bennys) are crossed out on the reveal: "vita doesn't count".

spec: {"format": "count_reel", "img": "lagoon.jpg", "secs": 8, "focus": [x, y], "zoom": 1.0,
       "hides": [{"x", "y", "s", "rot", "blend", "soft"}, ...],          # Bennys, revealed in this order
       "decoys": [{"x", "y", "s", "rot", "blend", "img": "vita.webp"}],   # optional, crossed out at the end
       "dare": "most people\nsay 4",                                     # frame 1, over the moving photo
       "title": "how many bennys?", "end": "how many did you count?"}
x/y are fractions of the visible 1080x1250 picture window.
"""
import math
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from engine import screens as S
from engine.findreel import PIC_Y, PIC_H
from engine.picreel import _img, _cutout
from engine.gauntlet import _kick, _hat

W, H, FPS, SR = 1080, 1920, 30, 44100
RED, WHITE, YELLOW, BG, GREY = (240, 55, 55), (255, 255, 255), (255, 214, 64), (8, 8, 12), (205, 205, 212)
DARE = 1.3      # the dare sits over the first 1.3s of the countdown (the clock is already running)
STEP = 0.5      # one find every 0.5s on the reveal
END = 2.6


def _base(p):
    src = _img(p["img"])
    iw, ih = src.size
    sc = max(W / iw, PIC_H / ih) * p.get("zoom", 1.0)
    big = src.resize((int(iw * sc), int(ih * sc)), Image.LANCZOS)
    fx, fy = p.get("focus", (0.5, 0.5))
    x0 = int(min(max(fx * big.width - W / 2, 0), big.width - W))
    y0 = int(min(max(fy * big.height - PIC_H / 2, 0), big.height - PIC_H))
    return big.crop((x0, y0, x0 + W, y0 + PIC_H)).convert("RGBA")


def _place(pic, h, default="benny.webp", clear=False):
    """Composite one plush into pic (in place), colour-matched to its spot. Returns (cx, cy, size)."""
    cut = _cutout(h.get("img", default))
    bw = int(W * h.get("s", 0.05))
    st = cut.resize((bw, int(cut.height * bw / cut.width)), Image.LANCZOS).rotate(h.get("rot", 0), expand=True,
                                                                                    resample=Image.BICUBIC)
    cx, cy = int(W * h["x"]), int(PIC_H * h["y"])
    box = (cx - st.width // 2, cy - st.height // 2)
    patch = pic.crop((box[0], box[1], box[0] + st.width, box[1] + st.height)).convert("RGB")
    mean = np.asarray(patch).reshape(-1, 3).mean(0)
    a = np.asarray(st).astype(np.float32)
    k = 0.0 if clear else h.get("blend", 0.35)
    a[..., :3] = a[..., :3] * (1 - k) + mean * k
    lum = np.asarray(patch).mean() / 255
    a[..., :3] *= 1.0 if clear else h.get("lum", 0.55 + 0.6 * lum)
    st = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.4 if clear else h.get("soft", 0.6)))
    pic.alpha_composite(st, box)
    return cx, cy, max(st.width, st.height)


def scenes(p):
    """(hidden picture, clear picture, benny spots, decoy spots)"""
    base = _base(p)
    hid, clr = base.copy(), base.copy()
    spots = [_place(hid, h) for h in p["hides"]]
    dspots = [_place(hid, h, "vita.webp") for h in p.get("decoys", [])]
    for h in p["hides"]:
        _place(clr, h, clear=True)
    for h in p.get("decoys", []):
        _place(clr, h, "vita.webp", clear=True)
    return hid.convert("RGB"), clr.convert("RGB"), spots, dspots


def timeline(p):
    secs = p.get("secs", 8)
    n = len(p["hides"]) + (1 if p.get("decoys") else 0)
    rev = 0.5 + n * STEP + 0.4
    return {"count": (0.0, secs), "reveal": (secs, secs + rev), "end": (secs + rev, secs + rev + END)}, secs + rev + END


def _header(img, d, p, sub):
    ref = _cutout("benny.webp")
    rw = 150
    th = ref.resize((rw, int(ref.height * rw / ref.width)), Image.LANCZOS)
    d.rounded_rectangle((40, 70, 40 + rw + 16, 70 + th.height + 16), radius=20, fill=WHITE)
    img.paste(th, (48, 78), th)
    f1 = S.font("Bold", 80)
    title = p.get("title", "how many bennys?")
    x0 = 40 + rw + 16
    tx = x0 + (W - x0 - d.textlength(title, font=f1)) / 2
    d.text((tx, 92), title, font=f1, fill=WHITE)
    if sub:
        f2 = S.font("Bold", 34)
        sw = d.textlength(sub, font=f2)
        sx = tx + (d.textlength(title, font=f1) - sw) / 2
        d.rounded_rectangle((sx - 22, 206, sx + sw + 22, 254), radius=24, fill=YELLOW)
        d.text((sx, 211), sub, font=f2, fill=(20, 20, 20))


def _spot_mask(size, circles):
    mask = Image.new("L", size, 0)
    md = ImageDraw.Draw(mask)
    for (x, y, r) in circles:
        md.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(18))


def _frame(p, sc, tl, t):
    hid, clr, spots, dspots = sc
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    c0, c1 = tl["count"]
    r0, r1 = tl["reveal"]
    n = len(spots)
    if t < c1:
        _header(img, d, p, "comment your number")
        z = 1.12 - 0.12 * min(t / DARE, 1) if t < DARE else 1 + 0.035 * ((t - DARE) / max(c1 - DARE, 0.1))
        vw, vh = W / z, PIC_H / z
        crop = hid.crop((int((W - vw) / 2), int((PIC_H - vh) / 2), int((W + vw) / 2), int((PIC_H + vh) / 2)))
        img.paste(crop.resize((W, PIC_H), Image.BILINEAR), (0, PIC_Y))
        if t < DARE and p.get("dare"):
            fade = 1 if t < DARE - 0.25 else (DARE - t) / 0.25
            f = S.font("Bold", 118)
            lines = p["dare"].split("\n")
            y = PIC_Y + PIC_H / 2 - len(lines) * 72
            col = tuple(int(255 * fade + 120 * (1 - fade)) for _ in range(3))
            for ln in lines:
                d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=col, stroke_width=9, stroke_fill=(0, 0, 0))
                y += 144
        left = c1 - t
        by = PIC_Y + PIC_H + 50
        d.rounded_rectangle((80, by, W - 80, by + 26), radius=13, fill=(55, 55, 62))
        col = RED if left < 2.5 else WHITE
        d.rounded_rectangle((80, by, 80 + (W - 160) * max(left / (c1 - c0), 0.001), by + 26), radius=13, fill=col)
        pulse = 1 + (0.12 * max(0, 1 - (left % 1) * 4) if left < 3 else 0)
        f3 = S.font("Bold", int(130 * pulse))
        num = str(math.ceil(left))
        d.text(((W - d.textlength(num, font=f3)) / 2, by + 50), num, font=f3, fill=col)
        return img
    if t < r1:
        age = t - r0
        k = min(age / 0.4, 1)
        pic = Image.blend(hid, clr, k)
        found = [i for i in range(n) if age >= 0.5 + i * STEP]
        circles = [(spots[i][0], spots[i][1], spots[i][2] * 0.95) for i in found]
        show_dec = dspots and age >= 0.5 + n * STEP
        if show_dec:
            circles += [(x, y, s * 0.95) for x, y, s in dspots]
        mask = _spot_mask(pic.size, circles)
        dark = Image.eval(pic, lambda v: int(v * (1 - 0.62 * k)))
        img.paste(Image.composite(pic, dark, mask), (0, PIC_Y))
        _header(img, d, p, None)
        for j, i in enumerate(found):
            x, y, s = spots[i]
            rr = s * 0.8
            sweep = min((age - 0.5 - i * STEP) / 0.2, 1) * 360
            d.arc((x - rr, y - rr + PIC_Y, x + rr, y + rr + PIC_Y), -90, -90 + sweep, fill=RED, width=10)
            fN = S.font("Bold", 44)
            lab = str(j + 1)
            d.text((x + rr * 0.75, y - rr * 1.15 + PIC_Y - 10), lab, font=fN, fill=YELLOW, stroke_width=4, stroke_fill=(0, 0, 0))
        if show_dec:
            for x, y, s in dspots:
                rr = s * 0.8
                d.ellipse((x - rr, y - rr + PIC_Y, x + rr, y + rr + PIC_Y), outline=WHITE, width=8)
                d.line((x - rr * 0.7, y - rr * 0.7 + PIC_Y, x + rr * 0.7, y + rr * 0.7 + PIC_Y), fill=WHITE, width=8)
        f4 = S.font("Bold", 150)
        cnt = str(len(found))
        d.text(((W - d.textlength(cnt, font=f4)) / 2, PIC_Y + PIC_H + 40), cnt, font=f4, fill=YELLOW)
        if show_dec:
            f5 = S.font("Bold", 52)
            msg = "vita doesn't count"
            d.text(((W - d.textlength(msg, font=f5)) / 2, PIC_Y + PIC_H + 215), msg, font=f5, fill=WHITE)
        return img
    # end card: the answer stays visible behind the question
    age = t - tl["end"][0]
    mask = _spot_mask(clr.size, [(x, y, s * 0.95) for x, y, s in spots])
    dark = Image.eval(clr, lambda v: int(v * 0.22))
    img.paste(Image.composite(Image.eval(clr, lambda v: int(v * 0.6)), dark, mask), (0, PIC_Y))
    _header(img, d, p, None)
    k = min(age / 0.3, 1)
    f = S.font("Bold", 92)
    lines = [f"there were {n}"] + p.get("end", "how many did you count?").split("\n")
    y = PIC_Y + PIC_H / 2 - len(lines) * 62
    for ii, ln in enumerate(lines):
        ff = f if ii == 0 else S.font("Bold", 70)
        d.text(((W - d.textlength(ln, font=ff)) / 2, y + 20 * (1 - k)), ln, font=ff, fill=YELLOW if ii == 0 else WHITE,
               stroke_width=6, stroke_fill=(0, 0, 0))
        y += 124
    tag = "benny lives in bemellou, our free app"
    f5 = S.font("Regular", 44)
    d.text(((W - d.textlength(tag, font=f5)) / 2, PIC_Y + PIC_H + 120), tag, font=f5, fill=GREY)
    return img


def _music(p, tl, total, path, seed):
    rng = np.random.default_rng(seed)
    nn = int(total * SR) + SR
    buf = np.zeros(nn, np.float32)

    def add(at, s, g=1.0):
        i = int(at * SR); L = max(0, min(len(s), nn - i)); buf[i:i + L] += s[:L] * g

    kick = _kick()
    c0, c1 = tl["count"]
    beat, t = 60 / 124, 0.0
    while t < c1:
        left = c1 - t
        add(t, kick, 0.75)
        for sub in ((0.5,) if left > 2.5 else (0.25, 0.5, 0.75)):
            add(t + beat * sub, _hat(rng), 1.0)
        L = int(beat * 0.9 * SR); x = np.arange(L) / SR
        f = 55 * (2 ** (1 / 12) if left < 2.5 else 1)
        add(t, (np.sign(np.sin(2 * np.pi * f * x)) * 0.05 * np.exp(-x * 3)).astype(np.float32))
        t += beat
    L = int(2.0 * SR); x = np.arange(L) / SR
    add(c1 - 2.0, (np.sin(2 * np.pi * (200 * x + 400 * x ** 2)) * (x / 2.0) ** 2 * 0.08
                   + rng.standard_normal(L) * (x / 2.0) ** 2 * 0.06).astype(np.float32))
    r0 = tl["reveal"][0]
    scale = [523.3, 587.3, 659.3, 784.0, 880.0, 1046.5, 1174.7, 1318.5, 1568.0, 1760.0]
    for i in range(len(p["hides"])):  # one rising pluck per find
        L = int(0.6 * SR); x = np.arange(L) / SR
        f = scale[min(i, len(scale) - 1)]
        add(r0 + 0.5 + i * STEP, ((np.sin(2 * np.pi * f * x) + 0.4 * np.sin(4 * np.pi * f * x)) * np.exp(-x * 7) * 0.16).astype(np.float32))
    if p.get("decoys"):
        L = int(0.35 * SR); x = np.arange(L) / SR
        add(r0 + 0.5 + len(p["hides"]) * STEP, (np.sin(2 * np.pi * 110 * x) * np.exp(-x * 9) * 0.25).astype(np.float32))
    for k, f in enumerate((261.6, 329.6, 392.0, 523.3)):
        L = int(1.8 * SR); x = np.arange(L) / SR
        add(tl["end"][0] + k * 0.12, (np.sin(2 * np.pi * f * x) * np.exp(-x * 2) * 0.09).astype(np.float32))
    buf = np.tanh(buf[: int(total * SR)] * 1.4) * 0.8
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())


def render_count(p, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    tl, total = timeline(p)
    sc = scenes(p)
    out = out_dir / f"{p['id']}.mp4"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        vid, wav = td / "v.mp4", td / "a.wav"
        _music(p, tl, total, wav, sum(map(ord, p["id"])))
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                                 "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        for fi in range(int(total * FPS)):
            proc.stdin.write(_frame(p, sc, tl, fi / FPS).tobytes())
        proc.stdin.close(); proc.wait()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(out)], check=True)
    return out
