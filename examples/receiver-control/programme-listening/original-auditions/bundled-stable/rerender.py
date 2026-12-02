"""Independently render listening waveforms from the earlier, retained native reception of the same IQ."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from verify import HERE, PRIOR, ROOT, SCRATCH, digest, read, save
from kcbs_harmonic_speech import apply_received

sys.path.insert(0,str(ROOT/'examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop'))
from half_hop_runtime import render_received


def main(name):
    receipt=read(HERE/f'{name}.json')
    old=PRIOR/f'original-{name}'/'radio'
    raw=read(old/'report.json')
    assert raw['diversity']['status']=='combined'
    proj=old/raw['diversity']['direct_slots']['file']
    assert digest(proj)==receipt['transports']['diversity/transport']['sha256']['direct-slots.npz']
    base=old/raw['estimated_speech']['report_file']
    inputrow,=read(base)['files']
    assert digest(base.parent/inputrow['file'])==inputrow['sha256']==receipt['audio']['speech']['bundled_input_sha256']
    with TemporaryDirectory(dir=SCRATCH) as working:
        work=Path(working)
        (work/inputrow['file']).symlink_to(base.parent/inputrow['file'])
        speech=dict(inputrow,samples=inputrow['timeline_slots']*640)
        apply_received(old,work,[speech])
        assert digest(work/speech['file'])==receipt['audio']['speech']['sha256']
        assert speech['gain']==receipt['audio']['speech']['whole_file_gain']
        assert speech['harmonic_words']==receipt['audio']['speech']['harmonic_words']
    with TemporaryDirectory(dir=SCRATCH) as working:
        folder=Path(working)/'music'
        meta=render_received(old,folder,stable_phase=True)
        music,=meta['files']
        assert digest(folder/music['file'])==music['sha256']==receipt['audio']['music']['sha256']
    save(HERE/f'{name}-rerender.json',dict(code=digest(Path(__file__)),cli_receipt=digest(HERE/f'{name}.json'),
        native_prior_receiver=digest(old/'report.json'),projection=digest(proj),previous_base_speech=inputrow['sha256'],
        independently_rendered_speech=speech['sha256'], independently_rendered_music=music['sha256'],
        speech_gain=speech['gain'],speech_harmonic_words=speech['harmonic_words'],music_phase_policy=meta['bass_phase_policy']))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=('3205','6140'))
    main(p.parse_args().name)
