"""Correct the signed 12 kHz pilot-centered IQ clock, preserving sample zero."""
from fractions import Fraction
from hashlib import file_digest
import json
from math import ceil, isfinite
from pathlib import Path

import numpy as np
from scipy.signal import firwin, resample_poly
import soundfile as sf

from extract_iq_channel import extract
from resample_iq import pcm16_container
from track_drm_pilots import derotate, pilot_offsets


def digest(path):
    with Path(path).open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def correct_rate(source, destination, ppm, *, block_frames=524288):
    """Match whole-file float64 resample_poly then nearest-even signed PCM16."""
    if not isfinite(ppm) or abs(ppm) > 1000 or block_frames < 1:
        raise ValueError('invalid measured clock rate or block size')
    ratio = Fraction(1 + ppm / 1e6).limit_denominator(100000)
    up, down = ratio.numerator, ratio.denominator
    # Start each block on the same output phase as a single whole-file filter.
    # Include the default scipy FIR's whole support on both sides of each seam.
    block = max(1, block_frames // down) * down
    scale = max(up, down)
    guard = ceil((10 * scale + down) / (up * down)) * down
    taps = firwin(20 * scale + 1, 1. / scale, window=('kaiser', 5.)) if up != down else None
    clipped = 0
    with sf.SoundFile(source) as src:
        if src.samplerate != 12000 or src.channels != 2 or src.subtype != 'PCM_16':
            raise ValueError('expected signed 16-bit stereo IQ on the nominal 12 kHz clock')
        count = len(src)
        total = (count * up + down - 1) // down
        with sf.SoundFile(destination, 'w', 12000, 2, subtype='PCM_16', format=pcm16_container(total)) as dst:
            for start in range(0, count, block):
                end = min(start + block, count)
                left = max(0, start - guard)
                right = min(count, end + guard)
                src.seek(left)
                data = src.read(right - left, dtype='int16')
                if len(data) != right - left:
                    raise ValueError('short read on sample clock correction input')
                if up != down:
                    data = resample_poly(data.astype(np.float64), up, down, axis=0, window=taps)
                offset = (start - left) * up // down
                n = ((end - start) * up + down - 1) // down
                kept = np.rint(data[offset:offset+n].astype(np.float64, copy=False))
                if len(kept) != n or not np.isfinite(kept).all():
                    raise ValueError('invalid corrected IQ block')
                clipped += int(np.count_nonzero((kept < -32768) | (kept > 32767)))
                dst.write(np.clip(kept, -32768, 32767).astype(np.int16))
            if dst.tell() != total:
                raise ValueError('sample clock correction changed the expected frame count')
    return dict(applied_ppm=ppm, actual_ratio=[up, down], input_frames=count, output_frames=total,
                clipped_components=clipped, nominal_rate_hz=12000, source_zero_frame=0,
                corrected_iq_sha256=digest(destination))


def source_descriptor(clock, arm):
    return dict(transform='pilot centering and sample clock resampling', sign=arm['sign'],
                qualification=clock['survey']['qualification'], sha256=arm['corrected_iq_sha256'],
                centered_iq_sha256=clock['centered_iq_sha256'], nominal_input_sha256=clock['nominal_input_sha256'],
                survey_input_sha256=clock['survey_input_sha256'], channel_input_sha256=clock['channel_input_sha256'],
                subtracted_carrier_offset_hz=clock['subtracted_carrier_offset_hz'],
                applied_ppm=arm['applied_ppm'], actual_ratio=arm['actual_ratio'],
                input_frames=arm['input_frames'], output_frames=arm['output_frames'],
                source_zero_frame=arm['source_zero_frame'])


def nominal_channel(iq, scratch):
    """Apply the receiver's 12 kHz channel filter to WAV and other native containers."""
    info = sf.info(iq)
    if info.samplerate == 12000:
        return iq
    output = scratch / 'nominal-12k.wav'
    if info.format in ('WAV', 'WAVEX', 'RF64'):
        extract(iq, output, 0.)
        return output
    # The channel extractor accepts WAV containers. libsndfile exposes every
    # supported FLAC integer exactly on its normalized float64 sample grid.
    # Preserve its integer word length, including the complete 24-bit case.
    wrapped = scratch / 'native-clock-source.wav'
    subtype = info.subtype if info.subtype in ('PCM_16', 'PCM_24', 'PCM_32', 'FLOAT', 'DOUBLE') else 'DOUBLE'
    with sf.SoundFile(iq) as src, sf.SoundFile(wrapped, 'w', src.samplerate, src.channels,
                                                format='RF64', subtype=subtype) as dst:
        for block in src.blocks(blocksize=131072, dtype='float64', always_2d=True):
            dst.write(block)
        if dst.tell() != src.frames:
            raise ValueError('incomplete native container conversion for sample clock correction')
    extract(wrapped, output, 0.)
    wrapped.unlink()
    return output


def clock_passes(iq, survey_input, out, dream, scratch, run_profiles):
    """Measure a single input and run both signed rates as separate native passes."""
    from drm_sample_clock_measure import survey

    measurement = survey(survey_input)
    report = dict(status='insufficient_clock_evidence', survey=measurement,
                  survey_input_sha256=digest(survey_input), channel_input_sha256=digest(iq), arms=[])
    if not measurement['qualified']:
        return report, {}
    source = nominal_channel(iq, scratch)
    report['nominal_input_sha256'] = digest(source)
    offset_hz, tracking = pilot_offsets(source)
    report['centering_pilots'] = tracking
    if offset_hz is None:
        report['status'] = 'insufficient_centering_pilots'
        return report, {}
    centered = scratch / 'clock-centered.wav'
    report['subtracted_carrier_offset_hz'] = offset_hz
    report['centering_clipped_components'] = derotate(source, centered, offset_hz)
    report['centered_iq_sha256'] = digest(centered)
    accepted = {}
    for label, sign in (('measured', 1), ('inverted', -1)):
        corrected = scratch / f'clock-{label}.wav'
        arm = correct_rate(centered, corrected, sign * measurement['discovery_ppm'])
        arm['sign'] = label
        arm['passes'], matching = run_profiles(corrected, out, dream, f'clock-{label}-')
        for profile in arm['passes']:
            folder = out / profile['directory'] / 'rf'
            manifest = folder / 'manifest.json'
            reception = json.loads(manifest.read_bytes())
            reception['sample_clock_input'] = source_descriptor(report, arm)
            manifest.write_text(json.dumps(reception, ensure_ascii=False, indent=2) + '\n')
            for filename, key in (('msc.bin', 'msc_sha256'), ('signalling.bits', 'signalling_sha256')):
                if (folder / filename).is_file():
                    profile[key] = digest(folder / filename)
        arm['status'] = 'eligible' if matching else 'no_matching_msc'
        report['arms'].append(arm)
        accepted.update(matching)
        corrected.unlink()
    report['status'] = 'qualified_passes' if accepted else 'no_matching_msc'
    return report, accepted


def transport_retained(old, new):
    """All earlier native packet bodies and their CRC-backed complete DUs must survive."""
    with np.load(old/'packets.npz', allow_pickle=False) as a, np.load(new/'packets.npz', allow_pickle=False) as b:
        ticks, later = a['ticks'], b['ticks']
        mask, observed = a['packet_ok'], b['packet_ok']
        indices = np.searchsorted(later, ticks)
        if (indices >= len(later)).any() or not np.array_equal(later[indices], ticks):
            return False
        if np.any(mask & ~observed[indices]) or not np.array_equal(a['packets'][mask], b['packets'][indices][mask]):
            return False
    with np.load(old/'data_units.npz', allow_pickle=False) as a, np.load(new/'data_units.npz', allow_pickle=False) as b:
        ticks = a['counters'].astype(np.int64) * 3 + a['phases']
        later = b['counters'].astype(np.int64) * 3 + b['phases']
        indices = np.searchsorted(later, ticks)
        return ((indices < len(later)).all() and np.array_equal(later[indices], ticks)
                and np.array_equal(a['du'], b['du'][indices]))
