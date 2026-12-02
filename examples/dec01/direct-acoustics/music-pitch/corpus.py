"""Create the pitch-balanced training and timbre holdout from authored oscillators."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT/'work/dec02-spectrum'
WORK = BASE/'music-pitch'
VISIBLE = np.arange(33) % 3 != 1
NAMES = ('fundamental', 'bowed', 'hollow', 'plucked', 'reed', 'saw', 'mallet', 'vibrato', 'pipe')
SPECTRA = ((1, .15, .05), (1, .76, .57, .46, .36, .28, .22, .18),
           (1, 0, .55, 0, .3, 0, .18), (1, .72, .50, .40, .27, .21),
           (.80, .90, .52, .19, .09, .06), tuple(1/h for h in range(1,19)),
           (1, .13, .36, .05, .15), (.74, 1, .60, .41, .20, .27, .13, .06, .10),
           (.77, .04, 1, .06, .62, .02, .34, .04, .21))
HARMONIES = ((0,), (0,4,7), (0,3,7))


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def write_json(path, record):
    data = json.dumps(record, indent=2, allow_nan=False)+'\n'
    if path.exists() and data != path.read_text():
        raise ValueError(f'Existing record differs: {path}')
    path.write_text(data)


def prepare(timbre, out, encoder):
    rng = np.random.default_rng([20270131, timbre])
    t = np.arange(19200)/32000
    events = np.array([(r, k) for _ in range(2) for r in range(36,84) for k in range(3)], dtype=np.uint8)
    rng.shuffle(events)
    signal = np.empty((len(events), len(t)), '<i2')
    for i, (root, kind) in enumerate(events):
        x = np.zeros(len(t))
        for note in HARMONIES[kind]:
            f = 440*2**((int(root)+note-69)/12)
            gain = rng.uniform(.72, 1.0)
            angle = 2*np.pi*f*t
            if timbre == 7:
                angle += .004*f/5.25 * np.sin(2*np.pi*5.25*t)
            for h, amp in enumerate(SPECTRA[timbre], 1):
                if not amp or f*h >= 14900:
                    continue
                dynamic = np.exp(-(2.7+.40*h)*t) if timbre in (3,6) else 1
                detune = 1 + .00065*(h-1)**2 if timbre==6 else 1
                x += gain*amp*dynamic*np.sin(h*detune*angle + rng.uniform(0, 2*np.pi))
        attack = .075 if timbre in (1,7) else .013
        x *= np.clip(t/attack, 0, 1)*np.clip((.6-t)/.035, 0, 1)
        x *= rng.uniform(.09,.20) / np.sqrt(np.mean(x*x))
        x *= min(1, .89/np.abs(x).max())
        signal[i] = np.rint(x*32767).astype('<i2')
    with TemporaryDirectory() as temp:
        pcm, stream = Path(temp)/'input.pcm', Path(temp)/'output.192'
        signal.tofile(pcm)
        subprocess.run([encoder,'-q','-max_band','SWB','13200','32',pcm,stream], capture_output=True,check=True)
        g192 = np.fromfile(stream, '<u2').reshape(-1,266)
        if len(g192)!=len(events)*30 or not np.all(g192[:,:2]==[0x6b21,264]):
            raise ValueError('Unexpected stock encoder shape')
        direct = g192[:,2:][:,np.repeat(VISIBLE,8)]
        if not np.isin(direct,(0x7f,0x81)).all():
            raise ValueError('Unexpected received symbol')
        words = np.zeros((len(direct),33), np.uint8)
        words[:,VISIBLE] = np.packbits(direct==0x81,axis=1)
        stream_pin = digest(stream)
    path = out/(NAMES[timbre]+'.npz')
    np.savez_compressed(path,words=words,events=events)
    return dict(file=path.name,sha256=digest(path),generated_pcm_sha256=raw(signal),g192_sha256=stream_pin,
                words_sha256=raw(words),events_sha256=raw(events),frames=len(words),events=len(events))


if __name__=='__main__':
    encoder = ROOT/'work/evs_gcc_independent/EVS_cod'
    if digest(encoder)!='3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7':
        raise ValueError('Stock encoder changed')
    out = WORK/'corpus'
    out.mkdir(parents=True, exist_ok=True)
    sources = {}
    for i, name in enumerate(NAMES):
        sources[name]=prepare(i,out,encoder)
        print(name, sources[name]['frames'], flush=True)
    write_json(out/'manifest.json',dict(protocol_sha256=digest(HERE/'protocol.md'), implementation_sha256=digest(Path(__file__)),
                                      encoder_sha256=digest(encoder), sources=sources))
