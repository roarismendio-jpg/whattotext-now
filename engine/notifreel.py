"""notif_reel: an iPhone lock screen where notifications land one by one and tell a story in 6-10s.

Built for sends: the story is a situation people recognise instantly ("the 4 notifications that ruin a sunday"),
told in their own phone's language, short enough to loop. Spec:

  {"id": "n4-01", "format": "notif_reel", "hook": "...", "hook_pattern": "...", "cluster": "...", "caption": "...",
   "clock": "11:47 PM",                # optional; drives the big clock and the status bar
   "date": "Sunday, December 6",       # optional
   "notifs": [{"app": "Messages", "from": "mom", "text": "call me when you can"},
              {"app": "Venmo", "text": "marcus requested $214.00 for 'airbnb'"}, ...],
   "beat": 1.1}                        # optional seconds between notifications

Apps are drawn as plain coloured squares with a letter (no logos)."""
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from . import screens as S
from .reels import synth_audio, W, H, FPS

APPS = {  # colour, letter, label shown on the notification
    "Messages": ("#34C759", "M", "Messages"), "Venmo": ("#3D95CE", "V", "Venmo"),
    "Calendar": ("#FF3B30", "31", "Calendar"), "Canvas": ("#E13F2B", "C", "Canvas"),
    "Mail": ("#1A82FB", "@", "Mail"), "Bank": ("#1F6F4A", "$", "Bank"), "Phone": ("#34C759", "P", "Phone"),
    "Screen Time": ("#5E5CE6", "S", "Screen Time"), "Reminders": ("#FF9500", "R", "Reminders"),
    "Instagram": ("#C13584", "IG", "Instagram"), "Uber Eats": ("#06C167", "U", "Uber Eats"),
    "Group": ("#34C759", "M", "Messages"), "Notes": ("#FFCC00", "N", "Notes"), "Health": ("#FF2D55", "H", "Health"),
    "Alarm": ("#FF9500", "A", "Clock"), "LinkedIn": ("#0A66C2", "in", "LinkedIn"), "Spotify": ("#1DB954", "S", "Spotify"),
}
CARD_X0, CARD_X1 = 36, W - 36


def _wallpaper(seed):
    rng = random.Random(seed)
    palettes = [("#0B1026", "#3A1C5C", "#C0587E"), ("#05141F", "#0E4D64", "#5FB3A9"), ("#1A0F0A", "#5C2A1C", "#D9895B"),
                ("#0D0D12", "#24243E", "#6A5ACD"), ("#0A1A12", "#1E4D3A", "#9BC48A")]
    a, b, c = (tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in rng.choice(palettes))
    small = Image.new("RGB", (9, 16))
    px = small.load()
    for y in range(16):
        for x in range(9):
            f = y / 15
            g = (rng.random() - 0.5) * 0.25
            mix = [int((a[i] * (1 - f) + b[i] * f) * (1 - abs(g)) + c[i] * abs(g)) for i in range(3)]
            px[x, y] = tuple(max(0, min(255, v)) for v in mix)
    return small.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(60))


def _card_h(d, n):
    f = S.font("Regular", 38)
    lines = S.wrap(d, n["text"], f, CARD_X1 - CARD_X0 - 170)[:3]
    return 112 + 48 * len(lines), lines


def _draw_card(base, n, y, alpha=1.0):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    h, lines = _card_h(d, n)
    d.rounded_rectangle((CARD_X0, y, CARD_X1, y + h), radius=44, fill=(245, 245, 247, int(205 * alpha)))
    col, letter, label = APPS.get(n.get("app", "Messages"), ("#8E8E93", n.get("app", "?")[:1], n.get("app", "")))
    ix, iy = CARD_X0 + 30, y + 32
    d.rounded_rectangle((ix, iy, ix + 96, iy + 96), radius=24, fill=col)
    fl = S.font("Bold", 44 if len(letter) == 1 else 34)
    d.text((ix + 48 - d.textlength(letter, font=fl) / 2, iy + 22), letter, font=fl, fill="white")
    tx = ix + 126
    title = n.get("from") or label
    d.text((tx, y + 28), title, font=S.font("SemiBold", 38), fill=(20, 20, 22, int(255 * alpha)))
    ago = n.get("ago", "now")
    fa = S.font("Regular", 30)
    d.text((CARD_X1 - 34 - d.textlength(ago, font=fa), y + 34), ago, font=fa, fill=(110, 110, 115, int(255 * alpha)))
    yy = y + 78
    for ln in lines:
        d.text((tx, yy), ln, font=S.font("Regular", 38), fill=(30, 30, 32, int(255 * alpha)))
        yy += 48
    base.alpha_composite(ov)
    return h


def build(p, seed):
    """Event times: notification i appears at t_i. Short beats keep the whole story under ~10s."""
    rng = random.Random(seed)
    t = 0.35
    times = []
    for n in p["notifs"]:
        times.append(t)
        t += float(p.get("beat", 0)) or (0.75 + min(0.9, len(n["text"]) * 0.012) + rng.uniform(-0.08, 0.12))
    return times, t + 1.4


def render_notif_reel(p, out_dir: Path, seed=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = seed if seed is not None else sum(map(ord, p["id"]))
    S.set_device(p)
    S.DEVICE["dark"] = True
    if p.get("clock"):
        S.DEVICE["clock"] = p["clock"].split()[0]
    times, total = build(p, seed)
    wall = _wallpaper(seed).convert("RGBA")
    d0 = ImageDraw.Draw(wall)
    S.status_bar(d0, W, dark=True)
    # hook: a white label at the top, same family as the chat reels, so frame 1 says what this is
    hk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dh = ImageDraw.Draw(hk)
    f, lines, lh = S.fit_text(dh, p["hook"], "Bold", W - 150, 330, 74, 52, lh=1.15)
    bh = len(lines) * lh + 52
    widest = max(dh.textlength(ln, font=f) for ln in lines)
    x0 = (W - widest) / 2 - 36
    dh.rounded_rectangle((x0, 120, W - x0, 120 + bh), radius=28, fill="white")
    yy = 144
    for ln in lines:
        dh.text(((W - dh.textlength(ln, font=f)) / 2, yy), ln, font=f, fill=S.INK)
        yy += lh
    wall.alpha_composite(hk)
    clock_y = 120 + bh + 40
    dc = ImageDraw.Draw(wall)
    date = p.get("date", "")
    if date:
        fd = S.font("SemiBold", 40)
        dc.text(((W - dc.textlength(date, font=fd)) / 2, clock_y), date, font=fd, fill=(255, 255, 255, 230))
    big = S.DEVICE["clock"]
    fb = S.font("Bold", 210)
    dc.text(((W - dc.textlength(big, font=fb)) / 2, clock_y + 40), big, font=fb, fill=(255, 255, 255, 235))
    for cx in (150, W - 150):  # flashlight + camera buttons and the home bar, like a real lock screen
        dc.ellipse((cx - 62, H - 250, cx + 62, H - 126), fill=(40, 40, 46, 170))
    dc.ellipse((150 - 14, H - 202, 150 + 14, H - 174), outline=(255, 255, 255, 220), width=5)
    dc.rounded_rectangle((W - 150 - 26, H - 206, W - 150 + 26, H - 170), radius=8, outline=(255, 255, 255, 220), width=5)
    dc.rounded_rectangle((W / 2 - 140, H - 40, W / 2 + 140, H - 30), radius=5, fill=(255, 255, 255, 210))
    stack_top = clock_y + 330
    dims = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    heights = [_card_h(dims, n)[0] for n in p["notifs"]]

    out = out_dir / f"{p['id']}.mp4"
    silent = out_dir / f".{p['id']}_v.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "20", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    n_frames = int(total * FPS)
    gap = 18
    for fi in range(n_frames):
        t = fi / FPS
        img = wall.copy()
        shown = [i for i, ti in enumerate(times) if t >= ti]
        # newest on top: stack drawn top-down from the newest; each new card slides in over 0.22s
        y = stack_top
        for k, i in enumerate(reversed(shown)):
            age = t - times[i]
            if k == 0 and age < 0.22:
                e = age / 0.22
                e = 1 - (1 - e) ** 3
                _draw_card(img, p["notifs"][i], int(y - 90 * (1 - e)), alpha=e)
                y += int((heights[i] + gap) * e)
                continue
            if y > H - 260:
                break
            _draw_card(img, p["notifs"][i], int(y))
            y += heights[i] + gap
        proc.stdin.write(img.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    wav = out_dir / f".{p['id']}.wav"
    synth_audio([(ti, "them", None) for ti in times], total, wav, seed)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    silent.unlink(missing_ok=True)
    wav.unlink(missing_ok=True)
    return out
