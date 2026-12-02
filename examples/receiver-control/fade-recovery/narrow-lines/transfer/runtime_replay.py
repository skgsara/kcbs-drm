"""Check the receiver's bounded-memory DSP against the frozen whole-file research hashes."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from transfer import HERE, OUT, ROOT, check_protocol, read, save, sha, sources
from drm_narrow_lines import subtract, survey


def main():
    check_protocol()
    outcomes = {}
    with TemporaryDirectory(dir=OUT) as temp:
        for name, source in sources().items():
            folder = OUT / name
            study = read(folder / 'survey.json')
            if sha(source) != study['sha256']:
                raise ValueError('Different source IQ')
            if study['subtracted_hz'] is None:
                continue
            iq = folder / 'centered.wav'
            if sha(iq) != study['centered_sha256']:
                raise ValueError('Different pilot-centred IQ')
            lines = survey(iq, temp)
            if lines != {key: study[key] for key in ('windows', 'lines')}:
                raise ValueError(f'{name} differs from the frozen full-array survey')
            row = dict(iq_sha256=study['sha256'], centered_sha256=study['centered_sha256'], **lines)
            if lines['lines']:
                front = subtract(iq, Path(temp) / 'filtered.wav', lines['lines'])
                reference = read(folder / 'result.json')['front_end']
                if any(front[key] != reference[key] for key in ('source_samples', 'filtered_sha256', 'clipped_components')):
                    raise ValueError(f'{name} differs from the frozen whole-file subtraction')
                for hz, ratio in reference['removed_power_fractions'].items():
                    np.testing.assert_allclose(front['removed_power_fractions'][hz], ratio, rtol=1e-11, atol=0.)
                row['filtered'] = front
            outcomes[name] = row
    save(HERE/'runtime-replay.json', dict(protocol=sha(HERE/'protocol.md'), implementation=sha(Path(__file__)),
                                          runtime=sha(ROOT/'scripts/drm_narrow_lines.py'), files=outcomes))


if __name__ == '__main__':
    main()
