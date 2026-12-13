"""Scoring, explore/exploit scheduling (Thompson-style sampling over arms), test evaluation,
winner detection. Arms = (format, hook_pattern)."""
import json
import random
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import config, db

TZ = ZoneInfo(config.TZ)
MIN_REACH = {"regular": 500, "trial": 300}
JUDGE_AFTER_H = 48
# cold start: a tiny account rarely hits 500 reach, which would leave the bandit blind. Until 500 followers,
# judge sooner and at a lower bar; zero-reach posts still count (that IS the signal: the format didn't travel).
EARLY_MIN_REACH = {"regular": 0, "trial": 50}
EARLY_JUDGE_AFTER_H = 24


def _bars(c):
    row = c.execute("select count from followers order by date desc limit 1").fetchone() if _has_followers(c) else None
    f = (row[0] if row else 0) or 0
    return (EARLY_MIN_REACH, EARLY_JUDGE_AFTER_H) if f < 500 else (MIN_REACH, JUDGE_AFTER_H)


def _has_followers(c):
    return c.execute("select 1 from sqlite_master where type='table' and name='followers'").fetchone() is not None
REEL_FORMATS = {"typing_reel", "thread_reel", "notif_reel", "story_split", "lore_reel", "pic_reel", "find_reel", "find_gauntlet", "count_reel"}


def now():
    return datetime.now(timezone.utc)


def score(m, fmt):
    if not m:
        return None
    r = m["reach"] or 0
    if r == 0:
        return 0.0  # shown to nobody: a real (bad) result, not missing data
    s = ((m["shares"] or 0) * 3 + (m["saves"] or 0) * 2 + (m["follows"] or 0) * 10 +
         (m["comments"] or 0) + (m["likes"] or 0) * 0.5) / r * 1000
    if fmt in REEL_FORMATS and m["skip_rate"] is not None:
        sk = m["skip_rate"] / 100 if m["skip_rate"] > 1 else m["skip_rate"]
        s *= (1 - 0.5 * sk)
    return round(s, 2)


def judged(c):
    """Published posts old enough and with enough reach to count. Returns list of dicts."""
    out = []
    min_reach, after_h = _bars(c)
    for p in c.execute("select * from posts where status='published'"):
        pub = datetime.fromisoformat(p["published_at"])
        m = db.latest_metrics(c, p["id"])
        if not m:
            continue
        ready = (now() - pub) >= timedelta(hours=after_h) and (m["reach"] or 0) >= min_reach[p["kind"]]
        out.append({"id": p["id"], "format": p["format"], "hook_pattern": p["hook_pattern"], "cluster": p["cluster"],
                    "kind": p["kind"], "pair": p["pair"], "published_at": p["published_at"], "permalink": p["permalink"],
                    "reach": m["reach"], "views": m["views"], "likes": m["likes"], "comments": m["comments"], "shares": m["shares"], "saves": m["saves"],
                    "follows": m["follows"], "skip_rate": m["skip_rate"], "score": score(m, p["format"]),
                    "judged": ready, "hook": db.spec(p).get("hook")})
    return out


def arm_stats(rows, key=lambda r: (r["format"], r["hook_pattern"])):
    g = defaultdict(list)
    for r in rows:
        if r["judged"] and r["score"] is not None:
            g[key(r)].append(r["score"])
    return {k: {"n": len(v), "mean": statistics.mean(v), "median": statistics.median(v)} for k, v in g.items()}


def _sample(stats, arm, prior_mean, prior_sd, rnd):
    s = stats.get(arm)
    if not s:
        return rnd.gauss(prior_mean, prior_sd)  # untried arms get prior uncertainty
    n = s["n"] + 2  # shrink toward prior
    mean = (s["mean"] * s["n"] + prior_mean * 2) / n
    return rnd.gauss(mean, prior_sd / (n ** 0.5))


def pick(candidates, stats, rnd, explore_share):
    """candidates: list of post rows. Returns one row."""
    arms = defaultdict(list)
    for p in candidates:
        arms[(p["format"], p["hook_pattern"])].append(p)
    all_scores = [s["mean"] for s in stats.values()]
    prior_mean = statistics.mean(all_scores) if all_scores else 1.0
    prior_sd = (statistics.pstdev(all_scores) if len(all_scores) > 1 else 0) or max(prior_mean * 0.5, 0.5)
    if rnd.random() < explore_share:
        arm = min(arms, key=lambda a: (stats.get(a, {}).get("n", 0), rnd.random()))
    else:
        arm = max(arms, key=lambda a: _sample(stats, a, prior_mean, prior_sd, rnd))
    return sorted(arms[arm], key=lambda p: p["created_at"])[0]


def eligible(row, kind, day):
    """Respects spec options: trial_only (test arms never hit the grid), not_before / not_after (YYYY-MM-DD)."""
    sp = json.loads(row["spec"])
    if sp.get("trial_only") and kind != "trial":
        return False
    if sp.get("not_before") and day < sp["not_before"]:
        return False
    if sp.get("not_after") and day > sp["not_after"]:
        return False
    return True


def series_ok(c, sp, day):
    """Serialized posts ("series": {"id", "ep"}): one episode a day, in order. Episode n waits until n-1 is
    scheduled on an earlier day (or published)."""
    se = sp.get("series")
    if not se:
        return True
    for r in c.execute("select spec, scheduled_at, status from posts where status in ('scheduled','published')"):
        o = json.loads(r["spec"]).get("series")
        if o and o["id"] == se["id"] and (r["scheduled_at"] or "")[:10] == day:
            return False
    if se["ep"] == 1:
        return True
    for r in c.execute("select spec, scheduled_at, status from posts where status in ('scheduled','published')"):
        o = json.loads(r["spec"]).get("series")
        if o and o["id"] == se["id"] and o["ep"] == se["ep"] - 1:
            return r["status"] == "published" or (r["scheduled_at"] or "")[:10] < day
    return False


def _slot_times(day, slots):
    return [datetime.strptime(f"{day} {s}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ) for s in slots]


def plan(c, days=2, seed=None):
    """Fill empty regular (and, once eligible, trial) slots for the next `days` days."""
    rnd = random.Random(seed)
    stats = arm_stats(judged(c))
    followers = db.follower_count(c)
    trials_on = followers >= config.TRIAL_MIN_FOLLOWERS
    n_pub = c.execute("select count(*) n from posts where status='published' and kind='regular'").fetchone()["n"]
    planned = []
    today = datetime.now(TZ).date()
    if not trials_on:  # rebalance already-planned days to the 1-non-reel rule (keep the earliest)
        soon = (datetime.now(TZ) + timedelta(minutes=20)).isoformat()
        extra = {}
        for r in c.execute("select id, scheduled_at from posts where status='scheduled' and kind='regular' and scheduled_at > ? "
                           "and format not in ('typing_reel','thread_reel','notif_reel') order by scheduled_at", (soon,)).fetchall():
            c.execute("update posts set status='ready', scheduled_at=null where id=?", (r["id"],))
    # FOCUS_FORMATS: the current bet owns every regular slot while it has stock (the old queue waits as a fallback)
    focus = [f for f in config.FOCUS_FORMATS if f]
    has_focus = bool(focus) and c.execute(
        f"select count(*) n from posts where status in ('ready','scheduled') and format in ({','.join('?' * len(focus))})",
        focus).fetchone()["n"] >= 3
    has_tag = bool(config.FOCUS_TAG) and any(
        json.loads(r["spec"]).get(config.FOCUS_TAG)
        for r in c.execute("select spec from posts where status in ('ready','scheduled')"))
    if has_focus:
        soon = (datetime.now(TZ) + timedelta(minutes=20)).isoformat()
        c.execute(f"update posts set status='ready', scheduled_at=null where status='scheduled' and kind='regular' "
                  f"and scheduled_at > ? and format not in ({','.join('?' * len(focus))})", (soon, *focus))
    # drop regular slots that are no longer in the plan (wrong time or day), so a schedule change applies at once
    allowed = set(config.regular_slots(n_pub))
    # a boosted flagship waiting in stock jumps ahead of anything already scheduled that isn't boosted
    boost_waiting = any(json.loads(r["spec"]).get("boost") and json.loads(r["spec"]).get(config.FOCUS_TAG)
                        for r in c.execute("select spec from posts where status='ready'"))
    top_waiting = max([json.loads(r["spec"]).get("priority", 0) for r in c.execute("select spec from posts where status='ready'")
                       if json.loads(r["spec"]).get("boost") and json.loads(r["spec"]).get(config.FOCUS_TAG)] or [0])
    soon = datetime.now(TZ) + timedelta(minutes=20)
    for r in c.execute("select id, scheduled_at from posts where status='scheduled' and kind='regular'").fetchall():
        at = datetime.fromisoformat(r["scheduled_at"]).astimezone(TZ)
        if at > soon and (at.strftime("%H:%M") not in allowed or at.weekday() not in config.POST_WEEKDAYS
                          or (config.FOCUS_TAG and has_tag and not json.loads(c.execute(
                              "select spec from posts where id=?", (r["id"],)).fetchone()["spec"]).get(config.FOCUS_TAG))
                          or (boost_waiting and not json.loads(c.execute(
                              "select spec from posts where id=?", (r["id"],)).fetchone()["spec"]).get("boost"))
                          or json.loads(c.execute("select spec from posts where id=?", (r["id"],)).fetchone()["spec"]
                                        ).get("priority", 0) < top_waiting):
            c.execute("update posts set status='ready', scheduled_at=null where id=?", (r["id"],))
    for dd in range(days + 1):
        day = (today + timedelta(days=dd)).isoformat()
        taken = {r["scheduled_at"] for r in c.execute("select scheduled_at from posts where scheduled_at like ?", (f"{day}%",))}
        used_pairs = {r["pair"] for r in c.execute("select pair from posts where scheduled_at like ? and pair is not null", (f"{day}%",))}
        # cold start: Instagram shows a small account's carousels to almost no one (first 4 days: reels ~130 reach,
        # carousels 0), so until TRIAL_MIN_FOLLOWERS at most one non-reel per day keeps saves-format testing alive
        non_reels = c.execute("select count(*) n from posts where scheduled_at like ? and format not in ('typing_reel','thread_reel','notif_reel')",
                              (f"{day}%",)).fetchone()["n"]
        jobs = [("regular", t) for t in _slot_times(day, config.regular_slots(n_pub))]
        if (today + timedelta(days=dd)).weekday() not in config.POST_WEEKDAYS:
            jobs = []
        if trials_on:
            jobs += [("trial", t) for t in _slot_times(day, config.TRIAL_SLOTS[:config.TRIALS_PER_DAY])]
        for kind, t in jobs:
            if t <= datetime.now(TZ) + timedelta(minutes=20):
                continue
            iso = t.isoformat()
            if iso in taken:
                continue
            q = "select * from posts where status='ready' and scheduled_at is null"
            cands = [p for p in c.execute(q) if (kind == "regular" or p["format"] in REEL_FORMATS)
                     and not (p["pair"] and p["pair"] in used_pairs) and eligible(p, kind, day)]
            cands = [p for p in cands if series_ok(c, json.loads(p["spec"]), day)]
            if kind == "regular" and has_focus:
                cands = [p for p in cands if p["format"] in focus]
            if kind == "regular" and has_tag:
                cands = [p for p in cands if json.loads(p["spec"]).get(config.FOCUS_TAG)]
            series = sorted((p for p in cands if json.loads(p["spec"]).get("series")),
                            key=lambda p: json.loads(p["spec"])["series"]["ep"])
            if series and kind == "regular" and t.strftime("%H:%M") == config.SERIES_SLOT:
                cands = series[:1]  # the series owns the evening slot: same time every day, like a show
            else:
                cands = [p for p in cands if not json.loads(p["spec"]).get("series")]
            boosted = [p for p in cands if json.loads(p["spec"]).get("boost")]
            day_boosted = sum(1 for r in c.execute("select spec from posts where scheduled_at like ?", (f"{day}%",))
                              if json.loads(r["spec"]).get("boost"))
            if boosted and day_boosted < 2:  # "boost" = a new bet we want data on fast: up to 2 of the day's slots,
                top = max(json.loads(p["spec"]).get("priority", 0) for p in boosted)  # "priority": higher posts first
                cands = [p for p in boosted if json.loads(p["spec"]).get("priority", 0) == top]             # the rest stays with the bandit so there's always a comparison
            if kind == "regular" and not trials_on:  # carousels: 0 reach on all 12 posted pre-200 -> reels only
                cands = [p for p in cands if p["format"] in REEL_FORMATS]
            if not cands:
                continue
            p = pick(cands, stats, rnd, config.EXPLORE_SHARE)
            c.execute("update posts set scheduled_at=?, kind=?, status='scheduled' where id=?", (iso, kind, p["id"]))
            if p["pair"]:
                used_pairs.add(p["pair"])
            non_reels += p["format"] not in REEL_FORMATS
            planned.append((iso, kind, p["id"]))
    c.commit()
    return planned


def flag_winners(c):
    rows = [r for r in judged(c) if r["judged"]]
    recent = [r for r in rows if datetime.fromisoformat(r["published_at"]) > now() - timedelta(days=21)]
    if len(recent) < 4:
        return []
    med_s = statistics.median([r["score"] for r in recent])
    med_r = statistics.median([r["reach"] for r in recent])
    winners = [r["id"] for r in recent if (r["reach"] or 0) > 0 and (r["score"] or 0) > 0
               and (r["score"] >= 1.5 * med_s or r["reach"] >= 2 * med_r)]
    c.execute("update posts set winner=0 where winner=1 and id not in (%s)" % ",".join("?" * len(winners)) if winners
              else "update posts set winner=0 where winner=1", winners)
    for pid in winners:
        c.execute("update posts set winner=1 where id=?", (pid,))
    c.commit()
    return winners


def evaluate_tests(c):
    rows = {r["id"]: r for r in judged(c)}
    results = []
    for t in c.execute("select * from tests where status='running'"):
        arms = json.loads(t["arms"])
        got = [rows.get(a) for a in arms]
        if not all(g and g["judged"] for g in got):
            continue
        best = max(got, key=lambda g: g["score"])
        other = min(got, key=lambda g: g["score"])
        ratio = best["score"] / other["score"] if other["score"] else float("inf")
        res = (f"{best['id']} won on {t['variable']} ({best['score']} vs {other['score']}, x{ratio:.2f})" if ratio >= 1.3
               else f"inconclusive (x{ratio:.2f})")
        c.execute("update tests set status='done', result=? where id=?", (res, t["id"]))
        results.append((t["id"], res))
    c.commit()
    return results
