"""Census of uninterrupted noisy SWB AUDIO frames in existing open development sources."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1]
ROOT = HERE.parents[4]
DATA = ROOT / "work/dec01-iq"
SCRATCH = ROOT / "work/dec02-spectrum/gsc-waveform"
DECODER = ROOT / "work/evs_gcc_independent/EVS_dec"
LABEL_SHA = "63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b"
MUSIC = ("librosa-brahms", "librosa-fishin", "librosa-vibeace")
THRESHOLDS = (25, 50, 100)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f"fingerprint mismatch: {path}")


def columns(stream):
    rows = np.memmap(stream, "<u2", mode="r").reshape(-1, 266)
    if not np.all(rows[:, 0] == 0x6b21) or not np.all(rows[:, 1] == 264):
        raise ValueError(f"unexpected G.192 frames: {stream}")
    result = []
    for offset in (0, 5):
        bits = rows[:, 2 + 8*offset:10 + 8*offset]
        if not np.isin(bits, [0x7f, 0x81]).all():
            raise ValueError("invalid direct G.192 flag symbol")
        result.append(np.packbits(bits == 0x81, axis=1)[:, 0])
    return result


def runs(mode, flags):
    family = (mode & 0xfc) == 0x68
    band = (flags >> 3) & 15
    active = family & ((flags & 128) != 0) & (band >= 1) & (band <= 10)
    changes = np.diff(np.r_[False, active, False].astype(np.int8))
    spans = np.column_stack((np.flatnonzero(changes == 1), np.flatnonzero(changes == -1)))
    return int(family.sum()), int(active.sum()), spans


def acoustics(pcm):
    """Stock-reference-only metrics; the 40 ms windows never leave the selected run."""
    samples = pcm.astype(np.float64) / 32768.
    power = np.mean(samples.reshape(-1, 640)**2, axis=1)
    db = 10*np.log10(np.maximum(power, 1e-12))
    p10, p50, p90 = np.percentile(db, [10, 50, 90])
    signal = resample_poly(samples, 1, 4)
    correlations = []
    for start in range(0, len(signal)-319, 160):
        frame = signal[start:start+320]
        best = None
        for lag in range(20, 101):
            x, y = frame[:-lag], frame[lag:]
            x, y = x-x.mean(), y-y.mean()
            norm = np.sqrt((x@x)*(y@y))
            if norm > 0:
                score = (x@y)/norm
                best = score if best is None else max(best, score)
        if best is not None:
            correlations.append(best)
    return dict(rms_dbfs=round(float(10*np.log10(max(power.mean(), 1e-12))), 5),
                p10_p50_p90_dbfs=np.round([p10, p50, p90], 5).tolist(),
                dynamic_range_p90_minus_p10_db=round(float(p90-p10), 5),
                fraction_frames_above_minus45_dbfs=round(float(np.mean(db >= -45)), 5),
                valid_periodicity_windows=len(correlations),
                median_peak_normalized_autocorrelation=round(float(np.median(correlations)), 5)
                if correlations else None,
                fraction_periodicity_at_least_0_60=round(float(np.mean(np.array(correlations) >= .60)), 5)
                if correlations else None)


def word_annotations(grid, start, stop):
    """Keep the orthographic and romanized word tiers separate, including nonword markers."""
    tiers = re.split(r'item \[\d+\]:', grid.decode('utf-16'))
    selected = []
    for tier in tiers:
        if 'name = "pWord.ortho."' not in tier:
            continue
        rows = re.findall(r'intervals \[\d+\]:\s*xmin = ([.\d]+)\s*xmax = ([.\d]+)\s*text = "([^"]*)"', tier)
        selected.append([dict(start_s=float(lo), stop_s=float(hi), label=word) for lo, hi, word in rows
                         if float(hi) > start/50 and float(lo) < stop/50])
    if len(selected) != 2:
        raise ValueError("expected both Seoul orthographic tiers")
    return selected


def recording(corpus, name, speaker, mode, flags, reference, grid=None):
    family, eligible, spans = runs(mode, flags)
    long_spans = [[int(start), int(stop)] for start, stop in spans if stop-start >= THRESHOLDS[0]]
    row = dict(corpus=corpus, recording=name, speaker=speaker, frames=len(mode),
               audio_tbe_frames=family, eligible_frames=eligible, runs=len(spans),
               runs_at_least_25_frames=long_spans)
    if not len(spans):
        return row
    start, stop = map(int, spans[np.argmax(spans[:, 1]-spans[:, 0])])
    pcm = reference()
    if pcm.shape != (len(mode)*640,) or pcm.dtype != np.int16:
        raise ValueError(f"{name}: 32 kHz decoded PCM length or type mismatch")
    row.update(longest_frames=stop-start, longest_run=[start, stop],
               reference=acoustics(pcm[start*640:stop*640]))
    if grid is not None and long_spans:
        row["word_tiers_on_runs_at_least_25_frames"] = [
            dict(frames=[a, b], tiers=word_annotations(grid, a, b)) for a, b in long_spans
        ]
    return row


def collect(work):
    rows, inputs = [], {}
    def register(path):
        inputs[str(path.relative_to(ROOT))] = digest(path)
        return json.loads(path.read_bytes())

    label_file = DATA/'seoul-speech/label.tgz'
    checked(label_file, LABEL_SHA)
    inputs[str(label_file.relative_to(ROOT))] = LABEL_SHA
    with tarfile.open(label_file) as archive:
        zipped = archive.extractfile("label-TextGrid.zip").read()
    speakers = register(STUDIES/'seoul-spectrum/receipt.json')["speakers"]
    speech = register(STUDIES/'synthesis/receipt.json')
    checked(DECODER, speech["hashes"][str(DECODER.relative_to(ROOT))])
    inputs[str(DECODER.relative_to(ROOT))] = digest(DECODER)
    with ZipFile(BytesIO(zipped)) as labels, TemporaryDirectory(dir=work) as temp:
        for ref in speakers:
            sp, stem = ref['speaker'], ref['recording']
            folder = DATA/'seoul-speech/prepared'/sp
            stream = folder/'speech.192'
            checked(stream, ref['stream_sha256'])
            grid = labels.read(stem+'.TextGrid')
            expected = json.loads((folder/'manifest.json').read_bytes())['label_sha256']
            if sha256(grid).hexdigest() != expected:
                raise ValueError(f"{sp}: TextGrid fingerprint mismatch")
            def decode():
                path = Path(temp)/'stock.pcm'
                subprocess.run([DECODER, '-q', '32', stream, path], check=True, capture_output=True)
                checked(path, ref['decoded_pcm_sha256'])
                return np.fromfile(path, '<i2')
            mode, flags = columns(stream)
            if len(mode) != ref['frames']:
                raise ValueError(f"{sp}: frame count mismatch")
            rows.append(recording("seoul", stem, sp, mode, flags, decode, grid))

    for corpus, folder, pin in [
        ("fleurs", DATA/'speech-generalization/fleurs/training', "korean-training-manifest.json"),
        ("ravdess", DATA/'speech-generalization/extra', "training-manifest.json"),
    ]:
        manifest = register(STUDIES/'speech-generalization'/pin)
        checked(folder/'manifest.json', inputs[str((STUDIES/'speech-generalization'/pin).relative_to(ROOT))])
        for entry in manifest["sources"]:
            archive = folder/entry["npz"]
            checked(archive, entry["sha256"])
            with np.load(archive, allow_pickle=False) as data:
                words = data["direct_octets"]
                if words.shape != (entry['frames'], 33) or words.dtype != np.uint8:
                    raise ValueError(f"{archive}: invalid projected array")
                rows.append(recording(corpus, entry['id'], entry.get('speaker'), words[:, 0], words[:, 5],
                                      lambda: data["pcm"]))

    for ref in speech["folds"]:
        name = ref['target']
        folder = DATA/'issue4-acelp/run1'/name
        checked(folder/'speech.192', ref['stream_sha256'])
        checked(folder/'clean.pcm', ref['pcm_sha256'])
        rows.append(recording("a1_speech", name, None, *columns(folder/'speech.192'),
                              lambda: np.fromfile(folder/'clean.pcm', '<i2')))
    for name in MUSIC:
        ref = register(DATA/'a1-baseline'/(name+'.json'))
        folder = DATA/'observed-acoustics/gsc'
        stream = folder/(name+'.192')
        checked(stream, ref['encoder_stream_sha256'])
        def decode_music():
            with TemporaryDirectory(dir=work) as temp:
                raw = Path(temp)/'stock.pcm'
                subprocess.run([DECODER, '-q', '32', stream, raw], check=True, capture_output=True)
                return np.fromfile(raw, '<i2')
        rows.append(recording("a1_music", name, None, *columns(stream), decode_music))
    return rows, inputs


def summarize(rows):
    groups = {}
    for corpus in dict.fromkeys(row["corpus"] for row in rows):
        cohort = [row for row in rows if row["corpus"] == corpus]
        thresholds = {}
        for threshold in THRESHOLDS:
            qualifying = [r for r in cohort if r.get('longest_frames', 0) >= threshold]
            thresholds[threshold] = dict(runs=sum(sum(b-a >= threshold for a,b in r['runs_at_least_25_frames'])
                                                    for r in qualifying),
                                         recordings=len(qualifying),
                                         documented_subject_ids=sorted({r['speaker'] for r in qualifying if r['speaker']}),
                                         recordings_without_subject_id=sum(r['speaker'] is None for r in qualifying))
        groups[corpus] = dict(recordings=len(cohort), frames=sum(r['frames'] for r in cohort),
                              audio_tbe_frames=sum(r['audio_tbe_frames'] for r in cohort),
                              eligible_frames=sum(r['eligible_frames'] for r in cohort),
                              eligible_runs=sum(r['runs'] for r in cohort),
                              recordings_with_eligible_frames=sum(r['eligible_frames']>0 for r in cohort),
                              longest_frames=max(r.get('longest_frames',0) for r in cohort), thresholds=thresholds)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=SCRATCH)
    parser.add_argument('--output', type=Path, default=HERE/'coverage.json')
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    rows, inputs = collect(args.work)
    detailed = args.work/'coverage-by-recording.json'
    detailed.write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n')
    selected = [r for r in rows if r.get('longest_frames',0)>=25]
    result = dict(method="Per-recording strict noisy AUDIO/TBE census. Frame rate 50 Hz. "
                         "Frame ranges are zero-based and half-open, with no joins across source boundaries. "
                         "Eligibility uses direct octet 0 in 0x68..0x6b, octet 5 high bit set, "
                         "and pitch-band index (octet 5 >> 3) & 15 from 1 through 10.",
                  diagnostics="Earliest longest run per recording. Full-history stock 32 kHz PCM. "
                              "20 ms RMS in dBFS relative to full-scale 1 with a -120 dBFS floor. "
                              "Downsample the isolated run to 8 kHz using scipy.signal.resample_poly. "
                              "Within each complete 40 ms window at 20 ms hops, maximize mean-removed "
                              "lagged normalized autocorrelation across integer lags 20..100 (80..400 Hz). "
                              "Exclude zero-variance windows. Energy and periodicity alone do not identify words.",
                  source_scope="Sixteen Seoul interview subjects, FLEURS Korean dev training subset with "
                               "no speaker IDs, 24 RAVDESS English actors (576 selected filenames with one "
                               "same-actor duplicate recording), four A1 LibriVox development readings, "
                               "and three A1 music recordings (Brahms, Fishin with vocals, Vibe Ace). "
                               "Seoul subject IDs label recordings; interviewer and vocal-noise labels "
                               "can occur during an excerpt. Other corpus recording labels lack within-run timing.",
                  inputs=inputs, cohorts=summarize(rows), source_longest_runs_at_least_half_second=selected,
                  all_recording_diagnostics=dict(file=detailed.name, sha256=digest(detailed)))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')


if __name__ == '__main__':
    main()
