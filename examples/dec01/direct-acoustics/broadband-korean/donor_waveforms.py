"""Export released waveforms and source clock for separate Common Voice donor experiments."""
import json
from scipy.io import wavfile
import numpy as np
from threadpoolctl import threadpool_limits
import study


def run():
    root=study.WORK/'donor-waveforms'
    root.mkdir()
    original=study.WORK/'donors/sources.json'
    encoded=study.WORK/'prepared/manifest.json'
    roster=json.loads(original.read_text())['speakers']
    authored=json.loads(encoded.read_text())['sources']
    records={}
    for name,entries in sorted(roster.items()):
        folder=root/name;folder.mkdir()
        stream=study.WORK/'prepared'/name/'speech.192'
        words=study.direct_words(stream)
        if study.sha256(words[:,study.DIRECT].tobytes()).hexdigest()!=authored[name]['observed_sha256']:
            raise ValueError('different projected authored columns')
        # Expose exactly the projection to further inference.
        binary=folder/'observed.npy'
        np.save(binary,words,allow_pickle=False)
        released,clipped=study.waveform(words)
        path=folder/'source.wav'
        wavfile.write(path,32000,released)
        start=0;ledger=[]
        for i,e in enumerate(entries):
            if e['sample_rate']!=32000:raise ValueError('unexpected native clock')
            if start>=len(released):break
            end=min(len(released),start+e['samples'])
            ledger.append(dict(clip=e['member'],source_sha256=e['sha256'],start_sample=start,
                               end_sample=end,original_frames=e['samples']))
            start=end+(6400 if i<len(entries)-1 else 0)
        if ledger[-1]['end_sample']!=len(released):
            raise ValueError('unexpected terminal samples')
        np.testing.assert_equal(len(released),authored[name]['hops']*320)
        records[name]=dict(waveform=str(path.relative_to(study.ROOT)),waveform_sha256=study.digest(path),
            projection=str(binary.relative_to(study.ROOT)),projection_sha256=study.digest(binary),
            visible_columns_sha256=authored[name]['observed_sha256'],stock_pcm_sha256=authored[name]['stock_sha256'],
            original_pcm_sha256=authored[name]['input_sha256'],programme_samples=len(released),rate_hz=32000,
            input_gap_samples=6400,preclip=clipped,clip_extents=ledger)
    study.save(root/'registry.json',dict(source_sha256=study.digest(original),prepared_sha256=study.digest(encoded),
               scope='Eight independent authored stock streams, transmitter-visible octets, shipped calibrated waveform',
               speakers=records))
if __name__=='__main__':
    with threadpool_limits(limits=1):run()
