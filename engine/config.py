"""Settings from .env (no dependencies)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"


def _load():
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load()


def get(key, default=None, required=False):
    v = os.environ.get(key, default)
    if required and not v:
        raise SystemExit(f"Missing {key} in .env (see .env.example)")
    return v


def set_value(key, value):
    lines = ENV.read_text().splitlines() if ENV.exists() else []
    out, done = [], False
    for ln in lines:
        if ln.split("=", 1)[0].strip() == key:
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(ln)
    if not done:
        out.append(f"{key}={value}")
    ENV.write_text("\n".join(out) + "\n")
    os.environ[key] = value


TZ = get("TIMEZONE", "America/Chicago")
GRAPH = get("GRAPH_VERSION", "v24.0")
REGULAR_SLOTS = [s.strip() for s in get("REGULAR_SLOTS", "11:40,16:40,19:40").split(",")]  # Dec 5: 5 flagship posts a week, one prime-time slot
TRIAL_SLOTS = [s.strip() for s in get("TRIAL_SLOTS", "08:40,10:20,12:55,14:50,16:25,19:05,22:40,23:55").split(",")]
TRIALS_PER_DAY = int(get("TRIALS_PER_DAY", "8"))
TRIAL_MIN_FOLLOWERS = int(get("TRIAL_MIN_FOLLOWERS", "200"))
MAX_REGULAR_PER_DAY = int(get("MAX_REGULAR_PER_DAY", "5"))
# launch boost: until the grid has LAUNCH_POSTS posts, add these slots so a profile visitor sees a full grid fast
LAUNCH_POSTS = int(get("LAUNCH_POSTS", "9"))
LAUNCH_SLOTS = [s.strip() for s in get("LAUNCH_SLOTS", "14:25,19:50").split(",")]


def regular_slots(published_count):
    if published_count < LAUNCH_POSTS:
        return sorted(REGULAR_SLOTS + LAUNCH_SLOTS)
    return REGULAR_SLOTS[:MAX_REGULAR_PER_DAY]
EXPLORE_SHARE = float(get("EXPLORE_SHARE", "0.3"))
AI_LABEL = get("AI_LABEL_SYNTHETIC_MEDIA", "false").lower() == "true"

SERIES_SLOT = os.environ.get("SERIES_SLOT", "18:00")  # serialized story: one episode a day, same time
FOCUS_FORMATS = os.environ.get("FOCUS_FORMATS", "story_split,lore_reel,pic_reel,find_reel,find_gauntlet,count_reel").split(",")  # see planner.plan
# days with a regular post (Mon=0 .. Sun=6). Sun-Thu evenings: 5 a week, each one made to travel
POST_WEEKDAYS = {int(x) for x in os.environ.get("POST_WEEKDAYS", "0,1,2,3,4,5,6").split(",") if x.strip()}
FOCUS_TAG = os.environ.get("FOCUS_TAG", "flagship")  # spec key: when >=1 flagged post is in stock, only those post
# Instagram usernames invited as collaborators on every regular reel (e.g. "bemellou"). Off until Rodrigo says yes:
# each invite has to be accepted from that account.
COLLABORATORS = [u.strip().lstrip("@") for u in os.environ.get("COLLABORATORS", "").split(",") if u.strip()]
