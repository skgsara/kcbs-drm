#!/usr/bin/env python3
"""Download, level and EVS-encode the development music for the H3 pilot (issue #6, role-1 HQ envelope).

    work/venv311/bin/python -I examples/dec03/h3/prepare_music.py [--out work/h3/syn] [--downloads work/h3/downloads]
    work/venv311/bin/python -I examples/dec03/h3/prepare_music.py --census-only

Development data only; nothing here is registered or held out.

Sources (listed by name, never globbed):
  syn-dev  the four MUSIC sources of scripts/build_mask_benchmark.py SOURCES with split 'syn-dev', with their
           pinned URLs and SHA-256. Not nov27-programme (spent) and not the LibriVox speech sources.
  prior    the five Wangjaesan album tracks of scripts/mask_method_params.py TRAIN_SOURCES (music; the two
           LibriVox entries there are speech and are skipped). TRAIN_SOURCES has no hashes, so the download
           SHA-256 are pinned here from the training-stream receipt committed in
           examples/nov28/blind-mask-benchmark/method-panel/params.freeze.json (training_streams[*].sha256).
Together these are the consult memo's "ten round-2 sources" (its development data role) less nov27-programme.
No source of any other split is read; the guard in sources() only compares names and URLs against them.

Processing is that of examples/nov30/common/prepare_streams.py: fetch into a new empty directory with the
pinned SHA-256 checked, bmb.pcm_32k (FFmpeg, mono 32 kHz, the source's excerpt), bmb.normalise (-20 dBFS RMS,
peak at most -1 dBFS), bmb.encode (stock EVS_cod -q -max_band SWB 13200 32), then one stock decode
(EVS_dec -q 32) for clean_pcm. The only difference is fetch(): it is bmb.fetch with a generic User-Agent;
the bytes are the same, as the pinned hash shows.

Writes OUT/<name>.npz (frames N x 33 uint8, input_pcm and clean_pcm int16 at 32 kHz, same layout and member
order as prepare_streams.py), OUT/receipt.json (URLs, download and npz hashes, durations, gain, tools) and
OUT/census.json (mode-octet census per stream and per role). Downloads go to DOWNLOADS/<name>/ (untrusted:
read only by FFmpeg and the hash).

Mode-octet classes (word octet 0; examples/dec03/hq-stage0/README.md):
  0xF8  HQ, class NORMAL or TRANSIENT by the class low bit = payload bit 0 = top bit of word octet 1 (j0)
  0xF9  HQ HARMONIC (class 3, HVQ, is never written at 13.2 kb/s; counted as a check)
  0xFA  HQ, ACELP->HQ switch frame (class at word bits 8-9); 0xFB the same with the ACELP length bit set
  0xFC-0xFF  TCX20;  everything else ACELP (family from bmb.mode_family)
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
import build_mask_benchmark as bmb  # noqa: E402
import mask_method_params as mmp  # noqa: E402

FORMAT = 'kcbs-h3-dev-music/1'
DEFAULT_OUT = 'work/h3/syn'
DEFAULT_DOWNLOADS = 'work/h3/downloads'
USER_AGENT = 'audio-fetch/1'
RATE = 32000
FRAME = 640

SYN_DEV_MUSIC = ('wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin')
PRIOR_MUSIC = ('wjs-01-happy-country', 'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage',
               'wjs-13-cuckoos')
PRIOR_CONTENT = 'music (DPRK light music, same album as wangjaesan-02-seashore)'
# Download SHA-256 of the prior tracks: params.freeze.json training_streams[*].sha256 (see the docstring).
PRIOR_SHA256 = {
    'wjs-01-happy-country': 'e715575d0145ba049accf472dd4b937a926b41174430a3b05d512fa9e4d20715',
    'wjs-04-merry-laughter': '7159d12b8acbbd58cf6cf2ae167dad0f822fafb6d8635d43bc08660b460713ee',
    'wjs-07-wellside': 'db9e2cc7a4afbb651237168eae8c21b5391bdc0adccbb5b5351543c211add770',
    'wjs-10-return-voyage': '02bf20952539546a72f4c0f0202e28d81b988e70464f2d2e67b32522e984d357',
    'wjs-13-cuckoos': 'bbf56139ed6f0691926f4c8969862455749e5b5ce0584bde2ed5730399afd637',
}
# File SHA-256 of the same streams as built by examples/nov30/common/prepare_streams.py on November 30
# (examples/dec01/a3s-fill/scripts/fill_lib.py SOURCE_SHA256 and CODECHECK_PRIOR_SHA256). Compared, not
# required: a match means this build is byte-identical to that one.
EARLIER_NPZ_SHA256 = {
    'librosa-brahms': 'e06838c0f9f5f6b15b6cc74db8b98a5475eb2dcb983996cd2aac7907025c93be',
    'librosa-fishin': '7da4d3521b3e3c35ef91959aaba56657422cb471dc6fd35b1d5a4b731a7f8413',
    'librosa-vibeace': '728e35f586e51a2ae77d3229854f6dfa30ee580436f8b564cb081e0e171b6476',
    'wangjaesan-02-seashore': 'fb2e422cea76e439e5fea79f0954b8acb1cc3bc34d8c81d98830721719d4f12d',
    'wjs-01-happy-country': '1b16350767c42c486ac11162e40c7e71a56d83017c442daccee3b1191e4a2cbf',
}
# KCBS DEV broadcasts for comparison (task brief): 0xF8 share per role.
KCBS_DEV_F8_PER_ROLE = (27.0, 34.0)

CLASSES = ('F8 NORMAL', 'F8 TRANSIENT', 'F9 HARMONIC', 'F9 class3', 'FA switch', 'FB switch', 'TCX20', 'ACELP')
HQ_CLASSES = CLASSES[:6]
H3_MODE_CLASSES = ('F8 NORMAL', 'F9 HARMONIC')     # the hook's eligibility rules 1 and 3


def rel(path):
    return bmb.rel(path)


def sources():
    """The nine music sources, syn-dev first. Other splits' entries are only compared, never returned."""
    by_name = {s['name']: s for s in bmb.SOURCES if s['name'] in SYN_DEV_MUSIC}
    chosen = []
    for name in SYN_DEV_MUSIC:
        s = by_name[name]
        assert s['split'] == 'syn-dev' and s['kind'] == 'url' and s['content'].startswith('music'), name
        assert s.get('sha256'), name
        chosen.append(dict(s, pool='syn-dev'))
    prior = {s['name']: s for s in mmp.TRAIN_SOURCES}
    for name in PRIOR_MUSIC:
        chosen.append(dict(prior[name], pool='prior', kind='url', content=PRIOR_CONTENT, sha256=PRIOR_SHA256[name],
                           licence='archive.org upload, no licence stated; local research use only'))
    other = [s for s in bmb.SOURCES if s['split'] != 'syn-dev']
    names, urls = {s['name'] for s in other}, {s.get('url') for s in other}
    for s in chosen:
        assert s['name'] not in names and s['url'] not in urls, 'a chosen source collides with another split'
        assert 'nov27' not in s['name'] and 'librivox' not in s['url'], s['name']
    return chosen


def fetch(src, directory):
    """bmb.fetch with a generic User-Agent: new empty directory, file named after the URL, pinned SHA-256."""
    directory.mkdir(parents=True, exist_ok=False)
    target = directory/urllib.parse.unquote(src['url'].rsplit('/', 1)[1])
    request = urllib.request.Request(src['url'], headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=300) as response, open(target, 'wb') as f:
        shutil.copyfileobj(response, f)
    digest = bmb.sha256_file(target)
    if digest != src['sha256']:
        raise RuntimeError(f"{src['name']}: SHA-256 {digest} does not match pinned {src['sha256']}")
    return target


def tools():
    ffmpeg = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True).stdout.splitlines()
    return dict(evs_cod=dict(path=rel(bmb.EVS_COD), sha256=bmb.sha256_file(bmb.EVS_COD)),
                evs_dec=dict(path=rel(bmb.EVS_DEC), sha256=bmb.sha256_file(bmb.EVS_DEC)),
                encoder_options=bmb.ENCODER_OPTIONS, decoder_options=['-q', '32'],
                target_dbfs=bmb.TARGET_DBFS, peak_dbfs=bmb.PEAK_DBFS,
                ffmpeg=ffmpeg[0] if ffmpeg else None, python=platform.python_version(), numpy=np.__version__,
                script=dict(path=rel(__file__), sha256=bmb.sha256_file(__file__)), git_head=bmb.git_head())


def prepare(src, out, downloads):
    """Build OUT/<name>.npz if missing and return the receipt row."""
    name = src['name']
    target = out/(name + '.npz')
    download = downloads/name
    existing = sorted(download.glob('*')) if download.exists() else []
    path = existing[0] if existing else fetch(src, download)
    digest = bmb.sha256_file(path)
    if digest != src['sha256']:
        raise RuntimeError(f'{name}: {rel(path)} does not match the pinned SHA-256; delete {rel(download)}')
    pcm, gain_db = bmb.normalise(bmb.pcm_32k(path, src.get('start'), src.get('seconds')))
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            tmp = Path(tmp)
            frames, stream = bmb.encode(pcm, tmp, name)
            raw = tmp/'clean.raw'
            subprocess.run([str(bmb.EVS_DEC), '-q', '32', str(stream), str(raw)], check=True, capture_output=True)
            clean = np.fromfile(raw, '<i2')
            np.savez_compressed(tmp/'stream.npz', frames=frames, input_pcm=pcm, clean_pcm=clean)
            os.replace(tmp/'stream.npz', target)
    with np.load(target, allow_pickle=False) as d:
        frames, input_pcm, clean = d['frames'], d['input_pcm'], d['clean_pcm']
    if not np.array_equal(input_pcm, pcm):
        raise RuntimeError(f'{name}: stored input_pcm differs from a fresh FFmpeg decode of the download')
    assert frames.dtype == np.uint8 and frames.shape[1] == 33 and len(clean) == FRAME*len(frames), name
    npz_sha = bmb.sha256_file(target)
    earlier = EARLIER_NPZ_SHA256.get(name)
    return dict(pool=src['pool'], name=name, content=src['content'], licence=src.get('licence'), url=src['url'],
                excerpt=dict(start=src.get('start'), seconds=src.get('seconds')),
                download=dict(path=rel(path), bytes=path.stat().st_size, sha256=digest, pinned_sha256=src['sha256']),
                input_seconds=round(len(input_pcm)/RATE, 3), frames=int(len(frames)), groups=int(len(frames)//60),
                stream_seconds=round(len(frames)*0.02, 2), gain_db=round(float(gain_db), 2),
                input_rms_dbfs=round(float(20*np.log10(np.sqrt(np.mean(input_pcm.astype(float)**2))/32768)), 2),
                input_peak=int(np.max(np.abs(input_pcm.astype(np.int32)))),
                npz=dict(path=rel(target), sha256=npz_sha, content_sha256=bmb.npz_content_sha256(target)),
                earlier_build_npz_sha256=earlier, matches_earlier_build=(npz_sha == earlier) if earlier else None)


def classify(frames):
    """Mode-octet class of each word (see the module docstring)."""
    m, low = frames[:, 0], frames[:, 1] >> 7
    cls = np.full(len(m), 'ACELP', dtype=object)
    cls[m >= 0xFC] = 'TCX20'
    cls[(m == 0xF8) & (low == 0)] = 'F8 NORMAL'
    cls[(m == 0xF8) & (low == 1)] = 'F8 TRANSIENT'
    cls[(m == 0xF9) & (low == 0)] = 'F9 HARMONIC'
    cls[(m == 0xF9) & (low == 1)] = 'F9 class3'
    cls[m == 0xFA] = 'FA switch'
    cls[m == 0xFB] = 'FB switch'
    return cls


def pct(n, d):
    return round(100.0*n/d, 2) if d else None


def class_counts(cls):
    c = Counter(cls)
    n = len(cls)
    return dict(n=int(n), counts={k: int(c.get(k, 0)) for k in CLASSES},
                percent={k: pct(c.get(k, 0), n) for k in CLASSES})


def census(frames):
    n = len(frames)
    cls = classify(frames)
    role = np.arange(n) % 4
    hq = np.isin(cls, HQ_CLASSES)
    acelp = cls == 'ACELP'
    mode_ok = np.isin(cls, H3_MODE_CLASSES)
    prev_hq = np.r_[False, hq[:-1]]
    prev_acelp = np.r_[False, acelp[:-1]]
    r1 = role == 1
    fa = cls == 'FA switch'
    g = n//60
    r1_elig_groups = (mode_ok & prev_hq & r1)[:60*g].reshape(g, 60).sum(1) if g else np.zeros(0, int)
    return dict(
        frames=int(n), groups=int(g),
        all=class_counts(cls),
        roles={str(r): class_counts(cls[role == r]) for r in range(4)},
        f8_percent_per_role=[pct(int((frames[role == r, 0] == 0xF8).sum()), int((role == r).sum())) for r in range(4)],
        acelp_families=dict(Counter(bmb.mode_family(int(x)) for x in frames[acelp, 0]).most_common()),
        fa_class_bits_8_9=dict(Counter(int(x) for x in (frames[fa, 1] >> 6) & 3).most_common()),
        fa_after_acelp=dict(n=int(fa.sum()), after_acelp=int((fa & prev_acelp).sum())),
        acelp_to_hq_without_fa=int((prev_acelp & np.isin(cls, ('F8 NORMAL', 'F8 TRANSIENT', 'F9 HARMONIC'))).sum()),
        role1=dict(
            n=int(r1.sum()),
            hq_percent=pct(int((hq & r1).sum()), int(r1.sum())),
            f8_percent=pct(int((frames[:, 0] == 0xF8)[r1].sum()), int(r1.sum())),
            h3_mode_eligible_percent=pct(int((mode_ok & r1).sum()), int(r1.sum())),
            h3_mode_eligible_after_hq_role0_percent=pct(int((mode_ok & prev_hq & r1).sum()), int(r1.sum())),
            h3_mode_eligible_after_hq_role0=int((mode_ok & prev_hq & r1).sum()),
            hq_words_after_non_hq_role0=int((hq & ~prev_hq & r1).sum()),
            groups_with_candidate_percent=pct(int((r1_elig_groups > 0).sum()), g),
            candidates_per_group_mean=round(float(r1_elig_groups.mean()), 2) if g else None),
    )


def table(rows, cen):
    head = (f"{'source':24} {'pool':7} {'in s':>6} {'frames':>6} {'grp':>4} {'gain':>6} | {'F8N%':>5} {'F8T%':>5} "
            f"{'F9%':>5} {'FA%':>5} {'TCX%':>5} {'ACELP%':>6} | {'F8% r0/r1/r2/r3':>23} | {'r1 HQ%':>6} "
            f"{'r1 elig%':>8} {'+r0HQ%':>6}")
    lines = [head, '-'*len(head)]
    for row in rows:
        c = cen[row['name']]
        p = c['all']['percent']
        r = c['role1']
        lines.append(
            f"{row['name']:24} {row['pool']:7} {row['input_seconds']:6.1f} {row['frames']:6d} {row['groups']:4d} "
            f"{row['gain_db']:6.2f} | {p['F8 NORMAL']:5.1f} {p['F8 TRANSIENT']:5.1f} {p['F9 HARMONIC']:5.1f} "
            f"{p['FA switch']:5.1f} {p['TCX20']:5.1f} {p['ACELP']:6.1f} | "
            f"{'/'.join(f'{x:4.1f}' for x in c['f8_percent_per_role']):>23} | {r['hq_percent']:6.1f} "
            f"{r['h3_mode_eligible_percent']:8.1f} {r['h3_mode_eligible_after_hq_role0_percent']:6.1f}")
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--downloads', default=DEFAULT_DOWNLOADS)
    ap.add_argument('--only', action='append', help='build only this source (repeatable)')
    ap.add_argument('--census-only', action='store_true', help='no download or encode; census of existing npz')
    a = ap.parse_args()
    out, downloads = ROOT/a.out, ROOT/a.downloads
    out.mkdir(parents=True, exist_ok=True)
    chosen = [s for s in sources() if not a.only or s['name'] in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        sys.exit(f'--only: unknown source in {a.only}')
    receipt_path, census_path = out/'receipt.json', out/'census.json'
    old = json.loads(receipt_path.read_text()) if receipt_path.exists() else dict(streams=[])
    rows = {r['name']: r for r in old['streams']}
    if not a.census_only:
        for src in chosen:
            t0 = time.time()
            rows[src['name']] = row = prepare(src, out, downloads)
            print(json.dumps(dict(name=row['name'], frames=row['frames'], gain_db=row['gain_db'],
                                  npz_sha256=row['npz']['sha256'], matches_earlier_build=row['matches_earlier_build'],
                                  seconds=round(time.time() - t0, 1))), flush=True)
        order = [s['name'] for s in sources()]
        receipt = dict(format=FORMAT, created=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), tools=tools(),
                       note='development music for the H3 pilot; nothing registered',
                       streams=[rows[n] for n in order if n in rows])
        receipt_path.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + '\n')
    receipt = json.loads(receipt_path.read_text())
    cen = {}
    for row in receipt['streams']:
        target = ROOT/row['npz']['path']
        if bmb.sha256_file(target) != row['npz']['sha256']:
            raise RuntimeError(f"{target}: hash differs from receipt")
        with np.load(target, allow_pickle=False) as d:
            cen[row['name']] = census(d['frames'])
    whole = [np.load(ROOT/r['npz']['path'])['frames'] for r in receipt['streams']]
    pooled = census(np.concatenate([f[:len(f)//60*60] for f in whole]))   # complete groups keep the role phase
    census_path.write_text(json.dumps(dict(
        format=FORMAT + ':census', receipt_sha256=bmb.sha256_file(receipt_path), classes=list(CLASSES),
        kcbs_dev_f8_percent_per_role=KCBS_DEV_F8_PER_ROLE, broadcast_census=bmb.BROADCAST_CENSUS,
        note=('role r = word index % 4 over the whole stream. h3_mode_eligible = 0xF8 NORMAL or 0xF9 HARMONIC '
              '(hook rules 1 and 3). after_hq_role0 = the previous word (role 0, exact in the keyed receiver) '
              'has an HQ mode octet, so the lost role-1 word reaches hq_core_dec() (rule 2). Pooled stats '
              'concatenate the complete 60-word groups of every stream, which keeps the role phase.'),
        streams=cen, pooled=pooled), indent=1) + '\n')
    print(table(receipt['streams'], cen))


if __name__ == '__main__':
    main()
