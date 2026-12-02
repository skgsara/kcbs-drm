"""Replay the sparse broadcast inventory, fixed-window coverage and signed innovation audition."""
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from reader import HERE, ROOT, digest, extract, table

WORK = ROOT / 'work/dec02-spectrum/gsc-spectral-pulses'
EARLY = ROOT / 'work/dec02-pitch'
LATER = WORK.parent / 'programme-listening/expanded'
FILES = {**{k: EARLY/k for k in ['3205-default','3205-diversity','6140-default','6140-diversity']},
         'edogawa': LATER/'edogawa/radio', 'nov28-cf32': LATER/'cf32/radio',
         'nov27-3205': LATER/'nov27/radio', 'nov27-6140': WORK.parent/'music-artist-diversity/receive-6140/radio',
         'ordinary-6140': WORK/'ordinary-6140'}


def inventory(folder):
    report = json.loads((folder/'report.json').read_bytes())
    product = report.get('diversity', {}).get('direct_slots') or report['direct_slots']
    source = folder/product['file']
    with np.load(source, allow_pickle=False) as z:
        w, m, ticks = (z[k] for k in ['direct_octets','direct_octet_mask','ticks'])
    f = extract(w.reshape(-1,33), m.reshape(-1,33))
    coords = (20*ticks[:,None]+np.arange(20)).ravel().astype('i8')
    c = coords[f['row']]
    cert = f['band0_signed_mask'] | f['band1_shape_mask']
    return dict(source=Path(report['source']).name, source_sha256=digest(Path(report['source'])),
                projection_sha256=digest(source), ticks=len(ticks), native_start=int(coords[0]),
                slots_with_any_observed_octets=int(m.any(axis=-1).sum()), scanned_slots=len(coords),
                layout=len(c), certified=int(cert.sum()), signed_0_400=int(f['band0_signed_mask'].sum()),
                magnitude_400_800=int(f['band1_shape_mask'].sum()),
                signed_nonzero_400_800=int(f['band1_signed_pulses'].any(axis=1).sum())), c, f


def check_export(folder, c, f):
    report = json.loads((folder/'report.json').read_bytes())['diversity']['direct_gsc_spectral_innovation']
    keep = f['band0_signed_mask'] | f['band1_shape_mask']
    path = folder/report['file']
    with np.load(path) as z:
        np.testing.assert_array_equal(20*z['ticks'].astype(np.int64)+z['slots'],c[keep])
        for k in f:
            if k != 'row':
                np.testing.assert_array_equal(z[k],f[k][keep])
    return dict(native_export_sha256=digest(path), **report)


def audition(c, f):
    # Use longest continuous run of this codec layout. Preserve all timing and masked silence.
    runs = np.split(np.arange(len(c)), np.flatnonzero(np.diff(c)!=1)+1)
    rows = max(runs, key=len)
    first = f['band0_common_unit'][rows].astype(np.float64)
    mag = f['band1_magnitudes'][rows]
    second = f['band1_signed_pulses'][rows] / np.maximum(np.linalg.norm(mag,axis=1,keepdims=True),1.)
    basis = np.fromfile(WORK/'basis.f32', '<f4').reshape(32,256)
    q0, q1 = first@basis[:16], second@basis[16:]
    files = {}
    for label, frames in [('0-400',q0),('400-800',q1),('0-800',q0+q1)]:
        path = HERE/f'6140-{label}-innovation.wav'
        data=np.rint(frames * (.8*32767))
        assert np.max(abs(data)) < 32767
        wavfile.write(path,12800,data.ravel().astype('<i2'))
        files[label] = dict(file=path.name,sha256=digest(path),peak_s16=int(np.abs(data).max()),
                            nonzero_slots=int(frames.any(axis=1).sum()))
    return dict(first=int(c[rows[0]]),last=int(c[rows[-1]]),frames=len(rows),seconds=len(rows)/50,
                encoding='mono 12800 Hz PCM16; 0.8 full scale per unit coefficient vector',
                stock_inverse_edct_basis_sha256=digest(WORK/'basis.f32'), files=files)


def main():
    result = {}
    for name, folder in FILES.items():
        info,c,f = inventory(folder)
        if name=='ordinary-6140':
            assert info['projection_sha256']==result['6140-diversity']['projection_sha256']
            info['ordinary_export'] = check_export(folder,c,f)
            audio = audition(c,f)
        intervals = []
        if name=='nov28-cf32':
            start = info['native_start']
            intervals = [('am-57-76',start+57*50,start+76*50),('am-95-114',start+95*50,start+114*50)]
        if name in ('nov27-3205','nov27-6140'):
            # The independently localized album holdout is 500 words. Also cover the entire
            # 600-slot remainder of the first capture, which contains that whole holdout.
            intervals = [('historic-primary',2631293400,2631294000),
                         ('entire-next-600',2631294000,2631294600),
                         ('registered-album-holdout',2631294050,2631294550)]
        for label,first,end in intervals:
            k=(c>=first)&(c<end)
            counts=dict(signed_0_400=int(f['band0_signed_mask'][k].sum()),
                        signed_400_800=int(f['band1_signed_pulses'][k].any(axis=1).sum()))
            if max(counts.values())>=10:
                raise ValueError('Fixed-window comparison needs a reference')
            info.setdefault('fixed_windows',{})[label]=dict(first=first,end_exclusive=end,**counts,
                                                            outcome='insufficient eligible slots')
        result[name] = info
    code,_,common = table()
    energy = (common**2).sum(axis=-1)
    covered = np.all(code[0]==code[1],axis=1)
    assert not covered.any()
    record=dict(protocol_sha256=digest(HERE/'protocol.md'),amendment_sha256=digest(HERE/'amendment.md'),
                stock_codebook_sha256=digest(WORK/'both.i8'),integer_codebook_matches=512,
                residue_energy_fraction_by_lead=[dict(minimum=float(v.min()),maximum=float(v.max())) for v in energy],
                complete_known_inputs=json.loads((WORK/'known.json').read_bytes()),
                broadcast=result, audition=audio)
    payload=json.dumps(record,sort_keys=True,indent=2,allow_nan=False)+'\n'
    (WORK/'results.json').write_text(payload)
    (HERE/'results.json').write_text(payload)


if __name__=='__main__':
    main()
