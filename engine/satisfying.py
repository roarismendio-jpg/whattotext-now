"""Procedural "satisfying" physics loops for the bottom half of split-screen story reels.

Original footage only (no gameplay or reposted clips, which Instagram demotes): a ball bounces inside a ring,
grows a little on every hit and leaves a hue-shifting outline trail, so the picture keeps building until the
last second. Each bounce is a pitched ping. Deterministic per seed, so a re-render gives the same video.
"""
import colorsys
import math
import random
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

FPS = 30
SR = 44100
PENTA = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24]


def _styles(rng):
    return rng.choice([
        {"bg": (8, 8, 14), "ring": (235, 235, 245), "sat": 0.75, "val": 1.0},
        {"bg": (12, 6, 20), "ring": (255, 214, 120), "sat": 0.6, "val": 1.0},
        {"bg": (4, 14, 16), "ring": (170, 255, 230), "sat": 0.55, "val": 0.95},
    ])


def simulate(seconds, w, h, seed):
    """Returns per-frame ball states [(x, y, r, hue)] and bounce times."""
    rng = random.Random(seed)
    cx, cy, R = w / 2, h / 2 + 10, min(w, h) / 2 - 34
    r = r0 = R * 0.07
    # grow so the ball nearly fills the ring right at the end: the payoff lands with the story's twist
    r_end = R * 0.9
    p = np.array([cx + rng.uniform(-R * 0.3, R * 0.3), cy - R * 0.4])
    ang = rng.uniform(0, 2 * math.pi)
    v = np.array([math.cos(ang), math.sin(ang)]) * R * 1.6
    g = np.array([0.0, R * 2.2])
    steps = 6
    dt = 1 / FPS / steps
    states, bounces, hue = [], [], rng.random()
    n = int(seconds * FPS)
    for fi in range(n):
        t = fi / FPS
        # the ball fills the ring exactly as the video ends: slow at first, then fast, so the payoff is the end
        r = r0 + (r_end - r0) * (t / seconds) ** 2.2
        for _ in range(steps):
            v = v + g * dt
            p = p + v * dt
            d = p - np.array([cx, cy])
            dist = float(np.hypot(*d))
            if dist + r >= R:
                nrm = d / dist
                v = v - 2 * float(v @ nrm) * nrm
                speed = float(np.hypot(*v))
                v = v / speed * max(speed, R * 1.9)  # never lets the bounce die out
                p = np.array([cx, cy]) + nrm * (R - r - 0.5)
                hue = (hue + 0.037) % 1
                if not bounces or t - bounces[-1] > 0.05:
                    bounces.append(t)
        states.append((float(p[0]), float(p[1]), r, hue))
    return states, bounces, (cx, cy, R)


def _tone_track(bounces, seconds, path, seed):
    rng = random.Random(seed)
    audio = np.zeros(int(seconds * SR) + SR, dtype=np.float32)
    base = rng.choice([392.0, 440.0, 349.2])
    for i, t in enumerate(bounces):
        f = base * 2 ** (PENTA[i % len(PENTA)] / 12) if i % 22 < 11 else base * 2 ** (PENTA[-1 - i % 11] / 12)
        n = int(0.32 * SR)
        tt = np.arange(n) / SR
        env = np.exp(-tt * 11)
        tone = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * env * 0.22
        s = int(t * SR)
        audio[s:s + n] += tone[: len(audio) - s]
    audio = np.clip(audio[: int(seconds * SR)], -1, 1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())


def render(seconds, out_mp4: Path, w=1080, h=640, seed=0):
    """Writes a silent sim video and a ping track next to it. Returns (video, wav)."""
    rng = random.Random(seed)
    st = _styles(rng)
    states, bounces, (cx, cy, R) = simulate(seconds, w, h, seed)
    canvas = Image.new("RGB", (w, h), st["bg"])
    cd = ImageDraw.Draw(canvas)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "20", "-pix_fmt", "yuv420p", str(out_mp4)], stdin=subprocess.PIPE)
    for i, (x, y, r, hue) in enumerate(states):
        col = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue, st["sat"], st["val"]))
        if i % 2 == 0:  # the outline trail is what builds the picture
            cd.ellipse((x - r, y - r, x + r, y + r), outline=col, width=3)
        frame = canvas.copy()
        d = ImageDraw.Draw(frame)
        d.ellipse((cx - R - 6, cy - R - 6, cx + R + 6, cy + R + 6), outline=st["ring"], width=7)
        d.ellipse((x - r, y - r, x + r, y + r), fill=col, outline=(255, 255, 255), width=4)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    wav = out_mp4.with_suffix(".wav")
    _tone_track(bounces, seconds, wav, seed)
    return out_mp4, wav


# ---- style 2: "escape the ring": a spinning ring with a gap; every ball that escapes spawns two more ----

def simulate_escape(seconds, w, h, seed, cap=70):
    rng = random.Random(seed)
    cx, cy, R = w / 2, h / 2 + 12, min(w, h) / 2 - 40
    gap = math.radians(rng.uniform(52, 64))  # wide enough that the first escape comes in ~2s
    spin = rng.choice([-1, 1]) * rng.uniform(1.0, 1.5)
    br = R * 0.065
    g = R * 2.0
    steps, dt = 6, 1 / FPS / 6
    rnd = lambda: np.array([math.cos(a := rng.uniform(0, 2 * math.pi)), math.sin(a)]) * R * rng.uniform(1.4, 1.9)
    P = np.array([[cx - 20, cy - R * 0.2], [cx + 20, cy - R * 0.1]])
    V = np.array([rnd(), rnd()])
    H = np.array([rng.random(), rng.random()])
    frames, bounces, escapes = [], [], []
    count = 2
    for fi in range(int(seconds * FPS)):
        t = fi / FPS
        rot = (spin * t) % (2 * math.pi)
        for _ in range(steps):
            V[:, 1] += g * dt
            P += V * dt
            D = P - np.array([cx, cy])
            dist = np.hypot(D[:, 0], D[:, 1])
            ang = (np.arctan2(D[:, 1], D[:, 0]) - rot) % (2 * math.pi)
            in_gap = ang < gap
            hit = (dist + br >= R) & (dist < R + br) & ~in_gap
            for i in np.nonzero(hit)[0]:
                n = D[i] / dist[i]
                V[i] = V[i] - 2 * (V[i] @ n) * n
                sp = np.hypot(*V[i])
                V[i] = V[i] / sp * max(sp, R * 1.7)
                P[i] = np.array([cx, cy]) + n * (R - br - 0.5)
                if not bounces or t - bounces[-1] > 0.06:
                    bounces.append(t)
            gone = dist > R + br * 3
            if gone.any():
                keep = ~gone
                k = int(gone.sum())
                P, V, H = P[keep], V[keep], H[keep]
                new = min(2 * k, max(cap - len(P), 0))
                if new:
                    P = np.vstack([P, np.tile([cx, cy - R * 0.15], (new, 1)) + np.array([[rng.uniform(-8, 8), rng.uniform(-8, 8)] for _ in range(new)])])
                    V = np.vstack([V, np.array([rnd() for _ in range(new)])])
                    H = np.concatenate([H, np.array([rng.random() for _ in range(new)])])
                count += new
                escapes.append(t)
                if len(P) == 0:
                    P, V, H = np.array([[cx, cy]]), np.array([rnd()]), np.array([rng.random()])
        frames.append((rot, P.copy(), H.copy(), count))
    return frames, bounces, escapes, (cx, cy, R, gap, br)


def render_escape(seconds, out_mp4: Path, w=1080, h=640, seed=0):
    from engine import screens as S
    rng = random.Random(seed + 7)
    st = _styles(rng)
    frames, bounces, escapes, (cx, cy, R, gap, br) = simulate_escape(seconds, w, h, seed)
    f = S.font("Bold", 40)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "20", "-pix_fmt", "yuv420p", str(out_mp4)], stdin=subprocess.PIPE)
    for rot, P, Hs, count in frames:
        frame = Image.new("RGB", (w, h), st["bg"])
        d = ImageDraw.Draw(frame)
        a0 = math.degrees(rot + gap)
        d.arc((cx - R - 5, cy - R - 5, cx + R + 5, cy + R + 5), start=a0, end=a0 + 360 - math.degrees(gap),
              fill=st["ring"], width=9)
        for (x, y), hu in zip(P, Hs):
            col = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hu, st["sat"], st["val"]))
            d.ellipse((x - br, y - br, x + br, y + br), fill=col)
        label = f"balls: {count}"
        d.text((w - 40 - d.textlength(label, font=f), 26), label, font=f, fill=st["ring"])
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    wav = out_mp4.with_suffix(".wav")
    # pings on bounces, a higher double note on every escape
    _tone_track(sorted(bounces + escapes), seconds, wav, seed)
    return out_mp4, wav


def render_any(seconds, out_mp4: Path, w=1080, h=640, seed=0, style=None):
    style = style or ("escape" if seed % 2 else "grow")
    return (render_escape if style == "escape" else render)(seconds, out_mp4, w, h, seed)
