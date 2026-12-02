"""Verify native event coordinates, gap exclusion and published stereo sample identity."""
import csv
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.io import wavfile


def sha(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def verify(folder,source,original=None):
    report=json.loads((folder/'timing.json').read_bytes());r=report['files'][0];events=folder/r['file']
    assert sha(source)==r['source_sha256'] and sha(events)==r['sha256']
    sr,pcm=wavfile.read(source);assert sr==32000 and pcm.dtype==np.int16
    mask=np.zeros(len(pcm),bool)
    for a,b in r['received_sample_ranges']:mask[a:b]=True
    with events.open() as f:rows=list(csv.DictReader(f))
    times=np.array([int(x['sample']) for x in rows]);assert np.all(mask[times]) and np.all(np.diff(times)>=0)
    assert all((int(v['native_word'])-r['first_native_word'])*640+int(v['sample_in_native_word'])==t for v,t in zip(rows,times))
    clip=report['excerpt'];clip_path=folder/clip['file'];assert sha(clip_path)==clip['sha256']
    stereo,fs=sf.read(clip_path,dtype='int16',always_2d=True);cut=slice(clip['start_sample'],clip['stop_sample'])
    assert fs==sr and np.array_equal(stereo[:,0],pcm[cut]) and np.all(stereo[:,1][~mask[cut]]==0)
    if original:
        with np.load(original,allow_pickle=False) as z:
            for k in ('onset','nucleus'):
                np.testing.assert_array_equal(np.rint(z['received_'+k]*32000).astype('i8'),[int(x['sample']) for x in rows if x['landmark']==k])
    return dict(report=sha(folder/'timing.json'),source_sha256=sha(source),event_csv_sha256=sha(events),n_samples=len(pcm),
                received_runs=len(r['received_sample_ranges']),gap_samples=int((~mask).sum()),events=len(rows),events_in_gaps=int(np.sum(~mask[times])),
                excerpt_gap_samples=int((~mask[cut]).sum()),nonzero_markers_in_excerpt_gaps=int(np.count_nonzero(stereo[:,1][~mask[cut]])),
                signed_left_channel_equal=True,registered_native_event_samples_equal=True if original else None)


if __name__=='__main__':
    work,air,fragment=map(Path,sys.argv[1:]);d={'verifier':sha(Path(__file__)),
           'complete':verify(work/'fresh-iq',air,work/'onset/events.npz'),'discontinuous':verify(work/'gap-replay',fragment)}
    with (work/'export-audit.json').open('x') as f:json.dump(d,f,indent=2);f.write('\n')
