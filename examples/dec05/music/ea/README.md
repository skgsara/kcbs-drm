# Erasure-aware TCX20 decode — built, validated, and priced (2026-12-05)

Development study on syn-dev music. Decides nothing registered; the sealed TEST data is untouched. It answers
the rank-2 question from the Mythos music-strategy consult (`docs/consult/mythos-music-strategy.md`): *does an
erasure-aware decode turn exact `j0..j8` into usable TCX20 audio without a `j9` commit?* The answer is **no**:
plain random-fill of the unknown tail is as good or better at every knowledge state, so erasure-aware decode is
not worth keeping for TCX20.

## What was built

`tcx_ea` (`make_ea.py`) is the TCX20 probe decoder with a per-frame **erasure-aware control byte**. The byte
says bytes `k..10` of the masked word are unknown; the decoder then, inside the arithmetic-coded spectrum:

- zeros every spectral line whose magnitude depends on an unknown byte (the decoder noise-fills / IGF-fills it);
- treats sign bits as unknown from the first unknown-magnitude line on — their bit positions are genuinely
  unknowable, because whether an earlier unknown-magnitude line consumes a sign bit shifts every later one — and
  applies the chosen sign policy to them;
- drops residual-quantisation bits once any line is unknown;
- when a field *before* the spectrum is unknown (header, LSF, gains, LTP, ctx-HM, IGF, tuple count), cannot
  repair the frame at all: it flags it, and `EADecoder.decode` reruns those frames concealed (two-pass).

Three sign policies: **p0** zero the unknown-sign lines, **p1** give them a random sign, **p2** keep them.

### Validation (`validate_ea.py`, `validate.json`, `all_ok: true`)

- **T1** EA-off decode is bit-identical to `EVS_dec -no_delay_cmp 32` on all five sources.
- **T2** control byte `k=11` (nothing unknown) is identical to EA-off.
- **T3 invariance** for `k=5..10`, role-3 flag on/off, policies 0/1: the decode is **bit-identical** however the
  unknown bytes `k..10` are filled (random draws), because the TCX20 parse carries no decoder history. `k=4`
  frames (a pre-spectrum field falls in an unknown byte) are concealed by the two-pass path, also invariant.

So the decoder is correct: its output depends only on the known bytes and the policy, never on the unknown ones.

## Pricing (`pricetcx.py`, `pricetcx.json`)

Every TCX20 word of a hidden role (role = frame % 4, roles 1–3; role-0 words stay exact and anchor the PLC) is
posed as hidden. The clean decode of the whole stream is the truth. "Bytes `k..10` unknown" is simulated three
ways and scored against truth: **conceal** (erase the word), **random-fill** (masked bytes `j>k` set to a uniform
nonzero XOR, decoded normally — A1's prefix curve), and **EA** (`k=5..10`, policies p0/p1). Cost is the
equivalent i.i.d. all-frame erasure read off a per-source calibration sweep, LSD 50–8000 Hz, mean of five sources.
The exact control scores −160 dB (bit-exact), calibration is monotone on every source.

| receiver knowledge state | conceal | random-fill | EA p0 (zero signs) | EA p1 (random signs) |
|---|---|---|---|---|
| **`j0..j4`** (text tail only — the real state) | **48.9** | 49.7 | 56.9 | 50.6 |
| `j0..j8` (needs the `j5..j8` solver, A3.1-T) | 48.9 | **27.6** | 55.4 | 34.3 |
| `j0..j9` (needs the barred `j9`) | 48.9 | **13.5** | 34.1 | 15.3 |

equivalent i.i.d. erasure %, lower is better. The ordering holds on all five sources individually.

### Findings

1. **EA loses to random-fill at every state.** At `j0..j8`, EA's best (p1, 34.3) is *worse* than random-fill
   (27.6); the task-8 keep-rule (keep EA only if its cost < ⅔ of random-fill's) wanted ≤ 18.4. **EA is killed for
   TCX20.** Reason: `j9/j10` carry most of the sign bits and 41% of `j9` is arithmetic-coded magnitude, so (p0)
   zeroing the tail from the first unknown line wipes the high band, and (p1) a context-based arithmetic decoder's
   own value for an unknown line beats zeroing it.
2. **At the real `j0..j4` state, nothing beats concealment** (48.9) — random-fill 49.7, EA 50.6/56.9. Confirms
   A1's "in music, exact `j≤4` gives nothing." The cheap win needs the `j5..j8` solver, not a smarter fill.
3. **Once `j5..j8` are committed, plain random-fill is the policy.** `j0..j8` → 27.6% vs conceal 48.9%, with no
   `j9` commit and no EA. Committing `j9` as well (random-fill `j9`→ the `j0..j9` row) would reach 13.5%, but
   `j9` is barred by E1. So the ceiling of the cheap TCX20 path is ~27.6% equivalent erasure, gated on the
   `j5..j8` solver clearing its wrong-commit bar.

### Consequences for the policy table and roadmap

- TCX20 hidden-role word, `j5..j8` **not** committed → **conceal**.
- TCX20 hidden-role word, `j5..j8` committed, `j9` unknown → **random-fill `j9/j10`, decode normally** (not EA,
  not conceal). ~27.6% equivalent erasure on syn-dev.
- Erasure-aware decode stays in the tree only as the validated primitive behind the `k=4` pre-spectrum conceal
  fallback; it is not a standalone music strategy.
- HQ is not covered here (no `j9/j10` barrier; its `j10` is cheap). HQ erasure-aware pricing is a separate step.

## Files

- `make_ea.py` builds `tcx_ea` from the TCX20 probe (writes `ea.diff`); `ea.py` is the client (`EADecoder`,
  `ea_byte`); `validate_ea.py` → `validate.json`; `pricetcx.py` → `pricetcx.json`.
- Reproduce: `python examples/dec05/music/ea/make_ea.py --jobs 4` then
  `python examples/dec05/music/ea/validate_ea.py` and `python examples/dec05/music/ea/pricetcx.py`.
