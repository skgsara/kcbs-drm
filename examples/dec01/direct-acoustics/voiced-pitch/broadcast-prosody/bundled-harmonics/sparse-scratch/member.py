"""Replay the full member speech, measuring its real scratch and hashing the signed output."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'scripts/kcbs_harmonic_speech.py').is_file())
sys.path.insert(0,str(ROOT/'scripts'))
import kcbs_harmonic_speech as speech


def read(path):
    return json.loads(path.read_bytes())


def main(delivery, result):
    report=read(delivery/'report.json')
    radio=delivery/'radio'
    native=read(radio/'estimated-speech/report.json')
    item,=native['files']
    wav=radio/'estimated-speech'/item['file']
    assert speech.digest(wav)==item['sha256']
    first=item['first_native_tick']*20+item['first_slot']
    coord,freq=speech.received_pitch(radio)
    timeline=item['timeline_slots']
    pitch=np.full(timeline,np.nan)
    for start,n in item['received_ranges']:
        a,b=np.searchsorted(coord,[first+start,first+start+n])
        pitch[coord[a:b]-first]=freq[a:b]
    measurement={}
    with TemporaryDirectory() as temp:
        directory=Path(temp); target=directory/'native.wav';scratch=directory/'partial.raw'
        os.mkfifo(target)
        def collect():
            wav_hash=sha256()
            pcm_hash=sha256()
            with target.open('rb') as stream:
                # Output only opens after the complete scratch pass. At this
                # point its maximum length is present and no bytes are removed.
                measurement['scratch_bytes']=scratch.stat().st_size if scratch.exists() else 0
                header=stream.read(44); assert len(header)==44 and header[:4]==b'RIFF' and header[36:40]==b'data'
                wav_hash.update(header)
                samples=0
                while payload:=stream.read(1<<20):
                    samples+=len(payload)
                    pcm_hash.update(payload);wav_hash.update(payload)
            measurement.update(pcm_sha256=pcm_hash.hexdigest(),wav_sha256=wav_hash.hexdigest(),samples=samples//2)
        thread=Thread(target=collect,daemon=True)
        thread.start()
        health=speech.synthesize(wav,target,pitch,first,scratch)
        thread.join()
        assert not scratch.exists()
    assert measurement['samples']==timeline*640
    assert measurement['scratch_bytes']==health['harmonic_words']*640*8
    independent = (ROOT / "examples/receiver-control/fade-recovery/narrow-lines/listener/peer"
                   / "bundled/member-complete/speech-reference.json")
    expected = read(independent)
    assert measurement['pcm_sha256'] == expected['speech_pcm_sha256']
    assert measurement['wav_sha256'] == expected['speech_wav_sha256']
    assert measurement['samples'] == expected['samples']
    assert health['harmonic_words'] == expected['measured_harmonic_words']
    assert health['gain'] == expected['whole_file_gain']
    data=dict(independent_stream_sha256=speech.digest(independent),synthesizer=speech.digest(Path(speech.__file__)),verifier=speech.digest(Path(__file__)),
              input=report['iq_sha256'],bundled_source=speech.digest(wav),native_first_word=first,
              words=timeline,previous_full_scratch_bytes=timeline*640*8,scratch_removed=True,
              **measurement,**health)
    result.write_text(json.dumps(data,indent=2)+'\n')
    print(data,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('delivery',type=Path);p.add_argument('result',type=Path)
    args=p.parse_args();main(args.delivery,args.result)
