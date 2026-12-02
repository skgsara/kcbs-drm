"""Check the combined speech and refined music command on the repository's original 6140 kHz IQ."""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from peer import PEER, indexed_pcm, receiver
from verify import ROOT, digest, read


def audit():
    source_pin='e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df'
    base,old,_,coords,_=receiver(PEER,source_pin)
    out=PEER/'refined'
    report=read(out/'report.json')
    iq=ROOT/'examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac'
    if (Path(report['source'])!=iq or digest(iq)!=source_pin or report['sample_pairs']!=report['consumed_sample_pairs']
            or report['sample_pairs']!=sf.info(iq).frames or report['services']!=old['services']):
        raise ValueError('input or broadcast identity differs from the confirmed reception')
    cached={}
    for name in ('packets.npz','data_units.npz','groups.npz','direct-slots.npz'):
        left=(base/old['diversity']['transport_directory'])/name
        right=(out/report['diversity']['transport_directory'])/name
        if digest(left)!=digest(right):
            raise ValueError(f'repeated reception changed {name}')
        cached[name]=digest(right)
    arms={}
    for name in ('estimated_speech','estimated_music'):
        info=read(out/report[name]['report_file'])
        previous=read(base/old[name]['report_file'])
        if info['received_slots']!=len(coords) or len(info['files'])!=1:
            raise ValueError('incomplete listening timeline')
        if name=='estimated_speech' and info!=previous:
            raise ValueError('enabling music refinement changed speech')
        if name=='estimated_music' and info['refinement_sha256']!='abe3aedd90a4cfdfe9d762ead3e5c6ff744df6bff23ccd40b9d7eb5009e74fd9':
            raise ValueError('unexpected music profile')
        indexed_pcm(out,report,coords,name)
        item,=info['files']
        file=(out/report[name]['report_file']).parent/item['file']
        with sf.SoundFile(file) as f:
            data=f.read(dtype='int16').reshape(item['timeline_slots'],640)
        origin=item['first_native_tick']*20+item['first_slot']
        gaps=np.ones(len(data),dtype=bool)
        gaps[coords-origin]=False
        if (gaps.sum()*640!=info['silence_samples'] or np.any(data[gaps]) or
                info['estimated_samples']!=len(coords)*640 or len(data)!=len(coords)+gaps.sum()):
            raise ValueError('unverified gap or duration')
        arms[name]=dict(wav_sha256=item['sha256'],received_seconds=len(coords)/50,
                        gap_seconds=int(gaps.sum())/50,timeline_seconds=len(data)/50)
    return dict(iq_sha256=source_pin,source_sample_rate=report['sample_rate_hz'],source_pairs=report['sample_pairs'],
                complete_groups=report['diversity']['unique_complete_counters'],complete_units=report['diversity']['crc_valid_assigned_units'],
                direct_words=len(coords),verified_programme_words=report['audio']['supplied_words'],observed=cached,playback=arms)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parsed=parser.parse_args()
    with parsed.out.open('x') as f:
        json.dump(audit(),f,indent=2,allow_nan=False)
        f.write('\n')
