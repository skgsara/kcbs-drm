"""Verify two complete independent preparations, fits and sets of native forecasts."""
import argparse
from pathlib import Path

import common as c


def verify(first, repeat):
    receipts = {}
    checked_files = 0
    for directory, manifest in [('donors', 'manifest.json'), ('models', 'manifest.json'), ('forecasts', 'seal.json')]:
        left, right = first/directory, repeat/directory
        pin = c.digest(left/manifest)
        receipt = c.read(c.checked(right/manifest, pin))
        if receipt['protocol_sha256'] != c.PROTOCOL:
            raise ValueError('Unregistered repeat')
        if directory == 'models':
            files = {name+'.npz': entry['sha256'] for name, entry in receipt['fits'].items()}
            if set(files) != {f'{fold}-{arm}.npz' for fold in range(4) for arm in ('three', 'candidate')}:
                raise ValueError('Incomplete fit repeat')
        else:
            files = {row['file']: row['sha256'] for row in receipt['sources'].values()}
            expected = c.TEST if directory == 'forecasts' else c.ALL
            if set(files) != {name+'.npz' for name in expected}:
                raise ValueError('Incomplete source repeat')
        for name, file_sha in files.items():
            c.checked(left/name, file_sha)
            c.checked(right/name, file_sha)
        receipts[directory] = pin
        checked_files += 1 + len(files)
    return dict(protocol_sha256=c.PROTOCOL, byte_identical_artifacts=checked_files, donor_files=7, trained_models=8,
                forecast_files=7, check_sha256=c.digest(Path(__file__)), receipt_sha256=receipts)


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--first', type=Path, default=c.WORK)
    p.add_argument('--repeat', type=Path, default=c.WORK/'repeat')
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    result = verify(a.first, a.repeat)
    if a.output:
        c.save(a.output, result)
    else:
        print(json.dumps(result, indent=2))
