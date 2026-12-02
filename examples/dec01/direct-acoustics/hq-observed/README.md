# What the received HQ modes expose

On 3205 kHz, the combined receiver observed 480 ordinary `F8` HQ words and 11 `FA` HQ switching words. On 6140 kHz it observed 187 and 5, respectively. Neither recording supplied an `F9` or `FB` word. The longest uninterrupted `F8` runs spanned 90 and 120 slots (1.8 and 2.4 seconds). Those counts use the observed mode octets in the three-pass direct projection and split at any missing slot.

In each of the 16 switching words we can read two tracks of the algebraic excitation for the 5 ms ACELP transition subframe. These tracks describe its signed pulse positions before filtering, pitch prediction, gain and synthesis. Each known track covers 16 of the 64 excitation samples, including its zeroes. On 3205 kHz, this yielded 352 samples with 44 occupied positions. On 6140 kHz it yielded 160 samples with 20 occupied positions. No complete HQ music spectrum or PCM frame was decoded by this readout.

## Ordinary HQ frames

In an `F8` word, stock SWB low-rate HQ reads the two-bit class at word bits 7 and 8. Only bit 7 is directly received. Both NORMAL (00) and TRANSIENT (01) are valid with that first bit. The same missing octet contains the differential-energy coding-mode flag immediately after the class. In `hq_lr_dec.c`, these fields govern the band configuration and the variable-length energy decoder. Band energies accumulate from the preceding decoded differences. The pulse allocation and the bands selected for fine gain depend on those energies. The NORMAL bandwidth-extension suffix also uses tonal flags to select which lag indices were sent, while the TRANSIENT branch skips that extension. This inspection found no fixed, fully visible band-energy or MDCT magnitude readout for these ordinary words.

## Switching subframe

For the 12.8 kHz ACELP-to-HQ switch signalled by `FA`, the fixed tail in the 264-bit SWB word uses a 10-bit pitch index at [199,209), one excitation-filter bit at 209, a 36-bit algebraic code at [210,246), a 6-bit joint gain at [246,252), a 6-bit BWE delay and a final 6-bit BWE gain. Positions count MSB first. Stock `acelp_core_switch_dec.c` calls `inov_decode` with GENERIC, subframe zero. The 36-bit code uses four 9-bit indices. Track *t* reads its low eight bits starting at 210 + 8*t* and its high bit at 242 + *t*. All nine bits for tracks 0 and 3 lie in directly carried word octets. Tracks 1 and 2 each require a bit from opaque octet 28.

The receiver's switch archive gives `ticks`, `slots`, `pulses` and `known_tracks`. Decode the row coordinates with `counter, phase = divmod(tick, 3)` and `cycle, zero_based_position = divmod(slot, 4)`. For each available track *t*, `pulses[row,t::4]` are its 16 signed stock algebraic values. The reader checks the required octets independently for each track.

## Reproduce the stock comparison

The replay generates 72 seconds of synthetic harmonic sounds, percussive sounds and noise using seed 22301. The stock 13.2 kb/s SWB encoder produced 3,600 words including 47 `FA` transitions. A probe logs the unobscured decoder’s algebraic samples immediately before `cb_shape()`. All 1,504 available projected samples across 94 tracks matched exactly, including coincident pulses. Changing all unavailable input octets left every output unchanged.

From the repository root, use the stock TS 26.443 source under `work/ref/evs/src/c-code` and its encoder under `work/evs_gcc_independent/EVS_cod`. To reproduce only the authored check, omit `--projection`. To reproduce the field counts, supply the combined direct projections from the two IQ receiver runs in 3205, then 6140 kHz order.

```sh
python examples/dec01/direct-acoustics/hq-observed/check.py work/hq-switch-replay \
    --projection work/my-3205/diversity/transport/direct-slots.npz \
                 work/my-6140/diversity/transport/direct-slots.npz
```

[Stock and broadcast results with per-slot coordinates](result.json)
