"""Implementation B: receipt timing-field summary for every AM file used (sessions 2-4).

Reads only the AM sidecar JSON (am-*.json, for the 'source' path) and the raw receipt
<source>.json status/timing fields. Never opens the raw recordings themselves.
Writes work/refdiag/b/timing_receipts.json.
"""
import glob
import json
import os

ROOT = '/home/user/kcbs-drm'
DIRS = ['eval-s2', 'eval-s2-edo', 'eval-s3', 'eval-s3-edo', 'eval-s4', 'eval-s4-edo']
FIELDS = ['started_utc', 'sample_seconds', 'packets', 'timestamped_packets',
          'timestamp_jumps_over_one_sample', 'max_abs_timestamp_jump_ns', 'sample_target_reached']


def main():
    out = {}
    for d in DIRS:
        for p in sorted(glob.glob(f'{ROOT}/work/cap-dec03/{d}/am-*.json')):
            src = json.load(open(p))['source']
            rec = json.load(open(os.path.join(ROOT, src + '.json')))
            out[f'{d}/{os.path.basename(p)}'] = {k: rec.get(k) for k in FIELDS}
    jumps = [v['max_abs_timestamp_jump_ns'] for v in out.values() if v['max_abs_timestamp_jump_ns'] is not None]
    summary = {'n_files': len(out), 'max_abs_timestamp_jump_ns_over_all': max(jumps),
               'files': out}
    os.makedirs(f'{ROOT}/work/refdiag/b', exist_ok=True)
    json.dump(summary, open(f'{ROOT}/work/refdiag/b/timing_receipts.json', 'w'), indent=1)
    for k in ['eval-s2-edo/am-20261203T220040Z.json', 'eval-s2-edo/am-20261203T222046Z.json',
              'eval-s2/am-20261203T220232Z.json']:
        print(k, out.get(k))
    print('n_files', len(out), 'max jump ns over all', max(jumps))


if __name__ == '__main__':
    main()
