"""Audit completed donor exports and repeat two first-block codec runs from FLAC."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STUDIES = ROOT / 'work/dec02-spectrum'
UPSTREAM = STUDIES / 'speaker-diversity/donors'
CODER = ROOT / 'work/evs_gcc_independent'
# Native A00002 carries word byte 0, then every third pair starting at 2.
VISIBLE = np.arange(33) % 3 != 1
EVALUATION = {'s05', 's10', 's15', 's20', 's25', 's30', 's35', 's40'}
REPEATS = {'s01', 's03'}  # First recording-2 source from each prior donor cohort.
EXPECTED_TRAIN = 360000
EXPECTED_CALIBRATION = 24000


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def checked(path, fingerprint):
    if digest(path) != fingerprint:
        raise ValueError(f'SHA-256 mismatch for {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def check_authored_stream(path, words):
    # Decode only the 22 exported byte positions, using explicit big-endian
    # bit weights independent of direct_words()/np.packbits in the producer.
    raw = np.memmap(path, dtype='<u2', mode='r').reshape(12000, 266)
    np.testing.assert_array_equal(raw[:, 0], np.full(12000, 0x6b21))
    np.testing.assert_array_equal(raw[:, 1], np.full(12000, 264))
    weights = 2 ** np.arange(7, -1, -1)
    for col in np.flatnonzero(VISIBLE):
        direct = raw[:, 2 + 8 * col:10 + 8 * col]
        assert np.isin(direct, [0x7f, 0x81]).all()
        np.testing.assert_array_equal((direct == 0x81) @ weights, words[:, col])


def repeat_first(archive, block, pins, observed):
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        flac = checked(archive / (block['recording'] + '.flac'), block['source_sha256'])
        native, rate = sf.read(flac, start=0, stop=240 * 22050, dtype='float64')
        assert rate == 22050 and native.shape == (240 * 22050,)
        resampled = resample_poly(native, 640, 441)
        gain = min(0.1 / np.sqrt(np.mean(resampled ** 2)),
                   10 ** (-1 / 20) / np.max(abs(resampled)))
        pcm = np.rint(resampled * gain * 32768)
        assert np.max(pcm) <= 32767 and np.min(pcm) >= -32768
        source, encoded, decoded = (folder / name for name in ('source.pcm', 'words.192', 'decoded.pcm'))
        pcm.astype('<i2').tofile(source)
        checked(source, block['encoder_input_sha256'])
        subprocess.run([CODER / 'EVS_cod', '-q', '-max_band', 'SWB', '13200', '32',
                        source, encoded], capture_output=True, check=True)
        checked(encoded, block['encoded_g192_sha256'])
        check_authored_stream(encoded, observed)
        subprocess.run([CODER / 'EVS_dec', '-q', '32', encoded, decoded], capture_output=True, check=True)
        checked(decoded, pins['stock']['sha256'])
        return {'input_sha256': digest(source), 'g192_sha256': digest(encoded),
                'stock_pcm_sha256': digest(decoded)}


def audit(folder, output):
    manifest = read(folder / 'manifest.json')
    previous = read(checked(UPSTREAM / 'manifest.json', manifest['source_registry_sha256']))
    trajectory = read(checked(STUDIES / 'spectrum-trajectory/donors/manifest.json',
                              manifest['trajectory_prefix_manifest_sha256']))
    prior_waveforms = read(checked(STUDIES / 'vocoder-spectrum/donors/seoul/manifest.json',
                                   trajectory['prior_40s_sha256']))['sources']
    speakers = manifest['speakers']
    assert len(set(speakers)) == len(speakers) == 16
    assert speakers == previous['familiar'] + previous['fresh']
    assert not set(speakers) & EVALUATION
    assert set(manifest['blocks']) == {f'{s}/part-{p}' for s in speakers for p in (0, 1)}
    checked(HERE / 'donor-protocol.md', manifest['protocol_sha256'])
    checked(HERE / 'donors.py', manifest['producer_sha256'])
    checked(CODER / 'EVS_cod', manifest['encoder_sha256'])
    checked(CODER / 'EVS_dec', manifest['decoder_sha256'])
    training_words = calibration_words = clipped_input = saturated_output = 0
    sys.path.insert(0, str(HERE.parent / 'vocoder-spectrum'))
    from prepare_seoul import bandwidth_table
    band_labels = np.asarray(bandwidth_table())
    bands, train_bands, cal_bands, repeats = Counter(), Counter(), Counter(), {}
    for key, record in sorted(manifest['blocks'].items()):
        block = read(checked(folder / record['manifest'], record['sha256']))
        speaker, part = block['speaker'], block['part']
        assert key == f'{speaker}/part-{part}' and block['files'] == {
            k: record[k] for k in ('stock', 'words', 'released')}
        assert block['protocol_sha256'] == manifest['protocol_sha256']
        assert block['producer_sha256'] == manifest['producer_sha256']
        assert block['codec_reset_seconds'] == 240 * part
        assert block['source_seconds'] == [240 * part, 240 * (part + 1)]
        assert block['original_sample_range'] == [240 * part * 22050, 240 * (part + 1) * 22050]
        assert block['local_training_words'] == [0, 10500 if part else 12000]
        assert block['local_calibration_words'] == ([10500, 12000] if part else None)
        assert block['visible_columns'] == np.flatnonzero(VISIBLE).tolist()
        assert block['rate_hz'] == 32000 and block['words'] == 12000 and block['samples'] == 7680000
        files = {k: checked(folder / key / record[k]['name'], record[k]['sha256'])
                 for k in ('stock', 'words', 'released')}
        rate, wave = wavfile.read(files['released'], mmap=True)
        assert rate == 32000 and wave.dtype == np.int16 and wave.shape == (7680000,)
        assert files['stock'].stat().st_size == 2 * len(wave)
        words = np.load(files['words'], mmap_mode='r', allow_pickle=False)
        assert words.dtype == np.uint8 and words.shape == (12000, 33)
        assert np.count_nonzero(words[:, ~VISIBLE]) == 0
        assert sha256(words[:, VISIBLE].tobytes()).hexdigest() == block['observed_sha256']
        assert sum(block['bandwidth'].values()) == 12000
        bandwidth = band_labels[words[:, 0] >> 3]
        assert Counter(bandwidth) == block['bandwidth']
        train_stop = block['local_training_words'][1]
        train_bands.update(bandwidth[:train_stop])
        cal_bands.update(bandwidth[train_stop:])
        bands.update(block['bandwidth'])
        archive = UPSTREAM / speaker
        source = read(checked(archive / 'manifest.json', previous['source_manifests'][speaker]))
        assert block['source_sha256'] == source['source_sha256']
        assert block['gain'] == source['frozen_gain']
        if part:
            assert block['encoder_input_sha256'] == source['files']['input.pcm']
            assert block['observed_sha256'] == source['direct_octets_sha256']
            assert block['files']['stock']['sha256'] == source['files']['stock.pcm']
            if speaker in previous['familiar']:
                assert record['released']['sha256'] == prior_waveforms['seoul-' + speaker]['full_calibrated_wav_sha256']
            check_authored_stream(checked(archive / 'speech.192', source['files']['speech.192']), words)
        else:
            assert block['encoder_input_sha256'] == source['first_crop_pcm_sha256']
            if speaker in REPEATS:
                repeats[speaker] = repeat_first(archive, block, record, words)
        training_words += block['local_training_words'][1]
        calibration_words += 12000 - block['local_training_words'][1]
        clipped_input += block['input_clipped_samples']
        saturated_output += block['output_saturated_samples']
    assert set(repeats) == REPEATS
    assert (training_words, calibration_words) == (EXPECTED_TRAIN, EXPECTED_CALIBRATION)
    assets = ['scripts/estimate_kcbs_speech.py', 'models/received-speech-v1.npz',
              'models/received-waveform-speech-v1.npz', 'models/received-waveform-speech-v1.json']
    result = dict(registry_sha256=digest(folder / 'manifest.json'), checker_sha256=digest(Path(__file__)),
                  blocks=len(manifest['blocks']), participants=len(speakers),
                  training_minutes=training_words / 3000, calibration_minutes=calibration_words / 3000,
                  total_words=training_words + calibration_words, training_words=training_words,
                  calibration_words=calibration_words, native_samples_each_audio_arm=32 * 7680000,
                  bandwidth_frames=dict(bands), training_bandwidth_frames=dict(train_bands),
                  calibration_bandwidth_frames=dict(cal_bands), source_input_clipped_samples=clipped_input,
                  released_output_preclip_overflow_samples=saturated_output,
                  independently_parsed_visible_octets=18 * 12000 * 22,
                  previously_pinned_full_four_minute_released_wavs=len(previous['familiar']),
                  repeat_first_blocks=repeats, receiver_sha256={p: digest(ROOT / p) for p in assets})
    with output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('donor_directory', type=Path)
    parser.add_argument('receipt', type=Path)
    args = parser.parse_args()
    audit(args.donor_directory, args.receipt)
