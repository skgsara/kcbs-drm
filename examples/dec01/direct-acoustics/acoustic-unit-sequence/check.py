"""Independent checks of categorical evidence, waveform cropping and the radio replay."""
import argparse
from pathlib import Path
import numpy as np
from scipy.io import wavfile

import model as h


def run():
    fit = h.read(h.WORK/'fit.json')
    h.check(h.WORK/'repeat/fit.json', h.digest(h.WORK/'fit.json'))
    h.check(h.WORK/'repeat/units.npz', fit['weights_sha256'])
    with np.load(h.check(h.WORK/'units.npz', fit['weights_sha256'])) as z:
        m = {k:z[k] for k in z.files}
    donor = h.read(h.check(h.FIELD/'spectrum-trajectory/donors/manifest.json', h.DONORS))['sources']['s01']
    words = np.load(h.check(h.ROOT/donor['words']['path'], donor['words']['sha256']))[:160]
    _, pcm = wavfile.read(h.check(h.ROOT/donor['waveform']['path'], donor['waveform']['sha256']))
    pcm = pcm[:len(words)*h.WORD]
    coeff = h.analyze(pcm)
    _, _, field = h.evidence(words, coeff, m)
    codes = h.labels(words)
    expected = np.zeros_like(field[:20])
    for i in range(len(expected)):
        for a in range(h.K):
            expected[i, a] = .25*sum(float(m['lookup_'+str(j)][int(words[i,0])//4, int(v), a])
                                      for j, v in enumerate(codes[i]) if v>=0)
    error = float(np.max(np.abs(expected-field[:20])))
    if error > 3e-5:
        raise ValueError('Conditional field log likelihood differs')
    fake = words.copy()
    fake[0,1] = 1
    try:
        h.labels(fake)
    except ValueError:
        rejected = True
    else:
        raise ValueError('Unobserved column incorrectly accepted')
    _, p = next(h.infer(words, coeff, m, ['candidate']))
    corr = p @ m['unit_residual']
    full, _ = h.synthesize(pcm, corr, .75)
    crop, _ = h.synthesize(pcm[20*h.WORD:100*h.WORD], corr[20:100], .75)
    np.testing.assert_array_equal(full[25*h.WORD:95*h.WORD], crop[5*h.WORD:-5*h.WORD])
    quiet = pcm.copy()
    quiet[72*h.WORD:73*h.WORD]=0
    changed, _ = h.synthesize(quiet, corr, 1.)
    if np.any(changed[72*h.WORD:73*h.WORD]):
        raise ValueError('An empty native word produced audio')
    main = h.read(h.WORK/'forecasts.json')
    replay = h.read(h.WORK/'replay/report.json')
    radio = main['sources']['nov28']
    repeated = replay['estimates']
    for field_name in ['words','first','last','projection_sha256','posterior_sha256']:
        if repeated[field_name] != main['receiver']['nov28'][field_name]:
            raise ValueError(f'Different fresh radio output {field_name}')
    arm_hashes = {}
    for arm, native in radio.items():
        rhs = repeated['files'][arm]
        h.check(h.ROOT/native['path'], native['sha256'])
        h.check(h.ROOT/rhs['path'], native['sha256'])
        if native['sha256'] != rhs['sha256']:
            raise ValueError(f'Different raw IQ audio {arm}')
        arm_hashes[arm] = native['sha256']
    return dict(protocol_sha256=h.PROTOCOL, test_code_sha256=h.digest(Path(__file__)),
                brute_force=h.selfcheck(), donors_sha256=h.DONORS,
                fit_sha256=h.digest(h.WORK/'fit.json'), repeated_weights_sha256=fit['weights_sha256'],
                reference_emission_rows=len(expected), reference_emission_max_error=error,
                unknown_column_rejected=rejected, equal_calibration_guard_samples=70*h.WORD, silent_word_samples=h.WORD,
                forecast_sha256=h.digest(h.WORK/'forecasts.json'), raw_iq_report_sha256=h.digest(h.WORK/'replay/report.json'),
                raw_iq_reception=replay['reception'], repeated_nov28_wave_sha256=arm_hashes,
                nov28_native_words=repeated['words'], nov28_posterior_sha256=repeated['posterior_sha256'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=h.HERE/'verification.json')
    args=parser.parse_args()
    h.write(args.out, run())
