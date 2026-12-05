# Per-frame scheduling: design note (development, integration only)

**What this is.** It joins the existing receiver pieces into one path. Each 20 ms slot gets one
treatment, chosen from the slot's role, its clear mode byte and the evidence available. It builds on:
- `scripts/keyed_listen.py` (exact role 0, role-1 fill), reused unchanged;
- the frozen v3 hidden-role listener (`examples/dec03/live-v2/hidden_listen_v2.py` with
  `model-v3-signed-nostatic.pkl`, [protocol](../../dec03/live-v3/protocol.md)). It is run unchanged as
  a subprocess for its solver outputs, and its word builder `syn_listen.stream` is reused unchanged.
  Its group splice is re-implemented per slot in `scheduler.py`. Tests and stream hashes show the
  re-implementation equal to the original;
- the decoder's concealment of everything else.

**What it is not.** It is not an evaluation. Nothing here is registered or frozen, and nothing is
scored against held-out data. No figure in this note is new evidence about any listener. Every number
is quoted from the linked results, except the shares of 'other' words, which were counted from this
step's decision logs ([results.md](results.md)).

Code: [`frame_policy.py`](frame_policy.py) (pure policy), [`scheduler.py`](scheduler.py) (assembly),
[`../../../scripts/scheduled_listen.py`](../../../scripts/scheduled_listen.py) (entry point).

## Treatments

| treatment | what the decoder gets |
|---|---|
| **exact** | the word with every masked byte decrypted (role 0 of a keyed group: `ks[0..10]` cover its eleven masked bytes) |
| **solved** | a hidden role-2/3 ACELP word: j0, j1 from the gate-accepted LSF key, j2 from the pitch solver, gain bits from the gain solver, the other masked bytes from a template word, as frozen in `syn_listen.stream`: role 2 starts from the role-1 fill word before it (itself partly copied), role 3 from the role-0 word after it, except at slot 59, which starts from itself and so keeps its own ciphertext in those bytes (frozen behaviour, kept for bit-exactness) |
| **fill** | role-1 ACELP word: j0–j4 exact (`ks[11..15]`), j5–j10 copied from the role-0 word before it; with role 1's solved gain bits where the solvers ran and a gate is on |
| **conceal** | an erased G.192 frame; the EVS decoder conceals it |

## Mode classes (clear mode byte, 13.2 kb/s; top five bits index the coder mode table)

| class | bytes | share of broadcast frames ([A1 census](../../nov30/byte-sensitivity/results.md)) |
|---|---|---|
| ACELP | 0x50–0x9f except 0x70–0x77 (SWB GEN/VOI TBE, TRA, AUD, BWE) | about 29% (GEN TBE 16.1, VOI TBE 9.1, TRA 3.1, AUD 0.5) |
| inactive | 0x70–0x77 (SWB INA, GSC-coded ACELP) | 9.9% |
| TCX20 | MDCT modes with bit 2 set (on KCBS mostly 0xfc–0xff) | 34.7% |
| HQ | MDCT modes with bit 2 clear (on KCBS mostly 0xf8–0xfb) | 26.5% |
| other | anything else; on DEV 12:46, WB ACELP modes 0x28–0x4f | all roles, share of received slots: about 0.2% on DEV, but 7.9% and 9.7% on s2 Edogawa 22:00 and s2 JL1EDU (this step's logs) |

ACELP and inactive together are exactly `keyed_listen.is_acelp` (0x50 ≤ mode < 0xa0). A unit test
checks this over all 256 bytes, so the scheduler treats them as the existing listeners do.

## Policy table

Evidence names: *keyed*, the group's `ks[0..15]` passed the frozen acceptance rule; *live*, the group
is keyed and complete, so the hidden-role solvers ran; *solved*, the LSF search returned a key for the
(group, role); *gate*, the chosen accept rule passed. A slot that was not received, or that belongs to
an unkeyed group, is concealed in every row.

| role | mode class | evidence | treatment | measured reason |
|---|---|---|---|---|
| 0 | any | keyed | **exact** | The key bytes cover every masked byte of role 0 ([roadmap](../../../docs/iq-only-roadmap.md#where-each-layer-stands): "exact wherever `ks[0..15]` is known"). |
| 1 | ACELP, inactive | keyed, role-0 donor received | **fill** | A1 steady state, speech eSTOI: role 1 filled from a neighbour with roles 2–3 concealed, 0.490, against 0.317 for concealing roles 1–3 ([A1](../../nov30/byte-sensitivity/results.md)). Role 1's j0–j4 are exact, and ACELP families hinge on j ≤ 2. |
| 1 | ACELP, inactive | as above, live, gain key solved, gate ≠ none | **fill** + gain bits | v3's frozen assembly. vb05 `base` → `base_g`: 0.470 → 0.489 eSTOI; hyun02 0.472 → 0.486 ([v3 protocol](../../dec03/live-v3/protocol.md)). Gain bits are 0.97 right per bit. |
| 1 | TCX20 | keyed | **conceal** | A1 impulse map: TCX20 needs its first ten bytes exact, and a near miss costs about twice concealment (bytes 0–7 exact: 28 EERF against 15 for concealment). Role 1 knows only j0–j4. Broadcast TCX20 commits are exploratory (E1 verdict FAIL_M4_PASS_M7, [addenda](../../dec01/a3t-v2-e1/addenda.md)). |
| 1 | HQ | keyed | **conceal** | A1: HQ needs bytes 1–5 exact (j5 is "must"), and role 1 knows j0–j4. Role-1 H3, envelope-guided concealment, gave −0.02 dB whole-stream and was closed unregistered ([H3](../../dec03/h3/README.md)). It is not wired in. |
| 1 | other | keyed | **conceal** | No measurement. These are WB modes, and the solvers and listeners handle SWB words only ([v3 protocol](../../dec03/live-v3/protocol.md), the ps20 note). |
| 2, 3 | ACELP, inactive | live, solved, gate passes | **solved** | v3 on held-out vb05: `solver_p_g` 0.716 against `base` 0.470 (v1's gate: 0.652). Nov 28, descriptive: 0.617 / 0.567 against 0.411 / 0.411 ([v3 protocol](../../dec03/live-v3/protocol.md)). |
| 2, 3 | ACELP, inactive | live, solved, gate fails | **conceal** | A wrongly keyed role costs more than concealment: `shuffled_all_p_g`, every role with another group's keys, scores 0.334 against `base` 0.470 (vb05). Among v3's rejected roles only 17% were right (vb05) and 29% (DEV). |
| 2, 3 | ACELP, inactive | not live, or unsolved | **conceal** | Filling hidden roles from neighbours, with no keys, is worse than concealing them. On Nov 28: 0.330 / 0.344 (role 2 filled) and 0.317 / 0.338 (roles 2–3), against 0.411 / 0.411 ([dec02](../../dec02/README.md), `fill_variants.py`). A1 steady state: everything random, 0.344. |
| 2, 3 | ACELP, inactive | gate = none | **conceal** | keyed_listen.py behaviour (keyed only). |
| 2, 3 | TCX20 | any | **conceal** | As for role 1, with nothing known: no TCX20 hidden byte is recovered on broadcast (E1 exploratory). |
| 2, 3 | HQ | any | **conceal** | No HQ hidden byte is recovered. The role-2/3 envelope beam was not built, and exact envelopes would close only about 3–5% of the music gap ([H3](../../dec03/h3/README.md)). A1 rates HQ j9–j10 as guessable (1–13 EERF, "j10 fill costs little"), but j1–j5 must be exact, so a fill cannot help. |
| 2, 3 | other | any | **conceal** | No measurement (WB modes). |

**Music.** Music words are TCX20 or HQ, so a music passage gets role 0 exact and everything else
concealed, as keyed_listen.py does today. Keyed decoding on November 27's music scores 14.28 dB,
against 8.92 dB for the estimator — i.e. inside a *keyed* group the role-0-anchored decode beats the
estimator, so the estimator does **not** replace it there. E3 ([`examples/dec05/music/E3.md`](../../dec05/music/E3.md))
later measured where the estimator *seemed* to help on the LSD scale. **That estimator arm was withdrawn
on 2026-12-05** after an owner listen ranked concealment above it ([`gap-strategy-2026-12-05.md`](../../../docs/gap-strategy-2026-12-05.md)):
the adopted per-group policy is now keyed groups → role-0 exact + hidden concealed (committer where
available); **received-unkeyed** groups → hold in a latency buffer, promote to role-0-exact if the ~4.7-min
carousel confirms the key, else **conceal** (not estimator); **missing** groups → EVS PLC. Wiring that
per-group policy in is not part of this step.

## Roles 2–3 gate

`--gate` chooses which solved roles are admitted. The solver outputs and the pitch and gain keys are
the same for every gate.

| gate | key used | accept rule | where measured (development and held-out results quoted, not re-run) |
|---|---|---|---|
| `none` | none | nothing admitted | equals keyed_listen.py |
| `v1` | v1 pick (chain re-score) | table score above the 100-replicate random-mask null maximum, and both split halves pick the same key | vb05: accepts 69% / 63% of roles 2 / 3, 99.4% / 99.3% right among them, eSTOI 0.652. Truth-deleted null: accepts 8–12%; random-mask null: 2–3% |
| `v3` (**default**) | v3 re-ranked pick | re-ranker softmax confidence ≥ 0.7 | vb05: accepts 97.3% / 97.9%, 96.8% / 93.7% right, eSTOI 0.716. Truth-deleted null: accepts 77–83% on synthetic sets and 58% on DEV; random-mask null: 75% |
| `all` | v3 re-ranked pick | none (every solved role) | vb05 `solver_all_p_g` 0.718. Exploratory: no accept rule at all |

Sources: [v3 protocol](../../dec03/live-v3/protocol.md) results and [v4-k64](../../dec03/v4-k64/README.md).

**v1 here is the v1 rule on the v1 pick, computed inside the v3 search.** In a v3 run, role 3 is
searched with role 2's re-ranked key decoded. So role 3's v1 pick can differ from what a standalone v1
listener (`examples/dec03/live/hidden_listen.py`) would pick. This is the definition the null table
in v4-k64 uses (`null_summary.v1_rule(J, use_v1=True)`). It is not a bit-exact reproduction of the v1
listener.

**Why v3 is the default.**
1. **It passed the later and stricter held-out rule.** v1 passed its own held-out rule (na02, and
   November 28; [v1 protocol](../../dec03/live/protocol.md)). v3 then passed a rule that also
   required it to beat v1 on new speakers: on vb05, v3's primary is base + 0.246 eSTOI and v1's
   primary + 0.064. With `--gate v3` the scheduler reproduces that listener's primary stream bit for
   bit (see the README).
2. **On every measure available (held-out vb05, development hyun02, spent November 28), its coverage
   is worth more than v1's precision.**
   - vb05: 0.716 against 0.652.
   - hyun02: 0.693 against 0.656.
   - Nov 28 (descriptive): 0.617 / 0.567 against 0.573 / 0.564.
   - Even admitting every solved role (`all`, 0.718) did not fall below v3. At the truth-absent rates
     of those sets (1–7% of roles), v3's false accepts do not cost eSTOI on average.

**What the default gives up, and when to choose v1.**
- **v3's confidence does not detect an absent truth.** With the true key class deleted, v3 still
  accepts 77–83% of roles (58% on DEV), and a wrongly keyed role is worse than a concealed one
  (shuffled 0.334 < base 0.470).
- **The rate of absent truths on live broadcast is not measured.** On the synthetic sets the truth is
  outside the top 32 for 1–7% of roles. On vb05 role 3 it is outside for 7.0%.
- **Choose v1 on input that may be out of distribution.** Examples are a new receiver, a non-speech
  programme, or a passage where many roles are rejected. v1 trades about 30% of coverage for a gate
  that rejects 88–98% of null picks.
- **Every decision row records both verdicts** (`v1_pass`, `v3_conf`) whenever the solvers ran
  (gate v1, v3 or all, or `--role1-gain on`). A run can therefore be re-scheduled under the other gate
  from the same solver outputs (`--hidden`), with no new search.

No gate is tested against the null on broadcast. As the v4-k64 critique says, any later version should
report this null and use a gate tested against it. This note does not change that.

## Regression contract

- `--gate none` must reproduce keyed_listen.py's `keyed.192` and PCM bit for bit.
- `--gate v3` must reproduce `hidden_listen_v2.py … --model model-v3-signed-nostatic.pkl`
  `solver_p_g.192` and its PCM bit for bit.

The unit tests check the selection logic on synthetic data units: per-slot selection equals the v3
listener's group splice for the `v3` and `v1` flags. The README reports the checks on development
recordings.
