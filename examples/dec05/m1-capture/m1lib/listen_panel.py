"""Development-truth panel streams, normative panel lists, UT5 regeneration, and panel clip renderer
(LISTEN-SESSION-SPEC.md sections 3.3, 4.2, 5.1, 5.2, 5.3, 13.2 UT5, 13.3).

All EVS decodes run `work/evs_gcc_independent/EVS_dec -q -no_delay_cmp 32` directly (NEVER keyed_listen.decode).
No registered data is read. Importing this module has no side effects and reads no files until a function is called.
"""
import csv
from dataclasses import dataclass
import io
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from . import contract
from . import listen_audio as LA
from . import listen_constants as K
from . import listen_pins as LP
from . import listen_select as LS

SEED = K.SEED
Q_R = 0.90
Q_S_PILOT = 0.80
FLOOR_R_TAG = 42
PILOT_FLOOR_R_TAG = 43
PILOT_FLOOR_SDEV_TAG = 44
ATTEMPT2_FLOOR_R_TAG = 45

MIN_MUSIC_SHARE = 0.95
MIN_ACTIVE_SHARE = 0.90
START_FIRST_GROUP = 5
START_STRIDE_GROUPS = 10

ATTEMPT2_PANEL_FRESH = 9
ATTEMPT2_LABEL = 'memory-assisted: 1 of 10 panel windows were heard in the pilot'

PANEL_SOURCES = (
    ('nov27', 'work/phase1/streams/eval/nov27-programme.npz'),
    ('seashore', 'work/phase1/streams/eval/wangjaesan-02-seashore.npz'),
    ('happy', 'work/phase1/streams/prior/wjs-01-happy-country.npz'),
    ('well', 'work/phase1/streams/prior/wjs-07-wellside.npz'),
)

# Section 5.1 normative registered panel (index, id, source, start_group)
PANEL_REGISTERED = (
    (0, 'pw00', 'nov27', 5),
    (1, 'pw01', 'seashore', 5),
    (2, 'pw02', 'happy', 5),
    (3, 'pw03', 'well', 5),
    (4, 'pw04', 'nov27', 15),
    (5, 'pw05', 'seashore', 25),
    (6, 'pw06', 'happy', 15),
    (7, 'pw07', 'well', 15),
    (8, 'pw08', 'seashore', 35),
    (9, 'pw09', 'happy', 25),
)

# Section 5.2 normative pilot panel (index, id, source, start_group)
PANEL_PILOT = (
    (0, 'pp00', 'seashore', 115),
    (1, 'pp01', 'happy', 85),
    (2, 'pp02', 'well', 85),
    (3, 'pp03', 'seashore', 105),
    (4, 'pp04', 'happy', 75),
    (5, 'pp05', 'well', 75),
    (6, 'pp06', 'seashore', 95),
    (7, 'pp07', 'happy', 65),
    (8, 'pp08', 'well', 65),
    (9, 'pp09', 'seashore', 85),
    (10, 'pp10', 'happy', 55),
    (11, 'pp11', 'well', 55),
)

# Section 5.3 normative attempt-2 panel (index, id, source, start_group, heard_before)
PANEL_ATTEMPT2 = (
    (0, 'pa00', 'seashore', 15, False),
    (1, 'pa01', 'happy', 35, False),
    (2, 'pa02', 'well', 25, False),
    (3, 'pa03', 'seashore', 45, False),
    (4, 'pa04', 'well', 35, False),
    (5, 'pa05', 'seashore', 55, False),
    (6, 'pa06', 'well', 45, False),
    (7, 'pa07', 'seashore', 65, False),
    (8, 'pa08', 'seashore', 75, False),
    (9, 'pa09', 'seashore', 115, True),
)

PANEL_CSV_FIELDS = (
    'index', 'source', 'source_index', 'start_group', 'ref_rms_dbfs', 'sdev_rms_dbfs',
    'floor_rms_dbfs', 'lsd_sdev_db', 'lsd_floor_db', 'floor_kept_slots_in_window',
    'rail_ref', 'rail_sdev', 'rail_floor',
)
ATTEMPT2_CSV_FIELDS = PANEL_CSV_FIELDS + ('origin',)
PILOT_FLOORSDEV_CSV_FIELDS = (
    'index', 'source', 'start_group', 'q', 'level_vs_sdev_db', 'lsd_vs_sdev_db',
    'kept_slots_in_window', 'rail',
)


def _write_g192_fn(repo_root):
    sdir = str((Path(repo_root) / 'scripts').resolve())
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    from group_key_audit import write_g192
    return write_g192


def decode_evs(frames, keep, *, evs_dec=None, repo_root=None, tmp_dir=None, run_env=None):
    """Run stock EVS_dec -q -no_delay_cmp 32 directly (NEVER keyed_listen.decode, 3.3). Returns int16 PCM."""
    frames = np.asarray(frames, dtype=np.uint8)
    keep = np.asarray(keep, dtype=bool)
    if frames.ndim != 2 or frames.shape[1] != 33 or keep.shape != (frames.shape[0],):
        raise ValueError('frames %r and keep %r mismatch' % (frames.shape, keep.shape))
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[4]
    dec_path = Path(evs_dec) if evs_dec is not None else root / LP.EVS_DEC_REL
    if not dec_path.is_file():
        raise FileNotFoundError('EVS_dec missing: %s' % dec_path)
    write_g192 = _write_g192_fn(root)
    env = LP.deterministic_env() if run_env is None else run_env
    td_parent = str(tmp_dir) if tmp_dir is not None else None
    if td_parent is not None:
        Path(td_parent).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=td_parent) as td:
        td_p = Path(td)
        stream_p = td_p / 'stream.192'
        raw_p = td_p / 'out.raw'
        write_g192(str(stream_p), frames, keep)
        proc = subprocess.run(
            [str(dec_path), '-q', '-no_delay_cmp', str(LA.SAMPLE_RATE // 1000), str(stream_p), str(raw_p)],
            cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError('EVS_dec failed (%d): %s' % (proc.returncode, proc.stderr.decode('utf-8', 'replace')))
        pcm = np.fromfile(raw_p, dtype='<i2')
    want = int(frames.shape[0]) * LA.FRAME_SAMPLES
    if pcm.size != want:
        raise LS.BuildCheckFailed('B6', {'what': 'EVS_dec output sample count mismatch', 'got': int(pcm.size), 'want': want})
    return pcm


def _rms_db_panel(x):
    arr = np.asarray(x, dtype=np.float64)
    return float(20.0 * np.log10(np.sqrt(np.mean(arr ** 2)) + 1e-12) - 20.0 * np.log10(32768.0))


def eligible_starts(frames, ref_pcm):
    """5.1 candidate window rule: start groups g = 5, 15, ... with music >= 0.95 and ref active >= 0.90."""
    n_groups = len(frames) // K.SLOTS_PER_GROUP
    elig = []
    for g in range(START_FIRST_GROUP, n_groups - K.WG + 1, START_STRIDE_GROUPS):
        fr = frames[g * K.SLOTS_PER_GROUP:(g + K.WG) * K.SLOTS_PER_GROUP]
        music = float((fr[:, 0] >= 0xF8).mean())
        a = g * K.SAMPLES_PER_GROUP
        b = (g + K.WG) * K.SAMPLES_PER_GROUP
        x = ref_pcm[a:b].astype(np.float64).reshape(-1, LA.FRAME_SAMPLES)
        act = float(((x ** 2).sum(axis=1) > LA.ACTIVE_ENERGY_THR).mean())
        if music >= MIN_MUSIC_SHARE and act >= MIN_ACTIVE_SHARE:
            elig.append(g)
    return elig


def _cached_decode(frames, keep, *, key_parts, decoder_fn, cache_dir):
    if cache_dir is not None:
        cd = Path(cache_dir)
        cd.mkdir(parents=True, exist_ok=True)
        tag = '_'.join(str(p) for p in key_parts)
        cpath = cd / ('%s.npy' % tag)
        if cpath.is_file():
            arr = np.load(cpath, allow_pickle=False)
            if arr.dtype == np.int16 and arr.size == len(frames) * LA.FRAME_SAMPLES:
                return arr
        arr = np.asarray(decoder_fn(frames, keep), dtype=np.int16)
        tmp_p = cd / ('%s.tmp.%d.npy' % (tag, id(arr)))
        with open(tmp_p, 'wb') as fh:
            np.save(fh, arr, allow_pickle=False)
        tmp_p.replace(cpath)
        return arr
    return np.asarray(decoder_fn(frames, keep), dtype=np.int16)


@dataclass
class PanelSource:
    index: int
    name: str
    relpath: str
    sha256: str
    frames: np.ndarray
    n_groups: int
    ref: np.ndarray
    sdev: np.ndarray
    elig: list


def load_panel_sources(repo_root, *, decoder_fn=None, evs_dec=None, cache_dir=None, compute_elig=True):
    """Load the four pinned panel streams and decode whole-stream REF and S_dev (optional disk cache)."""
    repo_root = Path(repo_root)
    dec_path = Path(evs_dec) if evs_dec is not None else repo_root / LP.EVS_DEC_REL
    dec_sha = contract.sha256_file(dec_path)[:16] if decoder_fn is None and dec_path.is_file() else 'stub'
    dec = decoder_fn or (lambda fr, kp: decode_evs(fr, kp, evs_dec=dec_path, repo_root=repo_root))
    out = []
    for idx, (name, rel) in enumerate(PANEL_SOURCES):
        fp = repo_root / rel
        if not fp.is_file():
            raise FileNotFoundError('panel stream missing: %s' % fp)
        f_sha = contract.sha256_file(fp)
        with np.load(fp, allow_pickle=False) as z:
            frames = np.array(z['frames'], dtype=np.uint8)
        n_groups = int(frames.shape[0] // K.SLOTS_PER_GROUP)
        ref = _cached_decode(
            frames, np.ones(frames.shape[0], dtype=bool),
            key_parts=(name, f_sha[:16], dec_sha, 'ref'), decoder_fn=dec, cache_dir=cache_dir,
        )
        sdev = _cached_decode(
            frames, (np.arange(frames.shape[0]) % 4) == 0,
            key_parts=(name, f_sha[:16], dec_sha, 'sdev'), decoder_fn=dec, cache_dir=cache_dir,
        )
        elig = eligible_starts(frames, ref) if compute_elig else []
        out.append(PanelSource(idx, name, rel, f_sha, frames, n_groups, ref, sdev, elig))
    return out


def _eval_panel_candidate(src, start_group, panel_index, seed_tag, *, q_r, decoder_fn, cache_dir, dec_sha):
    rng = np.random.default_rng([SEED, int(seed_tag), int(panel_index)])
    keep = rng.random(src.frames.shape[0]) >= float(q_r)
    flo = _cached_decode(
        src.frames, keep,
        key_parts=(src.name, src.sha256[:16], dec_sha, 'flo_r_t%d_i%d_q%s' % (seed_tag, panel_index, q_r)),
        decoder_fn=decoder_fn, cache_dir=cache_dir,
    )
    a = int(start_group) * K.SAMPLES_PER_GROUP
    b = (int(start_group) + K.WG) * K.SAMPLES_PER_GROUP
    R = src.ref[a:b]
    Sd = src.sdev[a:b]
    F = flo[a:b]
    rl = (LA.rail_count(R), LA.rail_count(Sd), LA.rail_count(F))
    kept_slots = int(keep[start_group * K.SLOTS_PER_GROUP:(start_group + K.WG) * K.SLOTS_PER_GROUP].sum())
    return R, Sd, F, rl, kept_slots


def _panel_row(index, src, g, R, Sd, F, rl, kept_slots):
    return {
        'index': int(index),
        'source': src.name,
        'source_index': int(src.index),
        'start_group': int(g),
        'ref_rms_dbfs': round(_rms_db_panel(R), 2),
        'sdev_rms_dbfs': round(_rms_db_panel(Sd), 2),
        'floor_rms_dbfs': round(_rms_db_panel(F), 2),
        'lsd_sdev_db': round(float(LA.lsd(Sd, R)), 2),
        'lsd_floor_db': round(float(LA.lsd(F, R)), 2),
        'floor_kept_slots_in_window': int(kept_slots),
        'rail_ref': int(rl[0]),
        'rail_sdev': int(rl[1]),
        'rail_floor': int(rl[2]),
    }


def regenerate_panel(sources, order_sources, from_end, count, seed_tag, *, q_r=Q_R,
                     decoder_fn=None, evs_dec=None, repo_root=None, cache_dir=None, elig_lists=None):
    """Regenerate registered (5.1) or pilot (5.2) panel rows and rail skips (UT5)."""
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[4]
    dec_path = Path(evs_dec) if evs_dec is not None else root / LP.EVS_DEC_REL
    dec_sha = contract.sha256_file(dec_path)[:16] if decoder_fn is None and dec_path.is_file() else 'stub'
    dec = decoder_fn or (lambda fr, kp: decode_evs(fr, kp, evs_dec=dec_path, repo_root=root))

    cursors = {s: 0 for s in order_sources}
    panel = []
    skipped = []
    while len(panel) < count:
        progressed = False
        for s in order_sources:
            if len(panel) >= count:
                break
            src = sources[s]
            base_lst = elig_lists[s] if elig_lists is not None else src.elig
            lst = list(reversed(base_lst)) if from_end else list(base_lst)
            while cursors[s] < len(lst):
                g = lst[cursors[s]]
                cursors[s] += 1
                progressed = True
                i = len(panel)
                R, Sd, F, rl, kept = _eval_panel_candidate(
                    src, g, i, seed_tag, q_r=q_r, decoder_fn=dec, cache_dir=cache_dir, dec_sha=dec_sha,
                )
                if sum(rl) > 0:
                    skipped.append((i, src.name, g, rl))
                    continue
                panel.append(_panel_row(i, src, g, R, Sd, F, rl, kept))
                break
        if not progressed:
            break
    return panel, skipped


def regenerate_attempt2(sources, reg_rows, pilot_rows, *, seed_tag=ATTEMPT2_FLOOR_R_TAG, q_r=Q_R,
                        decoder_fn=None, evs_dec=None, repo_root=None, cache_dir=None):
    """Regenerate follow-up (attempt 2) validity panel of 5.3 including fresh starts, rail skips and pilot fallback."""
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[4]
    dec_path = Path(evs_dec) if evs_dec is not None else root / LP.EVS_DEC_REL
    dec_sha = contract.sha256_file(dec_path)[:16] if decoder_fn is None and dec_path.is_file() else 'stub'
    dec = decoder_fn or (lambda fr, kp: decode_evs(fr, kp, evs_dec=dec_path, repo_root=root))

    used_pairs = {(r['source'], int(r['start_group'])) for r in reg_rows} | {
        (r['source'], int(r['start_group'])) for r in pilot_rows
    }
    fresh_eligs = {s.index: [g for g in s.elig if (s.name, g) not in used_pairs] for s in sources}
    panel, skipped = regenerate_panel(
        sources, [0, 1, 2, 3], False, 10, seed_tag, q_r=q_r, decoder_fn=dec, evs_dec=dec_path,
        repo_root=root, cache_dir=cache_dir, elig_lists=fresh_eligs,
    )
    for p in panel:
        p['origin'] = 'fresh'

    by_name = {s.name: s for s in sources}
    fallback = [('pilot', (r['source'], int(r['start_group']))) for r in pilot_rows] + [
        ('registered', (r['source'], int(r['start_group']))) for r in reg_rows
    ]
    fb_skipped = []
    for origin, (name, g) in fallback:
        if len(panel) >= 10:
            break
        src = by_name[name]
        i = len(panel)
        R, Sd, F, rl, kept = _eval_panel_candidate(
            src, g, i, seed_tag, q_r=q_r, decoder_fn=dec, cache_dir=cache_dir, dec_sha=dec_sha,
        )
        if sum(rl) > 0:
            fb_skipped.append((i, name, g, rl, origin))
            continue
        row = _panel_row(i, src, g, R, Sd, F, rl, kept)
        row['origin'] = origin
        panel.append(row)
    return panel, skipped, fb_skipped


def regenerate_pilot_floor_sdev(sources, pilot_rows, *, qs=(0.8, 0.5), seed_tag=PILOT_FLOOR_SDEV_TAG,
                                decoder_fn=None, evs_dec=None, repo_root=None, cache_dir=None):
    """Regenerate pilot FLOOR(S_dev) metrics table at Q in (0.8, 0.5) (13.3)."""
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[4]
    dec_path = Path(evs_dec) if evs_dec is not None else root / LP.EVS_DEC_REL
    dec_sha = contract.sha256_file(dec_path)[:16] if decoder_fn is None and dec_path.is_file() else 'stub'
    dec = decoder_fn or (lambda fr, kp: decode_evs(fr, kp, evs_dec=dec_path, repo_root=root))

    by_name = {s.name: s for s in sources}
    rows = []
    for r in pilot_rows:
        i = int(r['index'])
        name = r['source']
        g = int(r['start_group'])
        src = by_name[name]
        sd_keep = (np.arange(src.frames.shape[0]) % 4) == 0
        a = g * K.SAMPLES_PER_GROUP
        b = (g + K.WG) * K.SAMPLES_PER_GROUP
        for q in qs:
            rng = np.random.default_rng([SEED, int(seed_tag), i])
            keep = sd_keep & (rng.random(src.frames.shape[0]) >= float(q))
            flo = _cached_decode(
                src.frames, keep,
                key_parts=(src.name, src.sha256[:16], dec_sha, 'flo_sdev_t%d_i%d_q%s' % (seed_tag, i, q)),
                decoder_fn=dec, cache_dir=cache_dir,
            )
            F = flo[a:b]
            Sd = src.sdev[a:b]
            rows.append({
                'index': i,
                'source': name,
                'start_group': g,
                'q': float(q),
                'level_vs_sdev_db': round(_rms_db_panel(F) - _rms_db_panel(Sd), 2),
                'lsd_vs_sdev_db': round(float(LA.lsd(F, Sd)), 2),
                'kept_slots_in_window': int(keep[g * K.SLOTS_PER_GROUP:(g + K.WG) * K.SLOTS_PER_GROUP].sum()),
                'rail': LA.rail_count(F),
            })
    return rows


def format_panel_csv(rows, fieldnames):
    """Serialize panel rows to exact ASCII LF CSV matching fixture format."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(fieldnames), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


# ----------------------------------------------------------------------------------------------------------------
# Normative panel clip renderer (5.1, 5.2, 5.3, 13.3, B5)
# ----------------------------------------------------------------------------------------------------------------
def render_panel_clips(repo_root, which='registered', *, q_r=Q_R, q_s=Q_S_PILOT,
                       decoder_fn=None, evs_dec=None, cache_dir=None):
    """Render cut int16 clips (307,200 samples each) for the normative panel ('registered', 'pilot', or 'attempt2').
    Verifies zero pre-dither rail samples (B5). Returns list of dicts ready for kit building in Unit 8c."""
    root = Path(repo_root)
    dec_path = Path(evs_dec) if evs_dec is not None else root / LP.EVS_DEC_REL
    dec_sha = contract.sha256_file(dec_path)[:16] if decoder_fn is None and dec_path.is_file() else 'stub'
    dec = decoder_fn or (lambda fr, kp: decode_evs(fr, kp, evs_dec=dec_path, repo_root=root))

    if which == 'registered':
        entries = [(idx, wid, src, g, False) for idx, wid, src, g in PANEL_REGISTERED]
        r_tag = FLOOR_R_TAG
    elif which == 'pilot':
        entries = [(idx, wid, src, g, False) for idx, wid, src, g in PANEL_PILOT]
        r_tag = PILOT_FLOOR_R_TAG
    elif which == 'attempt2':
        entries = list(PANEL_ATTEMPT2)
        r_tag = ATTEMPT2_FLOOR_R_TAG
    else:
        raise ValueError('unknown panel list %r' % (which,))

    sources = load_panel_sources(root, decoder_fn=dec, evs_dec=dec_path, cache_dir=cache_dir, compute_elig=False)
    by_name = {s.name: s for s in sources}
    clips = []
    for idx, wid, name, g, heard_before in entries:
        src = by_name[name]
        R, Sd, F, rl, _kept = _eval_panel_candidate(
            src, g, idx, r_tag, q_r=q_r, decoder_fn=dec, cache_dir=cache_dir, dec_sha=dec_sha,
        )
        if sum(rl) > 0:
            raise LS.BuildCheckFailed('B5', {
                'what': 'rail sample in normative panel clip',
                'panel': which, 'id': wid, 'rail': rl,
            })
        item = {
            'index': int(idx),
            'id': wid,
            'source': name,
            'source_relpath': src.relpath,
            'source_sha256': src.sha256,
            'start_group': int(g),
            'q_r': float(q_r),
            'heard_before': bool(heard_before),
            'ref': R.copy(),
            'sdev': Sd.copy(),
            'floor_r': F.copy(),
        }
        if which == 'pilot':
            sd_keep = (np.arange(src.frames.shape[0]) % 4) == 0
            rng_s = np.random.default_rng([SEED, PILOT_FLOOR_SDEV_TAG, int(idx)])
            keep_fs = sd_keep & (rng_s.random(src.frames.shape[0]) >= float(q_s))
            fsd = _cached_decode(
                src.frames, keep_fs,
                key_parts=(src.name, src.sha256[:16], dec_sha, 'flo_sdev_t%d_i%d_q%s' % (PILOT_FLOOR_SDEV_TAG, idx, q_s)),
                decoder_fn=dec, cache_dir=cache_dir,
            )
            a = int(g) * K.SAMPLES_PER_GROUP
            b = (int(g) + K.WG) * K.SAMPLES_PER_GROUP
            fsd_clip = fsd[a:b]
            if LA.has_rail(fsd_clip):
                raise LS.BuildCheckFailed('B5', {'what': 'rail sample in pilot FLOOR(S_dev)', 'id': wid})
            item['floor_sdev'] = fsd_clip.copy()
        clips.append(item)
    return clips
