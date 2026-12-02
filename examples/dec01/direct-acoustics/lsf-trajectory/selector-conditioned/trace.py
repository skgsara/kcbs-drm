"""Extract acoustic endpoints through the stock decoder on open authored speech."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys, json, subprocess, hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/'lsf-codebook-intervals'))
from check import stock
ROOT=HERE.parents[4]
CORPUS=ROOT/'work/dec02-spectrum/speaker-diversity'
WORK=ROOT/'work/dec02-spectrum/lsf-selector-conditioned'
def sha(p):
    with p.open('rb') as fp: return hashlib.file_digest(fp,'sha256').hexdigest()

ORIGINAL=ROOT/'work/evs_gcc_independent/EVS_dec'
EXTRA=ROOT/'work/dec01-iq/seoul-speech/prepared'
SECOND=('s02','s11','s27','s36')

def main():
    assert sha(ORIGINAL)=='e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
    checked={}
    WORK.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temp:
        tmp=Path(temp)
        dec=stock(tmp)
        for cohort in ('donors','holdouts','extra'):
            folders=([EXTRA/n for n in SECOND] if cohort=='extra' else
                     sorted((CORPUS/cohort).glob('s[0-9][0-9]')))
            for folder in folders:
                manifest=json.loads((folder/'manifest.json').read_text())
                assert sha(folder/'speech.192')==manifest['files']['speech.192']
                with (folder/'speech.192').open('rb') as f: payload=f.read(3000*532)
                assert len(payload)==3000*532
                media=tmp/'minute.192';media.write_bytes(payload)
                pcm=tmp/'stock.pcm'
                trace=subprocess.run([str(dec),'-q','32',str(media),str(pcm)],capture_output=True,check=True)
                data=np.full((3000,16),np.nan,np.float32)
                for line in trace.stderr.splitlines():
                    if line.startswith(b'ENDP '):
                        tok=line.split()
                        i=int(tok[1]);assert 0<=i<3000
                        data[i]=np.array(tok[2:],np.float32)
                standard=tmp/'reference.pcm'
                subprocess.run([ORIGINAL,'-q','32',media,standard],capture_output=True,check=True)
                assert sha(pcm)==sha(standard)
                checked[folder.name]=dict(stream_sha256=manifest['files']['speech.192'],
                                          input_minute_sha256=sha(media),stock_pcm_sha256=sha(standard),
                                          trace_pcm_sha256=sha(pcm))
                if cohort=='donors':
                    # The last 20 ms can depend on EOF compensation, so compare the interior.
                    with (folder/'stock.pcm').open('rb') as f: expected=f.read(2900*640*2)
                    assert pcm.read_bytes()[:len(expected)]==expected
                np.savez_compressed(WORK/(folder.name+'-truth.npz'),endpoint=data)
                print(folder.name,np.isfinite(data[:,0]).sum(),flush=True)

    (HERE/'trace-checks.json').write_text(json.dumps(dict(stock_sha256=sha(ORIGINAL),sources=checked),indent=2)+'\n')

if __name__=='__main__':main()
