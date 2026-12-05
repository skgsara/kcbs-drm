# Consult memo · what to do after the December 4 reference labels (2026-12-05)

Reviewer memo, development context; it decides and registers nothing.
Read: `examples/dec05/reflabel/PLAN.md` and `results/`, `examples/dec03/README.md` §1–2 and §7–9,
`docs/iq-only-roadmap.md` (December 3–4 sections, layer table, gates A1/A2, revised roadmap),
`examples/nov30/identifiability/results.md`, `examples/dec03/fcb/fcb_probe.py`,
`examples/dec05/reflabel/summarise.py`, and the headers of `scripts/group_text_keys.py` and `scripts/keyed_listen.py`.
Hygiene: nothing under `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/` was opened, listed, hashed or searched; no recursive search ran from the repository root.

## Ranked recommendation

| rank | line | why | first cost |
|---|---|---|---|
| 1 | **C · coverage** (two-receiver union, then soft combining, then partial groups) | The listener is silent or concealed for 67–78% of the time; nothing in A/B touches that | 2–4 days |
| 2 | **B · parameter-conditioned post-processor**, measured with content controls | The damage is a wrong innovation under a right envelope, pitch and gain: the regime where resynthesis helps | about 1 week |
| 3 | **Reference-assisted FCB labels** (clean stream, development only) | Bounds E, gives B an honest real-broadcast ladder, and tests whether the 0.70 → ceiling gap is FCB on air | 2–3 days |
| 4 | **D · music: labels yes, solver no** | Transform frames are most of the airtime, but no solver evidence supports investment yet | 3–4 days for labels |
| 5 | **A · one bounded FCB probe**, then stop | Low prior and a small cap on the gain | 1–2 days |
| 6 | **E · AM as live side information** | Rarely the same programme, lag of either sign, nothing to gain on LSF | after item 3 only |

## A. IQ-only evidence for hidden FCB bits: probably none worth more than one probe

**Why the next exact frame says little.** Frame roles cycle 0–3, so each exact role-0 frame follows a role-3 frame.
Its closed-loop lag and gains were chosen against the encoder's *target*, which the receiver does not have.
The only stand-in for the target is the synthesis itself, x̂ = gp·y_T + gc·z.
That contains gp·y_T by construction, so the transmitted lag T looks optimal under *every* hypothesis for the past excitation.
The test is self-confirming, and what discriminates is only a second-order residual (whether another lag would have scored higher), buried in coding noise of about the innovation's own size.

**Why the channel is thin in any case.**
- In voiced frames the adaptive codebook carries role-3's excitation forward, but there the innovation is the small part of it.
- In unvoiced frames the innovation dominates, but the next frame's pitch gain is low, so little is carried.
- `fcb_probe.py` already tested first-order alignment of pulses with the adaptive excitation, with the exact past, summed over the role's frames: the true byte's median rank was about half.
- A2's `prior`, `diag` and `params` scores cover first-order index statistics, so an encoder-canonicality census of the pulse index fields would mostly repeat them. I expect a null and would not run it before checking params' field priors on those fields.

**The budget is not absurd, which is why one probe is defensible.** A key byte is constant over the role's 15 frames, so 8 bits need only about 0.5 bit of evidence per frame.

**The cap is low.** On the synthetic ladder, exact role-3 j6–j9 is worth +0.024 eSTOI, roles 2–3 all exact +0.087, all three roles +0.187. A perfect solver for the bytes the next exact frame can see buys 0.02.

**Experiment A1 (1–2 days, synthetic, L0 oracle: everything else exact).**
For role-3 key bytes j6–j9, rank the 256 candidates by a joint score over the 15 following role-0 frames:
- lag optimality of the transmitted sf0 lag in the closed-loop window, using x̂ as target;
- pitch-gain consistency: the decoded gp against the least-squares gp of x̂ on y_T, with the self-term removed;
- zero-input-response continuity across the frame boundary in the weighted domain.

*Kill:* true byte's median rank above 32 of 256 at L0. A method that fails with every other byte exact has no live version. If it passes, repeat with role 2 concealed before any further work.
Joint search over subframes 2–3 is only worth building if this passes; it multiplies candidates without adding an evidence type.

## B. Learned post-processor: worth building, with the measurement designed first

**What to build.** Not a waveform-to-waveform enhancer. Condition on what the receiver knows exactly or nearly so: LSFs (97.8% of labelled roles), pitch contour, gain indices, the exact role-0 frames every 80 ms, and the v3 render as a secondary input.
Pin the spectral envelope to the decoded LSFs and let the model regenerate the excitation only. A model that cannot move formants has little room to change phonemes.

**Expected gain (speculation).** eSTOI 0.70 → 0.75–0.80; I would be surprised by more than 0.82.
The listening gain should be larger than the eSTOI gain: `examples/dec03/README.md` §2 shows eSTOI barely sees pitch errors, and it will under-report removed roughness as well.

**Risks.**
- *Hallucination:* plausible speech that is not what was said. The envelope pin limits it; it does not remove it.
- *Domain shift:* the synthetic set is one LibriVox reader. The broadcast has processed announcers, music beds and 27% INACTIVE words. Train on many Korean speakers with broadcast-style processing, and on real v3 key-error patterns (1–3 bit slips), not only neighbour-filled FCB.
- *Self-deception:* tuning on the 29 windows. They are 15 separate stretches from one receiver and one half hour.

**Honest measurement on December 4.** Freeze the model before it sees any December 4 audio. Report, on the same windows:
1. eSTOI against the stream, with a block bootstrap over the 15 stretches;
2. Korean ASR character error rate of each render against the ASR of the reference, counting substitutions and insertions separately (the hallucination measure);
3. the post-processor applied to the shuffled-key render: it must stay near 0.30. A large rise means the model is inventing speech;
4. the post-processor applied to the codec-ceiling render: it must not fall;
5. the time-shifted control;
6. a blind A/B by Korean listeners on at least 20 excerpts, v3 against v3 + post.

*Kill:* gain under +0.03 eSTOI with no listening preference, or check 2 or 3 failing.

## C. Coverage is the largest share of the realtime experience

A listener with complete groups 22% of the time hears nothing for most of an hour. Raising eSTOI from 0.70 to 0.80 on that 22% is a smaller change than doubling the 22%.

**Partial groups are worth less than they look.** From `merge-2200.json`, units outside complete groups are a minority:

| transport | units | in complete groups | orphan units |
|---|---|---|---|
| jl1edu 22:00:59 | 920 | 747 | 173 (19%) |
| edo 22:07:57 | 1,313 | 1,023 | 290 (22%) |
| merged, five inputs | 2,540 | 2,028 | 512 (20%) |

Independent unit losses at these rates would leave far more orphans, so the fades are bursty. Keying every orphan unit would add at most about 25% more audio time, against +51% already measured for the two-receiver union.
A partial group also has two tails instead of three, so the text solver sees a two-time pad. Its margin will fall, and the role-0 EVS audit has 5–10 frames instead of 15. (I assume one data unit carries 20 frames; I did not verify it.)

**Order of work.**
1. Make the data-unit union the default realtime path (measured: 22% → 33%).
2. Soft combining across receivers before decoding. Unmeasured; it can recover units that neither receiver decodes alone, which the union cannot. *Experiment:* December 4, both receivers, count CRC-passing units after combining. *Kill:* under +10% units over the union.
3. Partial-group keying on sealed-style DEV with known keys. *Kill:* under 80% acceptance at zero adjudicated errors for two-unit groups.
4. A receiver nearer the transmitter, or a directional antenna. Daytime reception from Japan is nil, and no decoding work changes that.

## D. Music: build labels, defer the solver

TCX20 and HQ are 35% and 27% of broadcast frames against 35% for the ACELP families, so by airtime music is the larger problem.
The evidence still says defer the solver: A1 found near misses worse than concealment, the HQ envelope beam reached 25.1% exact on synthetic music, and A3.1-T is safe only on roles with at least 4 gated TCX20 frames, on syn-dev role 1.
What changed is that reference labels now work. The November 27 FM/CD precedent recovered seven full TCX masks, so extending `reflabel.py` to transform roles should give real-broadcast truth for music.
That is the right marginal investment: without it, any music solver is tuned on synthetic sets that the real broadcast has already shown to be easier.

## E. The AM simulcast as live side information

- **LSF:** probably feasible from AM. The clean-stream label scores beat the runner-up by hundreds of nats, so a band-limited, noisy reference has slack. But v3 is already right 97.8% of the time, and label LSF keys moved eSTOI from 0.699 to 0.701. Nothing to gain.
- **Pitch and gains:** feasible, mostly solved already.
- **FCB:** needs a reference that is waveform-coherent with the encoder input in the weighted domain. Envelope-detected AM through selective fading and a separate audio chain is very unlikely to be. The one direct AM test (3/15 and 1/15 unique firsts with four candidates) fits that.
- **Availability:** on December 4 the AM ran 121 s *behind* the DRM, on December 3 it was 260 s ahead, and for most tested time it carried another programme. Real-time use exists only when AM leads.
- **Naming:** if both signals sit in one capture it is receive-only and RF-only, but it is not "IQ only" in the sense the project has used. Report it as a separate "two-signal" mode.

**Do item 3 of the ranking first.** If the clean KCBS-3 stream cannot identify FCB key bytes by analysis-by-synthesis (sub-sample alignment and a channel equaliser fitted on exact role-0 frames), AM cannot, and E closes. *Kill:* true byte's median rank above 16 of 256 on pseudo-hidden role-0 bytes.
If it works, it yields an exact render of the real broadcast for development: the real-data top rung of the ladder.

## F. Challenges to the labelling method and its controls

1. **The "checked" tier conditions on validation outcomes** and was added after one error. It removes 2 of 887 labels, so it changes nothing; keep the standard tier as the headline (1 wrong of 886).
   A threshold on `gfit`, frozen from the shifted-reference distribution, would do the same job without that circularity, since `gfit` uses only keys known live.
2. **One shifted null** (+3 groups, 0 accepted). Add several shifts of both signs; 0 of 887 alone bounds the rate near 0.3%.
3. **The seven disagreements are adjudicated largely by the label's own score.** The withheld inversion rate favours the label in 4 of 7 and ties in 3. "Look like v3 errors" is fair; "are v3 errors" is not yet shown.
4. **v3's gate is decorative.** It covers 99.7% of roles and passed 6 of the 7 disagreements at confidence 0.91–0.999. With the December 4 null result (77–83% accepted with the truth deleted), stop reporting it as a safeguard.
5. **97.8% is one receiver file, 315 roles, 291 of them with all 15 ACELP frames.** Labels exist for 807 unique roles; run the comparison on both receivers. Complete, aligned, labellable groups are the good-reception speech, as the plan itself says.
6. **The 29 windows overlap** (hop 2.4 s, window 4.8 s) and form 15 separate stretches. Quote intervals from a block bootstrap. On all 36 windows v3 scores 0.675, not 0.699.
7. **0.70 against 0.92 overstates the gap.** The ceiling scores a re-encode of the stream against the stream, so its encoder input *is* the reference. The broadcast's encoder input came through another chain; the 64 Hz median LSF error on exact words is a sign of that. The real chain's ceiling against this reference is lower than 0.92 by an unknown amount. The synthetic 0.890 has the same favourable geometry.
   The reference-assisted exact render of item 3 would measure the real ceiling directly. Until then, "v3 closes at least half of the gap" is the supported statement.
8. **The label-LSF render tests LSF only**, on windows where every group is labelled, which is where v3 is also right. It shows LSF is not the limiter there; it does not show it for hard groups.

## Where I disagree with the project

- The roadmap treats quality (A3) as the main line and coverage (B, E) as multipliers. For a realtime listener the order is the reverse.
- More FCB identification work is not justified by the evidence. One probe, then close it.
- Music should not wait for a solver idea. It should get real-broadcast truth now, because labels are the cheap part.
