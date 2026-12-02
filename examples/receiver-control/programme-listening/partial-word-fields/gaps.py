"""Read physically exact acoustic components inside silent single-IQ listening slots."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / 'scripts'), str(HERE.parents[1] / 'reacquisition')]
from check import has_coordinate_witness, parse_row, read_msc
from evs_direct_fd_bwe import BANDS_HZ, fd_bwe_fields
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from evs_direct_subframe_pitch import subframe_pitch
from project_evs_group import read_packet_snapshot
from receiver_acelp_layout import core_field_words


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')


def projection(delivery):
    report = read(delivery / 'report.json')
    radio = delivery / report['receiver_report']
    assert digest(radio) == report['receiver_report_sha256']
    tr = radio.parent / 'diversity/transport'
    source = tr / 'direct-slots.npz'
    assert digest(source) == report['speech']['projection_sha256']
    with np.load(source, allow_pickle=False) as z:
        ticks = z['ticks']
        coords = (20 * ticks[:, None] + np.arange(20)).ravel()
        words, mask = (z[name].reshape(-1, 33) for name in ('direct_octets', 'direct_octet_mask'))
    assert (np.diff(coords) > 0).all() and not mask[:, 1::3].any()
    return report, tr, coords, words, mask


def wire_checks(tr, coords, words, masks):
    ticks, bodies, flags = read_packet_snapshot(tr / 'packets.npz')
    seen, cache = {}, {}
    ledger = read(tr / 'provenance.json')
    for native, word, mask in zip(coords, words, masks, strict=True):
        tick, slot = divmod(int(native), 20)
        cycle, role = divmod(slot, 4)
        row = ticks.searchsorted(tick)
        assert ticks[row] == tick
        start = 7 + 131 * cycle + 33 * role
        offsets = [2 + cycle if role == 0 else start - 1, *range(start, start + 32)]
        for col, offset in enumerate(offsets):
            ordinal = offset // 179
            assert mask[col] == (flags[row, ordinal] and col % 3 != 1)
            if not mask[col]:
                continue
            assert bodies[row, offset] == word[col]
            if (tick, ordinal) in seen:
                continue
            counter, phase = divmod(tick, 3)
            key = f'{counter},{phase},{ordinal}'
            witnesses = ledger[key]
            assert witnesses
            for name, index in witnesses:
                path = Path(name)
                if path not in cache:
                    cache[path] = [parse_row(row) for row in read_msc(path)]
                raw = cache[path]
                assert has_coordinate_witness(raw, index, counter, phase)
                expected = bodies[row, ordinal*179:(ordinal+1)*179]
                assert raw[index][0][ordinal] == expected.tobytes()
            seen[tick, ordinal] = len(witnesses)
    return dict(participating_packets=len(seen), crc_wire_witnesses=sum(seen.values()))


def fields(words, mask):
    speech = core_field_words(words, mask)
    pulses, known = partial_fixed_codebook_pulses(speech, mask)
    _, pitch, _ = subframe_pitch(speech, mask)
    bands = fd_bwe_fields(words, mask)['spectral_levels_q1']
    return pulses, known, pitch, bands


def monitors(out, coords, first, total, pulses, bands):
    """Keep RF time in lossless excerpts. Each component has its own scale and units."""
    results = {}
    for name, active in [('innovation', np.any(pulses != 0, axis=(1,2))),
                         ('upper-bands', np.all(bands > 0, axis=1))]:
        if not active.any():
            continue
        center = int(coords[np.flatnonzero(active)[0]])
        lo, hi = max(first, center - 25), min(first + total, center + 26)
        selected = (coords >= lo) & (coords < hi) & active
        indices = coords[selected] - lo
        if name == 'innovation':
            rate, size = 12800, 256
            a = np.zeros((hi - lo,size), dtype=np.int16)
            a[indices] = pulses[selected].reshape(-1,size).astype(np.int16) * 8192
            scale = 8192.
        else:
            rate, size = 32000, 640
            t = np.arange(size) / rate
            carriers = [np.sin(2*np.pi*np.arange(start+50,end,50)[:,None]*t).sum(axis=0)
                        for start,end in BANDS_HZ]
            carriers = np.asarray(carriers)
            carriers /= np.sqrt(np.mean(carriers**2,axis=1,keepdims=True))
            y = (bands[selected]/2) @ carriers
            scale = 0.6 * 32767 / np.abs(y).max()
            a = np.zeros((hi - lo,size), dtype=np.int16)
            a[indices] = np.rint(scale*y).astype(np.int16)
        artifact = out / f'{name}.flac'
        sf.write(artifact,a.ravel(),rate,subtype='PCM_16')
        check, sr = sf.read(artifact,dtype='int16')
        assert sr == rate
        np.testing.assert_array_equal(check,a.ravel())
        results[name] = dict(file=artifact.name, sha256=digest(artifact), sample_rate=rate,
                             first_word=lo, end_word_exclusive=hi, first_nonzero_field_word=center,
                             samples=len(check), scale_float=scale)
    return results


def record(delivery, out):
    out.mkdir(parents=True,exist_ok=True)
    report, tr, coords, words, mask = projection(delivery)
    file, = report['speech']['files']
    assert digest(delivery / file['file']) == file['sha256']
    with sf.SoundFile(delivery / file['file']) as audio:
        assert audio.samplerate == 32000 and audio.channels == 1 and len(audio)%640 == 0
        first = file['first_native_tick']*20 + file['first_slot']
        total = len(audio)//640
        on = np.zeros(total, bool)
        for start, count in file['received_ranges']:
            on[start:start+count] = True
        support = mask.sum(axis=1)
        whole = (support == 22) & (coords >= first) & (coords < first+total)
        np.testing.assert_array_equal(coords[whole]-first,np.flatnonzero(on))
        idx = (support > 0) & (support < 22) & (coords >= first) & (coords < first+total)
        partial = coords[idx]
        assert not on[partial-first].any()
        for n in partial-first:
            audio.seek(int(n)*640)
            assert not audio.read(640,dtype='int16').any()
    words, mask = words[idx], mask[idx]
    wire = wire_checks(tr, partial, words, mask)
    pulses, known, pitch, bands = fields(words, mask)
    corrupt = np.where(mask, words, words ^ 255)
    for original, changed in zip((pulses,known,pitch,bands),fields(corrupt, mask), strict=True):
        np.testing.assert_array_equal(original, changed)
    no_mode = mask.copy()
    no_mode[:,0] = False
    a,b,c,d = fields(words, no_mode)
    assert not a.any() and not b.any() and np.isnan(c).all() and (d == -1).all()
    assert not pulses[~known].any()
    artifact = out / 'fields.npz'
    np.savez_compressed(artifact, native_words=partial, direct_columns=mask, direct_octets=words,
                        pulses=pulses, known_samples=np.packbits(known,axis=-1),
                        pitch_lag=pitch, high_band_q1=bands)
    show = monitors(out,partial,first,total,pulses,bands)
    exact_pitch = np.isfinite(pitch)
    nonzero = np.any(pulses != 0, axis=(1,2))
    has_bands = np.all(bands >= 0, axis=1)
    output = dict(input=report['iq_sha256'], speech_wav=file['sha256'],
                  projection=report['speech']['projection_sha256'], fields=digest(artifact),
                  protocol=digest(HERE/'protocol.md'), script=digest(Path(__file__)),
                  timeline_words=total, complete_words=int(on.sum()), zero_words=int((~on).sum()),
                  partial_inside=len(partial), partial_outside=int(((support>0)&(support<22)&~idx).sum()),
                  direct_octets=int(mask.sum()), physical_modes=int(mask[:,0].sum()),
                  words_with_signed_nonzeros=int(nonzero.sum()), exact_samples=int(known.sum()),
                  signed_nonzeros=int(np.count_nonzero(pulses)), exact_zeros=int((known&(pulses==0)).sum()),
                  exact_pitch_periods=int(exact_pitch.sum()), complete_band_triples=int(has_bands.sum()),
                  words_with_any_of_three=int((nonzero|exact_pitch.any(axis=1)|has_bands).sum()),
                  monitors=show, **wire)
    save(out/'receipt.json',output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('delivery',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    print(json.dumps(record(args.delivery,args.output),indent=2))
