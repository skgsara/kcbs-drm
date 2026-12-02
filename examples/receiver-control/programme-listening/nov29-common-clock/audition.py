"""Copy a native-coverage-selected excerpt and verify the two receiver repeats."""
from pathlib import Path
import argparse
import hashlib

import numpy as np
import soundfile as sf

from evaluate import find_projection
from listen import HERE, digest, read, save


def main(work):
    earlier = read(HERE/'first-replay-hashes.json')
    sites = {}
    for key in ('7l4iou', '7l4iou-part02'):
        folder = work/'digital-results'/key
        report = read(folder/'listen/report.json')
        seal = read(folder/'seal.json')
        row = report['speech']['files'][0]
        audio = folder/'listen'/row['file']
        projection = find_projection(folder)
        expected = earlier[key]
        assert digest(audio) == row['sha256'] == expected['signed_wavs'][0]
        assert digest(projection) == expected['projection'] == report['speech']['projection_sha256']
        assert read(folder/'input.json')['digital_subband_pcm_sha256'] == expected['digital_pcm']
        assert digest(folder/'listen/report.json') == seal['report_sha256']
        received = sum(n for _, n in row['received_ranges'])
        assert received == report['speech']['received_slots']
        sites[key] = dict(signed_wav_sha256=digest(audio), original_signed_wav_sha256=expected['signed_wavs'][0],
                          projection=str(projection.relative_to(folder)), projection_sha256=digest(projection),
                          original_projection_sha256=expected['projection'],
                          original_report_sha256=expected['report'], repeated_report_sha256=seal['report_sha256'],
                          digital_pcm_sha256=expected['digital_pcm'], received_slots=received,
                          timeline_slots=row['timeline_slots'], samples=row['samples'], rate_hz=report['speech']['rate_hz'],
                          complete_evs_words=report['verified_audio_words'])
    cells = read(HERE/'results.json')['sites']['7l4iou']['cells']
    chosen = min((v for v in cells.values() if v['coverage_pass']), key=lambda v: v['start'])
    info = sites['7l4iou']
    folder = work/'digital-results/7l4iou/listen'
    src = folder/read(folder/'report.json')['speech']['files'][0]['file']
    with sf.SoundFile(src) as source:
        assert source.samplerate == info['rate_hz'] and source.channels == 1 and source.subtype == 'PCM_16'
        source.seek(chosen['start']*source.samplerate)
        pcm = source.read((chosen['end']-chosen['start'])*source.samplerate, dtype='int16')
        assert len(pcm) == 19*source.samplerate
    path = HERE/'nov29-part1-station-speech-138-157.flac'
    assert (chosen['start'], chosen['end']) == (138,157)
    sf.write(path, pcm, info['rate_hz'], subtype='PCM_16')
    restored, rate = sf.read(path, dtype='int16')
    assert rate == info['rate_hz'] and np.array_equal(pcm, restored)
    save(HERE/'audition.json', dict(repeated=sites, cell=chosen, file=path.name,
                                    samples=len(pcm), pcm_sha256=hashlib.sha256(pcm.astype('<i2').tobytes()).hexdigest(),
                                    flac_sha256=digest(path)))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('work', type=Path)
    main(args.parse_args().work)
