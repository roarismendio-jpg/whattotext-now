"""pic_reel: a ridiculous fake-documentary told over real pictures (NASA public-domain photos, Bemellou's own product
shots). Each beat is one picture with a slow zoom, a meme-style caption that builds word by word, and optional
"evidence": a red circle drawn onto the photo, a Bemellou plush popping into the scene, a CLASSIFIED tag.

spec beat: {"img": "bootprint.jpg", "text": "in *1969* nasa cropped something", "zoom": "in|out|punch",
            "tag": "CLASSIFIED · 1969", "sticker": {"img": "benny.webp", "x": .62, "y": .45, "s": .38},
            "circle": [.62, .45, .2], "dur": 2.6}
Pictures live in media/assets/ (fetched by run.py fetch_assets on the runner).
"""
import math
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from engine import screens as S

W, H, FPS, SR = 1080, 1920, 30, 44100
ASSETS = Path(__file__).resolve().parent.parent / "media" / "assets"
YELLOW, WHITE, RED = (255, 214, 64), (255, 255, 255), (235, 40, 40)
_cache = {}


def _img(name, mode="RGB"):
    key = (name, mode)
    if key not in _cache:
        im = Image.open(ASSETS / name)
        _cache[key] = im.convert("RGBA" if mode == "RGBA" else "RGB")
    return _cache[key]


def _cutout(name):
    """Product shots on a light background become stickers: near-white pixels go transparent."""
    key = (name, "cut")
    if key not in _cache:
        im = _img(name, "RGBA")
        a = np.array(im)
        if a[..., 3].min() == 255:  # no alpha yet: key out the light background
            rgb = a[..., :3].astype(int)
            light = (rgb.min(axis=2) > 232) & (np.ptp(rgb, axis=2) < 22)
            a[..., 3] = np.where(light, 0, 255).astype(np.uint8)
            im = Image.fromarray(a).filter(ImageFilter.SMOOTH)
        bbox = im.getbbox()
        _cache[key] = im.crop(bbox) if bbox else im
    return _cache[key]


def _shade():
    if "shade" not in _cache:
        col = (np.clip((np.arange(H) - 950) / 970, 0, 1) * 190).astype(np.uint8)
        a = np.zeros((H, W, 4), np.uint8)
        a[..., 3] = col[:, None]
        _cache["shade"] = Image.fromarray(a, "RGBA")
    return _cache["shade"]


def _words(text):
    return [(w.replace("*", ""), "*" in w) for w in text.split()]


def timeline(p):
    t, beats = 0.0, []
    for i, b in enumerate(p["beats"]):
        ws = _words(b.get("text", ""))
        starts, tt = [], t + 0.12
        for w, _ in ws:
            starts.append(tt)
            tt += 0.15 + 0.012 * len(w)
        last = i == len(p["beats"]) - 1
        end = max(tt + (1.6 if last else 0.55), t + b.get("dur", 0))
        beats.append({**b, "t0": t, "t1": end, "ws": ws, "starts": starts})
        t = end
    return beats, t


def _cover(im, scale, focus=(0.5, 0.5)):
    iw, ih = im.size
    base = max(W / iw, H / ih) * scale
    nw, nh = int(iw * base), int(ih * base)
    big = im.resize((nw, nh), Image.BILINEAR)
    fx, fy = focus
    x = int(min(max(fx * nw - W / 2, 0), nw - W))
    y = int(min(max(fy * nh - H / 2, 0), nh - H))
    return big.crop((x, y, x + W, y + H)), (base, x, y, iw, ih)


def _caption(d, ws, starts, t, y_center=1330):
    size = 92
    while True:
        f = S.font("Bold", size)
        lines, cur, x = [], [], 0
        sp = d.textlength(" ", font=f)
        for i, (w, hi) in enumerate(ws):
            wl = d.textlength(w, font=f)
            if cur and x + wl > W - 120:
                lines.append(cur); cur, x = [], 0
            cur.append((i, w, hi, wl)); x += wl + sp
        if cur:
            lines.append(cur)
        if len(lines) <= 4 or size <= 62:
            break
        size -= 6
    lh = int(size * 1.2)
    y = y_center - len(lines) * lh // 2
    for line in lines:
        lw = sum(l[3] for l in line) + sp * (len(line) - 1)
        x = (W - lw) / 2
        for i, w, hi, wl in line:
            age = t - starts[i]
            if age >= 0:
                k = min(age / 0.1, 1)
                d.text((x, y + 18 * (1 - k)), w, font=f, fill=YELLOW if hi else WHITE,
                       stroke_width=7, stroke_fill=(0, 0, 0))
            x += wl + sp
        y += lh


def _frame(b, t, flash):
    age, dur = t - b["t0"], b["t1"] - b["t0"]
    z = b.get("zoom", "in")
    if z == "punch":
        scale = 1.0 + 0.22 * min(age / 0.18, 1) + 0.03 * age / dur
    elif z == "out":
        scale = 1.18 - 0.14 * age / dur
    else:
        scale = 1.02 + 0.12 * age / dur
    img, (base, ox, oy, iw, ih) = _cover(_img(b["img"]), scale, tuple(b.get("focus", (0.5, 0.5))))
    if b.get("shake") and age < 0.35:
        dx, dy = int(14 * math.sin(age * 90)), int(10 * math.cos(age * 77))
        img = img.transform(img.size, Image.AFFINE, (1, 0, dx, 0, 1, dy))
    img = img.convert("RGBA")
    # darken the caption band so the words always read
    img = Image.alpha_composite(img, _shade())
    st = b.get("sticker")
    if st and age >= st.get("at", 0.5):
        k = min((age - st.get("at", 0.5)) / 0.25, 1)
        pop = 1.18 * math.sin(k * math.pi / 2) if k < 1 else 1.0 + 0.03 * math.sin((age - st.get("at", .5)) * 5)
        cut = _cutout(st["img"])
        sw = max(int(W * st.get("s", 0.4) * pop), 2)
        sh = int(cut.height * sw / cut.width)
        sc = cut.resize((sw, sh), Image.BILINEAR).rotate(4 * math.sin(age * 3), expand=True, resample=Image.BICUBIC)
        img.alpha_composite(sc, (int(W * st.get("x", .5) - sc.width / 2), int(H * st.get("y", .45) - sc.height / 2)))
    d = ImageDraw.Draw(img)
    c = b.get("circle")
    at = (c[3] if len(c) > 3 else 0.4) if c else 0
    if c and age >= at:
        cx, cy, r = W * c[0], H * c[1], W * c[2]
        sweep = min((age - at) / 0.4, 1) * 360
        d.arc((cx - r, cy - r * 0.9, cx + r, cy + r * 0.9), -90, -90 + sweep, fill=RED, width=12)
    if b.get("tag"):
        f = S.font("Bold", 40)
        tw = d.textlength(b["tag"], font=f)
        d.rectangle((50, 170, 50 + tw + 40, 236), fill=RED)
        d.text((70, 178), b["tag"], font=f, fill=WHITE)
    _caption(d, b["ws"], b["starts"], t)
    if flash:
        img = Image.blend(img, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.55)
    return img.convert("RGB")


def _audio(beats, total, path, seed):
    rng = np.random.default_rng(seed)
    n = int(total * SR) + SR
    tt = np.arange(n) / SR
    # suspense bed: two detuned low tones with a slow swell
    buf = (np.sin(2 * np.pi * 55 * tt) + 0.7 * np.sin(2 * np.pi * 55.6 * tt)) * 0.035 * (0.6 + 0.4 * np.sin(tt * 0.9))
    buf = buf.astype(np.float32)

    def add(at, s):
        i = int(at * SR)
        L = max(0, min(len(s), n - i))
        buf[i:i + L] += s[:L]

    def boom(at, g=0.55):
        L = int(0.7 * SR); x = np.arange(L) / SR
        add(at, (np.sin(2 * np.pi * (60 - 25 * x) * x) * np.exp(-x * 5) * g).astype(np.float32))

    def whoosh(at):
        L = int(0.25 * SR); x = np.arange(L) / SR
        noise = rng.standard_normal(L) * np.sin(np.pi * x / x[-1]) * 0.12
        add(at, noise.astype(np.float32))

    for i, b in enumerate(beats):
        if i:
            whoosh(b["t0"] - 0.05)
        if b.get("zoom") == "punch" or b.get("shake"):
            boom(b["t0"])
        if b.get("sticker"):
            boom(b["t0"] + b["sticker"].get("at", 0.5), 0.4)
        for (w, hi), s0 in zip(b["ws"], b["starts"]):
            L = int(0.04 * SR); x = np.arange(L) / SR
            add(s0, (np.sin(2 * np.pi * (1400 if hi else 850) * x) * np.exp(-x * 100) * (0.13 if hi else 0.06)).astype(np.float32))
    buf = np.clip(buf[: int(total * SR)], -1, 1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((buf * 32767).astype(np.int16).tobytes())


def render_pic(p, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    beats, total = timeline(p)
    seed = sum(map(ord, p["id"]))
    out = out_dir / f"{p['id']}.mp4"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        vid, wav = td / "v.mp4", td / "a.wav"
        _audio(beats, total, wav, seed)
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                                 "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        bi = 0
        for fi in range(int(total * FPS)):
            t = fi / FPS
            while bi < len(beats) - 1 and t >= beats[bi]["t1"]:
                bi += 1
            b = beats[bi]
            flash = bi > 0 and t - b["t0"] < 2 / FPS
            proc.stdin.write(_frame(b, t, flash).tobytes())
        proc.stdin.close(); proc.wait()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(wav), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)], check=True)
    return out
