"""Check a normal receiver's sparse NPZ against the independent bit bounds and stock basis."""
import json
from pathlib import Path

import numpy as np

from replay import HERE, WORK, digest, recover

LEGACY = WORK/'ordinary-6140'
ORDINARY = WORK/'ordinary-adjacent'
RECOVERY = WORK/'adjacent/recover-6140'


def verify(folder, label, compare_previous):
    report = json.loads((folder/'report.json').read_bytes())
    fields = report['diversity'] if label=='diversity' else report
    direct = folder/fields['direct_slots']['file']
    received = fields['direct_gsc_spectral_innovation']
    spectral = folder/received['file']
    with np.load(direct) as archive:
        words,masks,ticks=(archive[k] for k in ('direct_octets','direct_octet_mask','ticks'))
    rows,ranks,vectors,increment,summary = recover(words.reshape(-1,33),masks.reshape(-1,33))
    coords=(20*ticks[:,None].astype(np.int64)+np.arange(20)).ravel()[rows]
    with np.load(spectral) as archive:
        sparse=20*archive['ticks'].astype(np.int64)+archive['slots']
        idx=np.searchsorted(coords,sparse)
        np.testing.assert_array_equal(coords[idx],sparse)
        np.testing.assert_allclose(archive['band1_common_unit'],vectors[idx],atol=3e-8)
        np.testing.assert_array_equal(archive['band1_common_mask'],vectors[idx].any(axis=1))
        np.testing.assert_array_equal(archive['band1_admissible_rank_count'],np.asarray([len(r) for r in ranks])[idx])
        np.testing.assert_array_equal(coords[vectors.any(axis=1)],sparse[archive['band1_common_mask']])
        legacy_rows = None
        if compare_previous:
            previous=json.loads((LEGACY/'report.json').read_bytes())
            old_fields=previous['diversity'] if label=='diversity' else previous
            assert digest(LEGACY/old_fields['direct_slots']['file'])==digest(direct)
            with np.load(LEGACY/old_fields['direct_gsc_spectral_innovation']['file']) as old:
                old_coords=20*old['ticks'].astype(np.int64)+old['slots']
                old_idx=np.searchsorted(sparse,old_coords)
                for key in old.files:
                    if key=='bin_centers_hz':
                        np.testing.assert_array_equal(old[key],archive[key])
                    else:
                        np.testing.assert_array_equal(old[key],archive[key][old_idx])
                legacy_rows=len(old_coords)
    return dict(source_sha256=digest(Path(report['source'])),direct_sha256=digest(direct),
                spectral_sha256=digest(spectral),layout=summary['layout'],sparse_slots=len(sparse),
                individual_signed_pulses=received['signed_later_pulses'],common_signed_nonzero=summary['common_signed'],
                additional=summary['additional'],legacy_identical_rows=legacy_rows,
                recovery_status=fields.get('fade_recovery',{}).get('status'))


def main():
    r={}
    for name,folder,previous in [('ordinary',ORDINARY,True),('recover_fades',RECOVERY,False)]:
        for label in ('default','diversity'):
            r[f'{name}-{label}']=verify(folder,label,previous)
    data=json.dumps(r,indent=2,sort_keys=True)+'\n'
    (HERE/'receiver.json').write_text(data)
    (WORK/'adjacent/receiver.json').write_text(data)


if __name__=='__main__':
    main()
