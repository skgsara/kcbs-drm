# Gap-only blind listen: scoring sheet for the owner (2026-12-05)

The last two listens did not ask the question that decides whether the music estimator is retired (Mythos, point 3 of
`docs/consult/mythos-keying-reply-2026-12-05.md`). This listen asks it and nothing else: **on real programme
music, with the real receiver pattern of "clear bits received, no key", and with everything outside the stretches
identical, which stand-in do you prefer for the stretch?** The estimator is off by default whatever you hear.
About 12 minutes.

**The situation being imitated.** The receiver has the clear bits of a stretch of music but not the key for it, so
it cannot decode that stretch. It has to play *something* for the 1.2 to 2.4 s (one or two groups) until the music
is keyed again. The real receiver patterns for where this happens, taken from the DEV captures (none of the
December 4 captures offered a window as dense as the DEV ones), have been laid over real programme music (real music with a known true decode, not
synthetic noise). The estimator was fitted on other music, but not all of this is held out from it: Excerpt 1 is not
(see the limits at the end). Everything outside those stretches is the exact decode.

## What you have

**Four excerpts, five clips each, 24.0 s each**, opaque names, all the same length and format. Within an excerpt
the five clips are the same music and are **identical, sample for sample, everywhere except inside the listed
stretches**. So listen **at the listed times** (start a couple of seconds early, for the way in and out); there is
nothing to hear anywhere else.

| | clips | the five clips differ only here (seconds from the start of the clip) |
|---|---|---|
| **Excerpt 1** | `E1-n4b`, `E1-ujs`, `E1-vpb`, `E1-vs7`, `E1-zx3` | 3.6 to 4.8 s, 6.0 to 8.4 s, 9.6 to 10.8 s, 12.0 to 13.2 s, 14.4 to 15.6 s, 20.4 to 21.6 s (8.4 s of 24.0 s) |
| **Excerpt 2** | `E2-2hz`, `E2-836`, `E2-gcn`, `E2-ute`, `E2-xuw` | 2.4 to 3.6 s, 6.0 to 7.2 s, 9.6 to 10.8 s, 12.0 to 13.2 s, 16.8 to 18.0 s, 20.4 to 21.6 s (7.2 s of 24.0 s) |
| **Excerpt 3** | `E3-32s`, `E3-6kn`, `E3-78s`, `E3-7hy`, `E3-wjj` | 3.6 to 4.8 s, 12.0 to 13.2 s, 15.6 to 16.8 s, 18.0 to 19.2 s, 20.4 to 21.6 s (6.0 s of 24.0 s) |
| **Excerpt 4** | `E4-dc5`, `E4-tx5`, `E4-udc`, `E4-ufk`, `E4-unj` | 2.4 to 3.6 s, 6.0 to 7.2 s, 16.8 to 18.0 s, 19.2 to 21.6 s (6.0 s of 24.0 s) |

In each excerpt the five clips are: **the true music** (exact, hidden), **a lightly damaged copy of it**, **two
candidate stand-ins** for the stretch (what a receiver could play when it cannot decode it; I am not saying which
is which), and **one deliberately broken** clip. Names carry no information. I am not telling you the order.

## Your task

For **each excerpt separately** (compare only within the same excerpt):

1. **Rank all five, best to worst**, for how you would rather hear it, e.g. `E1-xxx > E1-yyy > E1-zzz > ...`
   (write the real names).
2. **Mark any pair you genuinely cannot tell apart with `≈`** (e.g. `E1-xxx ≈ E1-yyy`). A tie is a result, not a
   failure. Say so whenever it is true.
3. One line on **where the first clearly bad step is**: the first clip that sounds obviously wrong, not just subtly.
4. If you want, one line in your own words on **what you hear in the stretch** of the clips you rank lowest of the
   non-broken ones. It helps to read the ranking.

Same headphones and same volume for all twenty clips; do not normalise. Do not compare outside the listed times.

**Volume.** One clip per excerpt contains a loud, harsh broadband noise burst inside its stretch (I am not saying
which). Start with the volume low, set it on the first two seconds of any clip (they are the same exact music in all
of them and come before any stretch), and do not raise it afterwards.

What to send back:

```
E1: ...  >  ...  ≈  ...  >  ...  >  ...
    first clearly bad step: ...
E2: ...  >  ...  ≈  ...  >  ...  >  ...
    first clearly bad step: ...
E3: ...  >  ...  ≈  ...  >  ...  >  ...
    first clearly bad step: ...
E4: ...  >  ...  ≈  ...  >  ...  >  ...
    first clearly bad step: ...
```

Then open `mapping_SPOILER.json` **after** the rankings are written down, or send the rankings and have them opened
and interpreted.

## What it checks (so you know why, not which)

- **Floor sanity.** One clip per excerpt is deliberately broken. It must land last. If it does not, that excerpt
  was too coarse to trust.
- **Reference sanity.** At most one clip may be ranked strictly above the exact clip (clips you tie with it are not
  above it; a tie for first counts as first). If two or more clips sit above it, the listen cannot separate the true
  music from a damaged stand-in on that excerpt.
- **Fine end.** The lightly damaged clip is close to the true one. If you cannot separate them, the listen is
  coarse at the top end (as in the last one). That is information, not an error.
- **The decision.** The two stand-ins are the real question. If you prefer one clearly, say so; if you cannot
  separate them, say so. By the M1 rule, a tie means the shipped policy is not worse.

No numbers are shown on purpose; they would bias you. Rank by ear alone.

## After you open the spoiler: the validity check

Apply it to each excerpt, or run `gaponly_listen.py score` on your rankings and it does it for you:

- the deliberately broken clip must be ranked **last, strictly** (not tied with anything), **and**
- the exact reference must have **at most one clip ranked strictly above it** (clips tied with it are not above it;
  a tie for first counts as first). For example `CONCEAL ≈ NEAR > REF` fails: two clips sit above the reference.

If either fails, **you may discard that excerpt** (`score` leaves it out of the decision). If fewer than three of
the four excerpts pass, **you may discard the whole listen** and treat the question as not yet answered.

## Limits, stated before you listen

One listener, four excerpts. The stretches are short (1.2 or 2.4 s) because that is what real received-but-unkeyed
runs are, and these four windows are the densest ones the real patterns offer (25 to 35 % of the clip), so this is a
stress test of the stand-in, not a typical night. The context around the stretches is the exact decode, which is the
most revealing background for a stand-in, not the most typical one. The loud blip that a real decoder makes right
after a concealed stretch has been removed from every clip so that only the stand-in itself differs. The exact
context and the removed transient both favour concealment.

**Not all of it is held out from the estimator.** It was fitted on other music, but it was scored and its model was
selected on one fixed 12 s passage of the Nov 27 programme, and **Excerpt 1 contains that passage** (6.4 s of
Excerpt 1's 8.4 s of stretches lie inside it). Excerpt 3 is the same song as that passage, from a CD recording
(other seconds); Excerpts 2 and 4 do not overlap it. The decision rule treats Excerpt 1 accordingly (see
`GAPONLY-PLAN.md`, section 8).

**What a negative result covers.** Only Excerpt 1 is broadcast material (and it is the one that is not held out);
Excerpts 2 to 4 are CD recordings re-encoded with the same codec. With the exact context and the cut recovery
transient, a result of "retire the estimator" means retired under these conditions, not under the deployed
role-0-only context; the transient-inclusive role-0-only follow-up stays required before any restore (see
`GAPONLY-PLAN.md`, section 8).

**Familiarity.** Excerpt 1 is from the Nov 27 programme you heard in the last listen (different clips; its last
6.4 s cover seconds you also heard there). Excerpt 2 was heard in earlier listens (different seconds). Nothing here
tests keying or coverage.
