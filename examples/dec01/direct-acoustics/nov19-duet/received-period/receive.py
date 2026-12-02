"""Verify two normal single-IQ deliveries and seal gap-aware 20 ms acoustic queries."""
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from study import HERE, FIELD, WORK, PROTO, RECORDS, ROOT, acoustic, checked, digest, read, save

ORIGINAL = {'170940': FIELD / 'nov19-duet/170940.cs8',
            '173139': ROOT / 'work/dec01-iq/nov19-level/original.cs8'}


def mask_for_frames(observed):
    # The lag-3 attack reads two preceding words beyond its own center window.
    padded = np.pad(observed, (5, 2))
    return np.lib.stride_tricks.sliding_window_view(padded, 8).all(axis=1)


def concatenate(files, base, total):
    pcm = np.zeros((total, 640), dtype='<i2')
    observed = np.zeros(total, dtype=bool)
    native_start = files[0]['first_native_tick'] * 20 + files[0]['first_slot']
    for row in files:
        rate, x = wavfile.read(checked(base / row['file'], row['sha256']))
        assert rate == 32000 and x.dtype == np.int16 and x.shape == (row['timeline_slots'] * 640,)
        i = row['first_native_tick'] * 20 + row['first_slot'] - native_start
        assert not observed[i:i+row['timeline_slots']].any()
        pcm[i:i + row['timeline_slots']] = x.reshape(-1,640)
        for j, count in row['received_ranges']:
            assert not np.any(observed[i+j:i+j+count])
            observed[i+j:i+j+count] = True
    assert not pcm[~observed].any()
    return pcm, observed


def seal(name):
    out = WORK / name
    native = read(out / 'report.json')
    music, period = (read(out / sub / 'report.json') for sub in ('estimated-music','estimated-repeat-rate'))
    assert native['source'] == str(ORIGINAL[name])
    assert native['sample_pairs'] == native['consumed_sample_pairs'] == ORIGINAL[name].stat().st_size//2
    assert native['sample_rate_hz'] == 912000 and native['channel_offset_hz'] == 0
    assert [r['service_id'].lower() for r in native['services']] == ['a00002']
    coords_file = checked(out / 'estimated-repeat-rate' / period['track_file'], period['track_sha256'])
    with np.load(coords_file, allow_pickle=False) as z:
        coords, hz, direct = z['native_word'], z['repeat_hz'], z['tcx_support']
    assert coords.ndim == 1 and np.all(np.diff(coords) > 0)
    extent = int(coords[-1] - coords[0]) + 1
    broad, ref_mask = concatenate(music['files'], out/'estimated-music', extent)
    tone, tone_mask = concatenate(period['files'], out/'estimated-repeat-rate', extent)
    np.testing.assert_array_equal(np.flatnonzero(ref_mask) + coords[0], coords)
    np.testing.assert_array_equal(ref_mask, tone_mask)
    assert music['projection_sha256'] == period['projection_sha256']
    expected = checked(out/'diversity/transport/direct-slots.npz',period['projection_sha256'])
    with np.load(expected) as z:
        cm = z['direct_octet_mask'][:, :, np.arange(33)%3!=1].all(axis=2)
        rows, slots = np.nonzero(cm)
        from_rf = z['ticks'][rows].astype('i8')*20 + slots
    np.testing.assert_array_equal(from_rf, coords)
    features = acoustic.rhythm(resample_poly(broad.ravel().astype(float)/32768, 2, 5))
    timeline_hz = np.zeros(extent)
    direct_support = np.zeros(extent, dtype=bool)
    timeline_hz[ref_mask], direct_support[ref_mask] = hz, direct
    signed_tone = resample_poly(tone.ravel().astype(float)/32768, 2, 5)
    audible_hz, audible_reliable = acoustic.catalogue_periods(signed_tone)
    audible_reliable &= mask_for_frames(ref_mask)
    rhythm_mask = mask_for_frames(ref_mask)
    path = WORK/(name+'-query.npz')
    with path.open('xb') as f:
        np.savez_compressed(f, rhythm=features, valid=rhythm_mask, observed=ref_mask,
                            hz=timeline_hz, mask=direct_support, audible_hz=audible_hz,
                            audible_reliable=audible_reliable)
    windows = []
    for start in range(0, extent-499, 500):
        s = slice(start,start+500)
        n_r, n_p = int(rhythm_mask[s].sum()), int(direct_support[s].sum())
        windows.append(dict(relative_start_word=start, absolute_start_word=int(coords[0])+start,
                            received=int(ref_mask[s].sum()), rhythm=n_r, pitch=n_p,
                            eligible=n_r>=150, metric='combined' if n_p>=30 else 'rhythm'))
    return dict(source_iq_sha256=digest(ORIGINAL[name]), input_pairs=native['sample_pairs'],
                first_native_word=int(coords[0]), last_native_word=int(coords[-1]),
                received_words=len(coords), tcx_supported_words=int(direct.sum()),
                unobserved_words_inside_extent=extent-len(coords), contiguous_runs=period['contiguous_runs'],
                extent=extent, eligible_windows=sum(w['eligible'] for w in windows), windows=windows,
                query_file=path.name, query_sha256=digest(path), projection_sha256=period['projection_sha256'],
                period_sha256=period['track_sha256'], broadband_file_shas=[f['sha256'] for f in music['files']],
                tone_file_shas=[f['sha256'] for f in period['files']], engine_report_sha256=digest(out/'report.json'),
                broadband_report_sha256=digest(out/'estimated-music/report.json'),
                period_report_sha256=digest(out/'estimated-repeat-rate/report.json'))


if __name__ == '__main__':
    ledger={name:seal(name) for name in RECORDS}
    save(WORK/'queries.json',dict(protocol_sha256=PROTO,code_sha256=digest(Path(__file__)),
                                 feature_code_sha256=digest(Path(acoustic.__file__)),sources=ledger))
    print([(k,s['received_words'],s['tcx_supported_words'],s['eligible_windows']) for k,s in ledger.items()])
