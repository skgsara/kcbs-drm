# Direct TCX long-term predictor periods

The 3205 kHz diversity projection limits the TCX predictor period on **1,072 of 2,709 observed TCX20 frames**. On 937 of these frames both possible frequency ranges fit within a factor of two, and 218 place the predictor wholly in scientific pitch octave 2. Median span was 7.50 semitones. Every interval contains multiple possible lags. The two predictor gain bits remain unavailable.

On five open music clips, the strongest repeat period measured independently from decoded PCM fell in the direct range on **64.7–90.9%** of eligible frames. Shuffling the ranges within the same source and exact mode gave **27.6–50.3%**. The median paired improvement was **44.1 percentage points**. These ranges constrain the repeat time of the signal in TCX-LTP. In polyphonic music an autocorrelation peak can correspond to a harmonic, subharmonic or another concurrent sound. [Protocol](protocol.md) · [Per-recording results and sorted pitch ranges](result.json)

| Direct IQ projection | TCX20 frames | Predictor on under both layouts | Span ≤12 semitones | Span ≤6 semitones | Named octave |
|---|---:|---:|---:|---:|---|
| 3205 kHz primary | 2,530 | 1,049 | 928 | 42 | 218 in octave 2 |
| 3205 kHz diversity | 2,709 | 1,072 | 937 | 42 | 218 in octave 2 |
| 6140 kHz primary | 4 | 0 | 0 | 0 | — |
| 6140 kHz diversity | 4 | 0 | 0 | 0 | — |

## What the reader knows

At 13.2 kb/s SWB, bits 51 and 52 are the two possible LTP-enable positions under the short and long overlap codes. Both must be directly observed and set. Writing n for the low three bits of received word octet 6, the inclusive nine-bit raw index ranges are [(8+n) × 32, (8+n) × 32 + 31] for short overlap and [64n, 64n + 63] for long overlap. Each range follows directly from a different visible prefix of the same word octet. The LTP gain index occupies bits 61–62 or 62–63, all in unavailable word octet 7.

Stock selects a 12.8 kHz core for this profile. Indices below 368 have quarter-sample resolution beginning at 29 samples. Indices from 368 to 433 have half-sample resolution starting at 121 samples, and subsequent indices increase by one sample beginning at 154. Frequency is 12,800 divided by lag in core samples. Each layout has its own closed bounds. For some prefixes there is a gap between them. For example, n = 5 gives **145–167** or **109–128.5** samples. Both put the LTP frequency in octave 2. [Reader](../../../../scripts/evs_direct_tcx_pitch.py)

The receiver CSV appends the low/high raw index, lag in 12.8 kHz samples and frequency in Hz for each layout. The semitone span covers both layouts. The named-octave field appears only when the entire union stays within the octave. Absent input evidence and ambiguous enable flags leave these columns blank.

## Stock and waveform checks

The authored stock trace checked 637 eligible frames across all eight directly observed prefixes. The actual stock index, lag and frequency fell within the observed layout’s interval in every case, including two frames using the long overlap code and 635 using the short code. All 23 guaranteed named-octave indications matched. Both decoders produced the prior control’s 32 kHz PCM hash. All four two-bit gain codes occurred in these frames. [Stock validation](stock.json)

| Open music recording | Frames scored | Dominant PCM lag inside range | Mode-matched shuffled ranges | Improvement |
|---|---:|---:|---:|---:|
| Brahms | 1,051 | 85.3% | 33.9% | +51.3 pp |
| Fishin | 2,014 | 84.5% | 37.3% | +47.2 pp |
| Vibeace | 1,785 | 90.9% | 50.3% | +40.6 pp |
| Wangjaesan, Seashore | 3,910 | 64.7% | 27.6% | +37.1 pp |
| Nov 27 programme, A1 re-encode | 187 | 83.4% | 39.4% | +44.1 pp |

The waveform criterion used a 60 ms centered window on the stock-decoded music, independently resampled to 12.8 kHz. The scorer tests the integer lag with the strongest normalized autocorrelation over 29–231 samples. The negative control deranges complete range pairs 31 times within the exact same mode and recording. The five-source result cleared the registered criterion of a median gain of at least five percentage points and positive change on every source.

## Reproduce

Supply the pinned open A1 music inputs, prior IQ projections and stock source/binaries used by the adjacent [TCX control](../tcx-observed/README.md) and [A1 gain study](../tcx-gain-pcm/README.md). The trace uses the 72-second authored G.192 input from the former study. Use new result paths.

```sh
study=examples/dec01/direct-acoustics/tcx-ltp-pitch
out=work/dec01-iq/tcx-ltp-pitch-replay
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python "$study/test_pitch.py"
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python "$study/score.py" --out "$out/result.json"
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python "$study/stock_trace.py" --work "$out/stock" --out "$out/stock.json"
cmp "$study/result.json" "$out/result.json"
cmp "$study/stock.json" "$out/stock.json"
```

The [November 27 on-air validation](on-air/README.md) tests the two original IQ projections independently on the same 12 seconds of programme, using the historical decoder timeline for comparison.
