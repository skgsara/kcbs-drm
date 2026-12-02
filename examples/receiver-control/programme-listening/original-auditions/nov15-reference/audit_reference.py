"""Independently inspect MP4 media time and test the decoded clocks with earlier AAC preroll."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf


def digest(p):
    with p.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def audit(folder):
    receipt=json.loads((folder/'reference.json').read_bytes());result={}
    for k,clip in receipt['windows'].items():
        start,stop=clip['media_seconds'];audio=clip['stereo'];pcm,sr=sf.read(folder/audio['file'],dtype='int16',always_2d=True)
        assert sr==48000 and pcm.shape==(19200000,2) and sha256(pcm.astype('<i2').tobytes()).hexdigest()==audio['pcm_s16le_sha256']
        target=[str(folder/'source.m4a')]
        # Seek the demuxer two seconds earlier, then perform an exact integer-sample crop on its decoded output.
        cmd=['ffmpeg','-v','error','-nostdin','-ss',f'{start-2:.3f}','-i',*target,'-t','400','-map','0:a:0',
             '-af','atrim=start_sample=96000,asetpts=PTS-STARTPTS','-c:a','pcm_s16le','-f','s16le','-']
        raw=subprocess.check_output(cmd);other=np.frombuffer(raw,'<i2').reshape(-1,2)
        if other.shape!=pcm.shape:raise ValueError(k+' alternative AAC decoding length changed')
        # Use sample derivatives on each channel against zero versus ±1 sample; this is an archive-only timing check.
        comparisons=[]; errors=[]; diffs=[]
        for at in range(0,len(pcm),96000):
            block=pcm[at:at+96000].astype(np.int32);test=other[at:at+96000].astype(np.int32)
            diff=block-test;diffs.append(int(abs(diff).max()));errors.append(float(np.mean(diff.astype(float)**2)))
            comparisons.append([float(np.mean((block[1:-1].astype(float)-test[1+shift:len(test)-1+shift])**2)) for shift in (-1,0,1)])
        lag=np.mean(comparisons,axis=0)
        if np.argmin(lag)!=1:raise ValueError('Audio grid differs: '+k)
        result[k]=dict(stereo_samples=len(pcm),alternative_signed_pcm_sha256=sha256(raw).hexdigest(),
             identical_sample_values=int(np.sum(pcm==other)),total_sample_values=int(pcm.size),
             max_signed_difference=max(diffs),rms_signed_difference=float(np.sqrt(np.mean(errors))),
             mean_square_errors_minus_one_zero_plus_one_sample=lag.tolist())
    value=dict(source_receipt=digest(folder/'reference.json'),verifier_sha256=digest(Path(__file__)),windows=result)
    path=folder/'preroll-audit.json';body=json.dumps(value,indent=2)+'\n'
    if path.exists() and path.read_text()!=body:raise ValueError('Repeat audit differs')
    path.write_text(body)


if __name__=='__main__':audit(Path(sys.argv[1]))
