# learnings (newest first)

## week of 2026-12-06 (batch16)
- 2026-12-06: no result exists for any post-Dec-6 format. find_gauntlet, find_reel, story_split (incl. story_conflict), lore and pic reels are all n=0 published as of 16:45 CT; g1-01 is the first, tonight 19:40. So batch16 is weighted by the newest brief, not by evidence.
- 2026-12-06: the baseline to beat, reels in the last-21-post report: typing_reel n=8 (reach 111, skip 49%, views/reach 1.33), thread_reel n=3 (117, 49%, 1.24), notif_reel n=6 (94, 71%, 1.38). Shares 0 and saves 0 on all 21 posts; followers 0 (0 last week). Comments and likes per post weren't reaching report.json; fixed this week, so comments/reach can be compared from here on.
- 2026-12-06: best recent post is b5-01 (pov_open typing reel): reach 129, lowest skip at 36.9%. Worst watched is n4-07 (notif_reel): skip 90.5%. n=1 each, directional only.
- 2026-12-06: frame check of the queued gauntlets: frame 1 was a dimmed photo with "ROUND 1", and on dark photos the plush stayed camouflaged even in the reveal. Engine: new `dare` field opens on the bright, moving photo with one line; the camouflage fades as the spotlight lands; text names Vita when it's Vita; end card says "our free app". g1-01 keeps the old dark opening, so compare its skip rate with g1-02 onward (n=1 vs many: directional).
- 2026-12-06: batch16 = 7 gauntlets (4 Benny, 3 Vita) on 13 new photos plus three already in stock. They post after g1-03 and before the single-round f2 levels, because f2-01 to f2-03 reuse g1-01's exact hiding spots. Decide at n>=3 gauntlets: keep going if skip < 45% or views/reach > 1.5; otherwise test story_conflict, already in stock. Pivot check: 0 followers vs 500 by Dec 14, second week behind. The format change the pivot rule asks for is already under way (gauntlet).

## week of 2026-11-29 (batch03)
- 2026-11-29: 14 posts published in ~3.5 days, followers still 0. Reels (n=6) reached 108–149 (median ~118); every feed post judged so far (copy/notes/mail/number carousels, n=6) reached 0. At 0 followers, feed formats get no distribution (or carousel insights are broken; worth one manual check in the app). Decision: batch03 is 100% reels (20 typing, 6 thread). Non-reel backlog (~30) already covers the planner's 1-per-day cap.
- 2026-11-29: shares 0 and saves 0 on all 14 posts. Every score comes from likes alone, so arm means are noise. No arm has n≥3, so no conclusions about arms yet.
- 2026-11-29: skip rate across reels (n=6) ran 40.5–63.9%. The lowest two had a conflict or story opener (roommate apology 40.5%, thread reel 44.3%). The highest two were logistics or "send this to" openers (parents before break 63.9%, quiet during finals 61.7%). This is directional only, with n=1 per pattern. The opening and theme tests now run in regular slots to get real data.
- 2026-11-29: winners_to_remix is meaningless right now. The 21-day median score and reach are both 0, so the "≥2× median" rule flags almost everything (11 of 14). Remixed only the real top 3 (r07 roommate apology, b2t01 thread, r02 group trip). Needs a fix in planner.flag_winners (ignore 0-reach posts in the median).
- 2026-11-29: the 4 trial-only tests from batch02 (deletion, opening, theme, hook; 8 posts) can't run until 200 followers. batch03 moves opening and theme into regular slots and adds a format test (typing vs thread, same message).
- 2026-11-29: pivot check: 0 followers vs the 500-by-Dec-14 milestone. This is the first week behind, so the 2-week rule isn't triggered yet. We're acting early anyway: reel-only batch, more thread reels, new clusters (night, post-grad, low mood, feeling behind). If we're still under ~100 by Dec 6, add a new reel format family next week.

## open tests from batch01 (pre-registered)
- format-P1 / P2 / P3: the same situation as a typing reel vs a copy carousel. Hypothesis: carousels win on saves and follows, reels win on reach. Decide at 48h with ≥500 reach each.
- hook pattern: `text_to_send_when` vs `how_to` across the batch (bandit arms). Hypothesis: "the text to send when…" earns more sends because it names the recipient.
- deletion moment: every typing reel types a bad first draft and deletes it. Once trials are on, test reels without the deletion to see if the hesitation actually holds people (skip rate).

## platform facts (Nov 2026)
- Trial reels need a public professional account with ~200 followers. API: trial_params with graduation_strategy MANUAL or SS_PERFORMANCE (we use SS_PERFORMANCE).
- reels_skip_rate (share of viewers who skip in the first 3s) is available in the API and is our hook metric.
- Hashtags are capped at 5 per post; we use 3.
- Original content only: aggregator-style accounts lose recommendations (April 2026).

## 2026-11-30
- reels (n=5 judged) reach 108-149 each, carousels ~0, 0 shares/saves/follows across 16 posts. Followers 0.
- 3-second skip rate on reels is 38-62% (r08 61.7%, r02 50.4%, b2t01 44.3%, r07 40.5%, r04 38.2%). Cause: 1.6s static hook hold before typing.
- INTERVENTION (render v3): typing now starts at 0.15s for every unpublished reel. Compare skip rate of reels published after Dec 1 vs the 48.6% mean above (n>=5 before concluding).

## 2026-12-02 (overhaul after week 1: 0 followers, 0 shares on ~20 posts)
- research: reels are ranked by watch time, then sends per reach (DM shares ~3-5x likes for non-followers), then likes per reach. 7-15s reels reach best.
- INTERVENTION render v4: reels re-timed to ~6-15s (median 8.6s, was 13-28s), hook text ~25% bigger, shorter end hold for loops.
- NEW FORMAT notif_reel (lock-screen notifications story, 6-10s) + batch04: 14 sends-first posts, boosted to 2 of 3 daily slots. Compare shares/reach and skip vs typing reels after n>=5 each.

## 2026-12-03
- every reel, all formats and hooks, lands at 103-118 reach (n=11); notif_reel n=2 at 107 each, skip 55-61%. No shares, saves, likes or follows yet. Profile status: no reach limits.
- read: we're inside Instagram's fixed first test pool (~100 viewers) and nothing has outperformed in it yet. The bandit can't separate arms on this data.
- DECISION: 5 reels a day (more test pools = more shots), every caption opens with a one-tap comment question.

## 2026-12-04
- notif_reel loses on watch: 3-second skip 54-90% (avg ~71%, n=6) vs thread_reel ~49% (n=3) and typing_reel ~52% (n=6). Reach is the same ~105 test pool for all. Boost moved from the 11 queued notif reels to 4 thread reels.
- thread_reel b3t02 is the best post so far: 138 reach, 40.6% skip. The story opening (a real thread with a reply coming) holds people better than a lock screen.
- carousels/notes/dont_send: 0 reach on every one posted pre-200 (n=12). Planner now posts reels only until 200 followers.
- still 0 shares, 0 follows after ~30 posts. The bottleneck is the first 3 seconds; next batch must open mid-story, not on a hook card.
- frame check (b3t02 vs n4-07): the first frame was mostly empty, with small chat text and a title-card hook ("as told by my lock screen") that names a format, not a situation. Renderer v5: chat text 44->54px, bubbles 80% wide, their message lands at 0.5s when a reel opens on it.
- batch05 (25 typing reels, 7-12s): hooks are "pov: <the exact moment>", frame 1 shows the message that starts it, every caption carries the text to copy. Tests: b5_open (their message first vs my half-typed message, 6 vs 2+) and b5_payoff (reply after send vs none). 6 boosted.
- 2026-12-04 new bet, "the group chat" (series gc1, 13 episodes, one a day at 18:00 from Dec 5): one friend group, one story (dev goes quiet, the trip, jordan transfers), each episode teaches one exact text and ends on a cliffhanger. Why: a template account gives no reason to follow; a story does. Measure follows per reach and returning viewers vs the standalone reels.

## 2026-12-05
- Rodrigo scrapped the content style (0 shares, 0 follows after ~30 reels). New single bet: story_split (text story on top, original procedural physics loop below, 13-22s, twist ending). 20 stories in batch07/08; the planner gives them every regular slot (FOCUS_FORMATS). Old queue and the gc1 series wait as fallback. Judge on skip rate + views/reach vs the ~105-reach, ~55%-skip baseline.
- 2026-12-05 story_split v2: bottom loop alternates two styles by seed (growing ball / "escape the ring": every ball that escapes spawns two, with a live counter, first escape ~3s), a "wait for the last text" tag while the story runs, and a "what would you reply?" prompt over the last 1.8s (comments). Test later: style "grow" vs "escape" on skip rate (seed parity splits them ~50/50).
- 2026-12-05 pivot to quality: 5 posts a week (Sun-Thu 19:40), only "flagship" stories built to a checklist (planted clue that pays off on rewatch, impossible-sounding hook, twist that recontextualizes the start, an obvious person to send it to). 6 flagships in batch10. Old stories wait unposted.
- 2026-12-05 night: Rodrigo: still not exciting enough. Research: the text-story videos that break out run on escalating conflict (prank-the-dad, parents' unhinged replies) and absurd turns. Added story_conflict (4: $8,900 birdhouse, the neighbor's car, landlord is your uncle, pigeon-racing dad) and a new lore_reel format (kinetic-caption mini-documentaries: the mars rocket / Bemellou, the 10-year pizza fund). All 6 boosted ahead of the planted-clue flagships. First Bemellou mention (l1-01). Compare conflict vs planted-clue vs lore on skip rate and shares once each has n >= 3.
- 2026-12-06 Rodrigo: lore reels need pictures, more ridiculous, tied to the brand. Built pic_reel (real NASA photos + Benny/Vita plush stickers + meme captions + red circles). p1-01 (the egg nasa cropped out of the bootprint photo) posts tonight 19:40, p1-02 (the face on mars sent a heart) Monday. Text-only lore reels pulled.
- 2026-12-06 Rodrigo: the pic reels were cheesy and goofy. Pulled them. New "doc" style for pic_reel: deadpan archival documentary (graded NASA photos, film grain, catalogue labels, one quiet subtitle per beat, the plush composited into the photo as if it were always there, no pops or booms, a black "bemellou / the first step." card at the end). The joke is that it's played completely straight. d1-01 posts tonight.
- 2026-12-06 afternoon: Rodrigo called the doc style mid too. Pulled it. New lead format find_reel ("find benny", hidden-object challenge on NASA photos, countdown, dive-zoom reveal, comment prompt); 5 levels queued as a nightly series from tonight. This is the first format where the brand IS the game. Judge on watch-through + comments/reach vs every story format.
- 2026-12-06: Rodrigo: still mid, put in real work. Built find_gauntlet: 3 escalating rounds per video, spotlight reveals, original synthesized track that tightens with the clock, score prompt "0, 1, 2 or 3". Three gauntlets (g1-01 Benny: rover/pillars/deep field; g1-02 Vita: launch/earth/webb cliffs; g1-03 Benny: moon/saturn/deep field) post Sun-Tue ahead of the single-round levels.
- 2026-12-07: g1-01 (first find_gauntlet) after ~16h: reach 103, views 126, 1 like, 0 comments/shares, 46% 3s-skip (vs ~55% average before; b5-01 typing reel got 37%). Reach is pinned at 100-130 for every post since launch (n≈35) regardless of format: the account isn't escaping Instagram's first test pool. Content changes move skip rate a little but not reach. Shortened round-1 intro to 0.35s with a brighter photo.
- 2026-12-12: 5 gauntlets posted (g1-01..g2-02): reach 55-114, 0 comments, 0 shares, 0 follows; 3s-skip 38-49% (avg ~45% vs ~55% before). Still capped at the first test pool. Rodrigo picked "post 3 a day again" (and "just change the videos"); declined collab with @bemellou and a profile rename. Now 3 slots a day, every day. Added 4 gauntlets with opening dares (g3-01..04).
- 2026-12-12 afternoon: g3-01, the first gauntlet opening on a dare ("bet you miss round 3") over the bright moving photo: 34% 3s-skip vs ~45% for gauntlets without one (n=1 vs 5, early). Added dares to every queued gauntlet and re-rendered them.

## 2026-12-13 (weekly)
- 14-day window, n=9 judged-ish posts (8 find_gauntlet, 1 story_conflict): reach 55-120 (median 108), still pinned to the first ~100-viewer test pool. 0 comments, 0 shares, 0 saves, 0 follows on every one; 4 likes total. Followers: 0 (same as last week).
- skip rate beats the old ~55% baseline: gauntlets avg 44.9% (n=8, range 38-60), views/reach 1.16. The best single post is the story_conflict c1-01 ($8,900 birdhouse): 36.7% skip, 1.48 views/reach (most rewatches of anything we've posted), 1 like. n=1, so c1-02..04 (queued for the 19:40 slot Dec 13-15) decide whether conflict stories really hold better.
- opening dare: no measurable effect yet. With dare 45.7% avg skip (g3-01..03, n=3; one outlier at 60%) vs without 44.7% (n=5). Medians 38.9% vs 46.2%. Keep dares, but they are not the fix.
- Benny vs Vita: Benny gauntlets 41.7% avg skip (n=5) vs Vita 50.6% (n=3), views/reach 1.19 vs 1.12. Benny only in batch18. Bright, busy openers (earth, mars face, bootprint) skip least (37.8-38.9%); the dark saturn opener skipped worst (60.4%).
- the real problem is not holding attention, it's that nobody acts: zero comments on 8 games that ask for a score. "0, 1, 2 or 3" may be too low-stakes to type. DECISION batch18: 12 Benny gauntlets on bright openers + 7 new photos, 3 conflict stories, and a new game, count_reel ("how many bennys?": 5-7 hidden at once, a number to comment before the reveal, Vita decoys that "don't count" to start arguments). Judge count_reel on comments/reach vs gauntlets once n>=3.
