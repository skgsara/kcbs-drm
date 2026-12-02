"""Compare the current writer to the frozen unmodified dense writer on three authored sources."""
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import wave

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'scripts/kcbs_harmonic_speech.py').is_file())
sys.path.insert(0,str(ROOT/'scripts'))
import kcbs_harmonic_speech as revised
PREVIOUS='74ab2cd28d7e34e7f2af7110598cb8ce864c6e00'
PIN='d9c529f6c17011d5c51aef5f1bfddf400f7b2d4599798e0a2e7fa273ea199450'


def fixture():
    rng=np.random.default_rng(20261202)
    x=rng.integers(-20500,20501,145*640,dtype=np.int16)
    x[40*640:42*640]=0
    x[11],x[-17]=-32768,32767
    f=120+np.arange(145)%24/3
    mixed=f.copy()
    mixed[:11]=np.nan;mixed[20:25]=np.nan;mixed[120:124]=np.nan
    return x, {'none':np.full(145,np.nan),'mixed':mixed,'all':f}


def main():
    results={}
    with TemporaryDirectory() as d:
        path=Path(d);prior=path/'old.py'
        prior.write_bytes(subprocess.run(['git','show',f'{PREVIOUS}:scripts/kcbs_harmonic_speech.py'],
                          cwd=ROOT,check=True,capture_output=True).stdout)
        assert revised.digest(prior)==PIN
        spec=spec_from_file_location('frozen_dense_member_harmonics',prior)
        original=module_from_spec(spec);spec.loader.exec_module(original)
        x,patterns=fixture()
        for name,pitch in patterns.items():
            signal=x.copy()
            if name=='all': signal[40*640:42*640]=1200
            input_wav=path/f'{name}.wav'
            wavfile.write(input_wav,32000,signal)
            sizes={}
            measurement={}
            for label,module in [('original',original),('revised',revised)]:
                dest=path/f'{name}-{label}.wav';raw=path/f'{label}.raw'
                real_open=wave.open
                def snapshot(*args,**kwargs):
                    sizes[label]=raw.stat().st_size if raw.exists() else 0
                    return real_open(*args,**kwargs)
                with patch.object(module.wave,'open',side_effect=snapshot):
                    health=module.synthesize(input_wav,dest,pitch,3388000411,raw)
                assert not raw.exists()
                measurement[label]=dict(**health,wav_sha256=revised.digest(dest))
            assert measurement['revised']==measurement['original']
            rec=measurement['original']
            assert sizes['original']==signal.size*8 and sizes['revised']==rec['harmonic_words']*640*8
            results[name]=dict(**rec,words=len(pitch),peak_scratch_bytes=sizes)
    data=dict(previous_revision=PREVIOUS,previous_sha256=PIN,current_sha256=revised.digest(Path(revised.__file__)),
              verifier=revised.digest(Path(__file__)),cases=results)
    (HERE/'controls.json').write_text(json.dumps(data,indent=2)+'\n')
    print(results)


if __name__=='__main__':
    main()
