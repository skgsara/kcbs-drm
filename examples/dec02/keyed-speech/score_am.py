"""Score 32 kHz listening WAVs against the November 28 6100 kHz AM simulcast with eSTOI.

    python examples/dec02/keyed-speech/score_am.py AM.wav OUT.json NAME=WAV [NAME=WAV ...]

AM.wav is receive_am.py's demodulation of the release file 6100-12k.cf32 (SHA-256 c9215072...).
Each WAV must start at the first slot of group 43914151, the native origin of the earlier studies.
The fixed mapping from native seconds to AM samples is the one used by the December 1 speech
studies (score_mix.py): at = start*12000 - 63120 - 326*15/16 + n*3/8. A lag in whole 32 kHz
samples is chosen on the four secondary panels only (maximum mean eSTOI over -40..40 ms in 1 ms
steps) and then applied unchanged to the two primary panels.
"""
import json
import sys

import numpy as np
import soundfile as sf
from pystoi import stoi

AM_SHA = 'c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
PRIMARY = ((57, 76), (95, 114))
SECONDARY = ((6, 12), (38, 51), (54, 57), (76, 95))


def estoi(reference, signal):
    np.random.seed(20261202)
    return float(stoi(reference.astype(float), signal.astype(float), 32000, extended=True))


def reference(am, start, end, lag=0):
    at = start*12000 - 63120 - 326*15/16 + (np.arange((end-start)*32000) - lag)*3/8
    lo, stop = int(np.floor(at[0])), int(np.ceil(at[-1])) + 1
    return np.interp(at, np.arange(lo, stop), am[lo:stop])


def score(am, wav, panels, lag):
    return {f'{a}-{b}': estoi(reference(am, a, b, lag), wav[a*32000:b*32000]) for a, b in panels}


def main():
    import hashlib
    am_path, out = sys.argv[1], sys.argv[2]
    if hashlib.sha256(open(am_path, 'rb').read()).hexdigest() != AM_SHA:
        raise SystemExit('unexpected AM reference')
    am, rate = sf.read(am_path)
    assert rate == 12000
    if am.ndim > 1:
        am = am[:, 0]
    result = {}
    for arg in sys.argv[3:]:
        name, path = arg.split('=', 1)
        wav, r = sf.read(path)
        assert r == 32000
        if len(wav) < 114*32000:
            wav = np.pad(wav, (0, 114*32000 - len(wav)))
        fixed = dict(primary=score(am, wav, PRIMARY, 0), secondary=score(am, wav, SECONDARY, 0))
        lags = range(-1280, 1281, 32)
        sec = [(np.mean(list(score(am, wav, SECONDARY, lag).values())), lag) for lag in lags]
        best = max(sec)[1]
        chosen = dict(lag_samples=best, lag_ms=best/32, secondary=score(am, wav, SECONDARY, best),
                      primary=score(am, wav, PRIMARY, best))
        shifted = score(am, np.roll(wav, 5*32000), PRIMARY, best)
        result[name] = dict(wav=path, wav_sha256=hashlib.sha256(open(path, 'rb').read()).hexdigest(),
                            fixed=fixed, secondary_selected_lag=chosen, five_second_shift_control=shifted)
        print(name, json.dumps(result[name]['secondary_selected_lag']), 'fixed', json.dumps(fixed['primary']),
              'shift', json.dumps(shifted), flush=True)
    json.dump(result, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
