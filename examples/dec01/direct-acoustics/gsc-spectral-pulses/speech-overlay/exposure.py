"""Inventory observed signed 400–800 Hz pulse support. No audio files are used."""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from reader import ROOT, digest, extract
from broadcast import FILES

FIELD = ROOT / 'work/dec02-spectrum'
OUT = FIELD / 'gsc-spectral-pulses/speech-overlay'
MASK = np.arange(33) % 3 != 1


def read(path):
    return json.loads(path.read_bytes())


def describe(path, kind, pin, tick_limits=None):
    if digest(path) != pin:
        raise ValueError(path)
    if path.suffix == '.192':
        raw = np.memmap(path, dtype='<u2', mode='r').reshape(-1, 266)
        assert np.all(raw[:, :2] == [0x6b21, 264])
        idx = np.flatnonzero(np.repeat(MASK, 8)) + 2
        words = np.zeros((len(raw), 33), np.uint8)
        words[:, MASK] = np.packbits(raw[:, idx] == 0x81, axis=1)
        known = np.broadcast_to(MASK, words.shape)
        coord = np.arange(len(words))
    else:
        with np.load(path, allow_pickle=False) as z:
            if 'ticks' in z:
                keep = np.ones(len(z['ticks']), bool)
                if tick_limits:
                    keep = (z['ticks'] >= tick_limits[0]) & (z['ticks'] < tick_limits[1])
                words = z['direct_octets'][keep].reshape(-1,33)
                known = z['direct_octet_mask'][keep].reshape(-1,33)
                coord = (20*z['ticks'][keep,None].astype('i8')+np.arange(20)).ravel()
            else:
                words, known, coord = z['words'], z['observed'], z['coords']
    assert np.all(np.diff(coord) > 0) and not np.any(known[:, ~MASK])
    f = extract(words, known)
    active = f['band1_signed_pulses'].any(axis=1)
    coords = coord[f['row'][active]]
    breaks = np.flatnonzero(np.diff(coords) != 1) + 1
    runs = np.split(coords, breaks) if len(coords) else []
    window = {}
    for width in (50, 250, 500):
        starts = np.arange(0, int(coord[-1]-coord[0])//width+1)*width + coord[0]
        starts = starts[starts+width<=coord[-1]+1]
        hits = np.searchsorted(coords, starts+width)-np.searchsorted(coords, starts)
        window[str(width)] = dict(full=len(hits),any=int(np.sum(hits>0)),at_least_ten=int(np.sum(hits>=10)),
                                  at_least_half=int(np.sum(hits>=width//2)),maximum=int(hits.max(initial=0)))
    return dict(path=str(path.relative_to(ROOT)),sha256=pin,source_kind=kind,
        native_origin=int(coord[0]),elapsed_words=int(coord[-1]-coord[0]+1),scanned_words=len(coord),
        rows_with_observation=int(known.any(1).sum()),qualifying_layout=len(f['row']),
        signed_nonzero_words=len(coords),nonzero_bin_observations=int(np.count_nonzero(f['band1_signed_pulses'])),
        contiguous_clusters=len(runs),longest_cluster_words=max(map(len,runs),default=0),
        clusters_5plus=sum(len(r)>=5 for r in runs),clusters_10plus=sum(len(r)>=10 for r in runs),
        aligned_full_windows=window,
        active_word_runs_relative_to_origin=[[int(r[0]-coord[0]),int(r[-1]-coord[0]+1)] for r in runs])


def main():
    here = HERE.parent.parent
    out = {}
    air = read(FIELD/'rank-one-envelope/aircheck/sealed.json')
    for key, row in air['sources'].items():
        item = row['files']['trimmed.npz']
        out[key] = describe(ROOT/item['path'], 'authored EF0201 received', item['sha256'])
    for key,row in read(here/'korean-contrast-abx/sources.json')['held_out'].items():
        item = row['projection']
        out[key] = describe(ROOT/item['path'], 'authored EF0201 received', item['sha256'])
    for key,row in read(FIELD/'north-korean-narration/prepared.json')['sources'].items():
        p=FIELD/'north-korean-narration/prepared'/key/'trimmed.npz'
        out[key] = describe(p,'authored EF0201 received',row['trimmed_sha256'])
    un = FIELD/'north-korean-narration/prepared/un-floor'
    out['un-floor-2017'] = describe(un/'trimmed.npz', 'authored EF0201 received',
                'b1116f00a4676bf5d4b1b3b9835261680ac7379bda42306eac1e378652a4b304')
    hp=FIELD/'intelligibility-training/hyun-rx/a'
    h=read(hp/'report.json')
    out['hyun-60s']=describe(hp/'native/direct-slots.npz','authored EF0201 received',
                    h['projection_sha256'],(h['first_tick'],h['last_tick']+1))
    old=read(HERE.parent/'results.json')
    out['noise']=describe(ROOT/'work/dec01-iq/observed-acoustics/gsc/authored-noisy.192',
            'authored visible-only reference projection; no RF',old['complete_known_inputs']['noise']['input_g192_sha256'])
    for key,folder in FILES.items():
        if key=='ordinary-6140': continue
        rep=read(folder/'report.json')
        rp=rep.get('diversity',{}).get('direct_slots') or rep['direct_slots']
        out[key]=describe(folder/rp['file'],'native broadcast RX',old['broadcast'][key]['projection_sha256'])
    result=dict(extractor_sha256=digest(ROOT/'scripts/evs_gsc_spectral_innovation.py'),
            script_sha256=digest(Path(__file__)),samples_per_word_32000=640,
            coordinates='Half-open 20 ms word intervals; aligned complete windows start at each projection origin, uncovered RF words count as zero support.',sources=out)
    body=json.dumps(result,indent=2)+'\n'
    (OUT/'exposure.json').write_text(body)
    (HERE/'exposure.json').write_text(body)
    for key,v in out.items(): print(key,v['signed_nonzero_words'],v['contiguous_clusters'],v['longest_cluster_words'],v['aligned_full_windows']['50']['at_least_ten'])

if __name__ == '__main__':
    main()
