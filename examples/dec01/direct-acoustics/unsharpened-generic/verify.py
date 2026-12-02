"""Rebuild stock observer, generate 84 s of test audio and verify directly decoded fields.

From the repository root, run python examples/dec01/direct-acoustics/unsharpened-generic/verify.py OUTPUT.json
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from receiver_acelp_layout import core_field_words
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gains import joint_gains
from evs_direct_pulses import fixed_codebook_pulses
from evs_direct_subframe_pitch import subframe_pitch


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def authored_audio():
    rng = np.random.default_rng(367)
    t = np.arange(32000)/32000
    parts = []
    for i in range(84):
        hz = 60+27*(i%11)
        env = np.maximum(0,np.sin(2*np.pi*2.3*t-.6))**.5
        v = signal.sawtooth(2*np.pi*hz*t+2*np.sin(4*np.pi*t),width=.1)*env
        voice = signal.sosfilt(signal.butter(3,800+i%6*600,fs=32000,output='sos'),v)
        noise = rng.normal(0,1,len(t))
        if i%7==1:
            x = noise*.001
        elif i%7==2:
            x = np.zeros_like(t)
        elif i%7==3:
            x = noise*np.abs(np.sin(2*np.pi*.4*t))**8*.03
        elif i%7==4:
            x = (voice+.04*noise)*(1-t)**5
        elif i%7==5:
            x = rng.uniform(-.001,.001,len(t))
        else:
            x = voice + [.003,.02,.1,.22][i%4]*noise
        parts.append(x)
    pcm = np.concatenate(parts)
    return np.rint(28700*pcm/np.abs(pcm).max()).astype('<i2')


def check(words,trace,full):
    target = (words[:,0] & 0xfc)==0x98
    known = np.ones_like(words,bool)
    if not full:
        known[:,1::3] = False
    fields = core_field_words(np.where(known,words,0),known)
    energy_index, energy = scaled_innovation_energy(fields,known)
    pitch_idx, lag, _ = subframe_pitch(fields,known)
    gain_idx, gp, factor = joint_gains(fields,known)
    pulses, tracks = fixed_codebook_pulses(fields,known)
    counts = Counter()
    pulse_order = Counter()
    range_flags = set()
    events = set()
    for line in trace.splitlines():
        z = line.split()
        if not z or z[0] not in ('BER','PIT','GAIN','PULSE','ES'):
            continue
        slot = int(z[1])
        if not target[slot]:
            continue
        event = z[0]
        subframe = 0
        if event=='BER':
            assert tuple(map(int,z[2:]))==(0,0)
            counts['ber_bfi_clear_words']+=1
        elif event=='ES':
            start,width,idx = map(int,z[2:5])
            assert (start,width,idx)==(50,4,energy_index[slot])
            assert energy[slot]==np.float32(z[5])
            counts['energy_values']+=1
        elif event=='PIT':
            subframe,start,width,idx = map(int,z[2:6])
            assert (start,width)==((54,10),(99,6),(140,9),(184,6))[subframe]
            if pitch_idx[slot,subframe]>=0:
                assert idx==pitch_idx[slot,subframe]
                counts['pitch_indices']+=1
            if np.isfinite(lag[slot,subframe]):
                assert float(z[6])==lag[slot,subframe]
                counts['pitch_lags']+=1
            if subframe==2:
                range_flags.add(int(z[7]))
        elif event=='GAIN':
            subframe,start,width,idx = map(int,z[2:6])
            assert (start,width)==((93,6),(134,6),(178,6),(227,6))[subframe]
            if gain_idx[slot,subframe]>=0:
                assert gain_idx[slot,subframe]==idx
                assert gp[slot,subframe]==np.float32(z[6])
                assert np.isclose(factor[slot,subframe],float(z[7]),rtol=3e-6,atol=0)
                counts['joint_gain_pairs']+=1
        else:
            subframe = pulse_order[slot]
            pulse_order[slot]+=1
            assert tuple(map(int,z[2:4]))==((65,28),(106,28),(150,28),(191,36))[subframe]
            truth = np.array(z[4:],np.int8)
            for track in np.flatnonzero(tracks[slot,subframe]):
                np.testing.assert_array_equal(pulses[slot,subframe,track::4],truth[track::4])
                counts['signed_track_samples']+=16
        label = (slot,event,subframe)
        assert label not in events
        events.add(label)
    slots = int(target.sum())
    assert slots and len(events)==slots*(2+4*3)
    if full:
        assert counts['pitch_indices']==counts['pitch_lags']==counts['joint_gain_pairs']==4*slots
        assert counts['signed_track_samples']==256*slots
    else:
        assert counts['pitch_indices']==2*slots and counts['joint_gain_pairs']==slots
        assert counts['signed_track_samples']==7*16*slots
    return dict(**counts,subframe2_range_flags=sorted(range_flags))


def run(output):
    evs = ROOT/'work/evs_gcc_independent'
    src = ROOT/'work/ref/evs/src/c-code'
    report = dict(encoder_sha256=digest(evs/'EVS_cod'),decoder_sha256=digest(evs/'EVS_dec'),
                  observer_sha256=digest(HERE/'observe.c'),adapter_sha256=digest(ROOT/'scripts/receiver_acelp_layout.py'))
    with TemporaryDirectory() as tmp:
        t = Path(tmp)
        files = [p for kind in ('lib_com','lib_dec') for p in sorted((src/kind).glob('*.c'))]
        hooks = ('read_indices','get_next_indice','Es_pred_dec','pit_decode','gain_dec_mless','dec_acelp_4t64')
        subprocess.run(['gcc','-std=gnu99','-fno-strict-aliasing','-O0',
                        *['-I'+str(src/p) for p in ('lib_com','lib_dec','lib_enc')],*files,HERE/'observe.c',
                        '-Wl,'+','.join('--wrap='+h for h in hooks),'-lm','-o',t/'observe'],check=True)
        authored_audio().tofile(t/'in.pcm')
        report['input_pcm_sha256'] = digest(t/'in.pcm')
        subprocess.run([evs/'EVS_cod','-q','-no_delay_cmp','-max_band','SWB','13200','32',
                        t/'in.pcm',t/'source.192'],check=True,capture_output=True)
        frames = np.fromfile(t/'source.192','<u2').reshape(-1,266)
        for variant in ('encoder_output','cycled_two_lsf_bits'):
            if variant=='cycled_two_lsf_bits':
                packed = np.packbits(frames[:,2:]==0x81,axis=1)
                selected = np.flatnonzero((packed[:,0] & 0xfc)==0x98)
                # Authored control: keep the original unsharpened signalling.
                # Cycle the two following clear LSF bits to exercise all 4 octets.
                frames[selected,8] = np.where(np.arange(len(selected)) & 2,0x81,0x7f)
                frames[selected,9] = np.where(np.arange(len(selected)) & 1,0x81,0x7f)
            words = np.packbits(frames[:,2:]==0x81,axis=1)
            frames.tofile(t/'test.192')
            flags = ['-q','-no_delay_cmp','32',t/'test.192']
            trace = subprocess.run([t/'observe',*flags,t/'trace.pcm'],check=True,capture_output=True,text=True)
            subprocess.run([evs/'EVS_dec',*flags,t/'stock.pcm'],check=True,capture_output=True)
            assert (t/'stock.pcm').read_bytes()==(t/'trace.pcm').read_bytes()
            modes = Counter(f'{b:02x}' for b in words[:,0] if (b&0xfc)==0x98)
            if variant=='cycled_two_lsf_bits':
                assert set(modes)=={'98','99','9a','9b'}
            report[variant]=dict(original_mode_octets=modes,g192_sha256=digest(t/'test.192'),
                                 matching_stock_pcm_sha256=digest(t/'stock.pcm'),
                                 fully_observed=check(words,trace.stderr,True),
                                 direct_projection=check(words,trace.stderr,False))
    output.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
