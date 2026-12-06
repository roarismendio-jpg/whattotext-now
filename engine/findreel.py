"""find_reel: "can you find benny?" A hidden-object challenge on a real, detailed photo (NASA public domain).
Benny (Bemellou's egg plush) is hidden small and colour-matched somewhere in the picture. A countdown runs with a
ticking clock that speeds up; at zero the camera dives to his spot and circles him. People stare for the whole
video, rewatch when they miss him, and comment the second they found him.

spec: {"format": "find_reel", "img": "deep_field.jpg", "level": 3, "secs": 9,
       "hide": {"x": .71, "y": .38, "s": .045, "rot": -20, "blend": .35, "img": "benny.webp"},
       "title": "find benny", "end": "comment the second you found him"}
x/y are fractions of the visible 1080x1350 picture area (not the source image).
"""
import math
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from engine import screens as S
from engine.picreel import _img, _cutout

W, H, FPS, SR = 1080, 1920, 30, 44100
PIC_Y, PIC_H = 300, 1250  # picture window
RED, WHITE, YELLOW = (240, 50, 50), (255, 255, 255), (255, 214, 64)


def _scene(p):
    """The full picture window with benny already hidden inside it."""
    src = _img(p["img"])
    iw, ih = src.size
    sc = max(W / iw, PIC_H / ih) * p.get("zoom", 1.0)
    big = src.resize((int(iw * sc), int(ih * sc)), Image.LANCZOS)
    fx, fy = p.get("focus", (0.5, 0.5))
    x0 = int(min(max(fx * big.width - W / 2, 0), big.width - W))
    y0 = int(min(max(fy * big.height - PIC_H / 2, 0), big.height - PIC_H))
    pic = big.crop((x0, y0, x0 + W, y0 + PIC_H)).convert("RGBA")
    h = p["hide"]
    cut = _cutout(h.get("img", "benny.webp"))
    bw = int(W * h.get("s", 0.05))
    st = cut.resize((bw, int(cut.height * bw / cut.width)), Image.LANCZOS).rotate(h.get("rot", 0), expand=True,
                                                                                    resample=Image.BICUBIC)
    cx, cy = int(W * h["x"]), int(PIC_H * h["y"])
    box = (cx - st.width // 2, cy - st.height // 2)
    # colour-match: pull benny toward the local colour and brightness so he sits in the photo
    patch = pic.crop((box[0], box[1], box[0] + st.width, box[1] + st.height)).convert("RGB")
    mean = np.asarray(patch).reshape(-1, 3).mean(0)
    a = np.asarray(st).astype(np.float32)
    k = h.get("blend", 0.35)
    a[..., :3] = a[..., :3] * (1 - k) + mean * k
    lum = np.asarray(patch).mean() / 255
    a[..., :3] *= h.get("lum", 0.55 + 0.6 * lum)
    st = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(h.get("soft", 0.6)))
    pic.alpha_composite(st, box)
    return pic.convert("RGB"), (cx, cy, max(st.width, st.height))


def timeline(p):
    secs = p.get("secs", 9)
    return {"count": (0.0, secs), "dive": (secs, secs + 1.3), "end": (secs + 1.3, secs + 3.4)}, secs + 3.4


def _frame(p, pic, spot, t, tl):
    img = Image.new("RGB", (W, H), (10, 10, 14))
    d = ImageDraw.Draw(img)
    cx, cy, sz = spot
    c0, c1 = tl["count"]
    if t < tl["dive"][0]:
        img.paste(pic, (0, PIC_Y))
    else:
        # dive: zoom from the full picture into benny over 0.9s, then hold
        k = min((t - tl["dive"][0]) / 0.9, 1)
        k = 1 - (1 - k) ** 3
        z = 1 + 2.6 * k
        vw, vh = W / z, PIC_H / z
        x0 = min(max((cx - vw / 2) * k, 0), W - vw)
        y0 = min(max((cy - vh / 2) * k, 0), PIC_H - vh)
        crop = pic.crop((int(x0), int(y0), int(x0 + vw), int(y0 + vh))).resize((W, PIC_H), Image.LANCZOS)
        img.paste(crop, (0, PIC_Y))
        if k >= 1:
            ring_age = t - tl["dive"][0] - 0.9
            r = sz * z * 0.75
            sx, sy = (cx - x0) * z, (cy - y0) * z + PIC_Y
            sweep = min(ring_age / 0.35, 1) * 360
            d.arc((sx - r, sy - r, sx + r, sy + r), -90, -90 + sweep, fill=RED, width=12)
    # header: who you're looking for (a little "wanted" card), then the challenge
    ref = _cutout(p["hide"].get("img", "benny.webp"))
    rw = 170
    thumb = ref.resize((rw, int(ref.height * rw / ref.width)), Image.LANCZOS)
    d.rounded_rectangle((44, 60, 44 + rw + 20, 60 + thumb.height + 20), radius=22, fill=(255, 255, 255))
    img.paste(thumb, (54, 70), thumb)
    f1 = S.font("Bold", 92)
    title = p.get("title", "find benny")
    tx = 44 + rw + 20 + ((W - (44 + rw + 20)) - d.textlength(title, font=f1)) / 2
    d.text((tx, 105), title, font=f1, fill=WHITE)
    lv = f"LEVEL {p.get('level', 1)}"
    f2 = S.font("Bold", 34)
    lw = d.textlength(lv, font=f2)
    lx = tx + (d.textlength(title, font=f1) - lw) / 2
    d.rounded_rectangle((lx - 24, 216, lx + lw + 24, 264), radius=24, fill=YELLOW)
    d.text((lx, 221), lv, font=f2, fill=(20, 20, 20))
    # countdown
    left = max(c1 - t, 0)
    by = PIC_Y + PIC_H + 60
    d.rounded_rectangle((80, by, W - 80, by + 28), radius=14, fill=(60, 60, 66))
    frac = left / (c1 - c0)
    col = RED if left < 3 else WHITE
    if frac > 0:
        d.rounded_rectangle((80, by, 80 + (W - 160) * frac, by + 28), radius=14, fill=col)
    f3 = S.font("Bold", 120)
    if t < c1:
        num = str(math.ceil(left))
        d.text(((W - d.textlength(num, font=f3)) / 2, by + 60), num, font=f3, fill=col)
    elif t < tl["end"][0]:
        msg = "there he is"
        f4 = S.font("Bold", 84)
        d.text(((W - d.textlength(msg, font=f4)) / 2, by + 80), msg, font=f4, fill=YELLOW)
    else:
        f4 = S.font("Bold", 64)
        msg = p.get("end", "comment the second you found him")
        words, lines, cur = msg.split(), [], ""
        for w_ in words:
            if d.textlength((cur + " " + w_).strip(), font=f4) > W - 140:
                lines.append(cur); cur = w_
            else:
                cur = (cur + " " + w_).strip()
        lines.append(cur)
        yy = by + 60
        for ln in lines:
            d.text(((W - d.textlength(ln, font=f4)) / 2, yy), ln, font=f4, fill=WHITE)
            yy += 76
    f5 = S.font("Regular", 30)
    tag = "benny · from bemellou"
    d.text(((W - d.textlength(tag, font=f5)) / 2, H - 70), tag, font=f5, fill=(150, 150, 160))
    return img


def _audio(p, tl, total, path):
    n = int(total * SR) + SR
    buf = np.zeros(n, np.float32)

    def add(at, s):
        i = int(at * SR); L = max(0, min(len(s), n - i)); buf[i:i + L] += s[:L]

    c0, c1 = tl["count"]
    t, step = 0.0, 0.5
    while t < c1:  # clock ticks, faster in the last 3 seconds
        L = int(0.03 * SR); x = np.arange(L) / SR
        add(t, (np.sin(2 * np.pi * 1800 * x) * np.exp(-x * 160) * (0.25 if c1 - t < 3 else 0.14)).astype(np.float32))
        t += 0.25 if c1 - t < 3 else step
    L = int(1.6 * SR); x = np.arange(L) / SR
    chord = sum(np.sin(2 * np.pi * f * x) for f in (523.3, 659.3, 784.0)) * np.exp(-x * 2.2) * 0.12
    add(tl["dive"][0] + 0.9, chord.astype(np.float32))
    L = int(0.5 * SR); x = np.arange(L) / SR
    add(tl["dive"][0], (np.random.default_rng(1).standard_normal(L) * np.sin(np.pi * x / x[-1]) * 0.1).astype(np.float32))
    buf = np.clip(buf[: int(total * SR)], -1, 1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())


def render_find(p, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    tl, total = timeline(p)
    pic, spot = _scene(p)
    out = out_dir / f"{p['id']}.mp4"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        vid, wav = td / "v.mp4", td / "a.wav"
        _audio(p, tl, total, wav)
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                                 "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        for fi in range(int(total * FPS)):
            proc.stdin.write(_frame(p, pic, spot, fi / FPS, tl).tobytes())
        proc.stdin.close(); proc.wait()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)], check=True)
    return out
