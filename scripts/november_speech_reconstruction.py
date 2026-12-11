"""Test alternative packet-loss reconstruction, not recovery of missing keys.

Copies ONLY whole CRC-supported role-0 packets for unknown temporal slots. Uses
actual encoded reference controls with the same 75% loss pattern and STOI/eSTOI.
A method must beat native PLC on BOTH selection controls and a third held-out
control before a target WAV is retained.
Target audio remains unverified: original role-1/2/3 frames are not recovered.

Loss pattern and methods. Slots are 20 ms. Only the role-0 slot of each four-slot cycle
(slots 0, 4, 8, ...) has a packet. native_plc writes the other three slots as erasures, so
the decoder conceals them. previous_packet fills every slot with the role-0 packet of its
own cycle. nearest_packet fills slot 1 of a cycle from the role-0 packet before it, and
slots 2 and 3 from the next role-0 packet, up to the last one. Decoding uses the reference
EVS decoder at 32 kHz output.

Controls. FFmpeg cuts 12 s from the reference recording at 300, 780 and 500 s and
resamples each cut to 32 kHz mono. The reference EVS encoder codes each cut at 13.2 kbps with
-max_band SWB, which gives 600 packets of 264 bits. The truth is the decode of all 600
packets. The cuts at 300 s and 780 s are the selection controls. The cut at 500 s is the
held-out control. STOI and eSTOI (pystoi) skip the first 0.24 s and the last 0.12 s and
fit no lag or gain. A method passes a control when its eSTOI is at least the native_plc
eSTOI plus 0.01, its STOI is at least the native_plc STOI, and at most 0.001 of its
samples reach full scale (absolute value 32767 or more).

Targets. The November 25 counter ranges 43709920-43709921 and 43709964-43709966 are
decoded with each method that passed all three controls. Every group in them must have
CRC-supported ks[0..10]. Each group gives 15 role-0 packets: for data unit phases 0, 1, 2
and cycles 0 to 4, the 32 bytes from offset 7+131*cycle with keyed bytes 0, 3, ..., 30
XORed with ks[0..10], and the mode byte at offset 2+cycle. A target decode with more than
0.001 of its samples at full scale is rejected as target_clipping and is not written.

Inputs:
--out DIR (required): output directory. A relative path is taken from the repository
root. It must not exist yet; the script creates it and any missing parents.
work/live/session_20261125T054037Z/ref_20261125T054037Z.ts is the reference recording.
FFmpeg reads its first audio stream for the three controls.
work/nov25_decode_salvaged/groups.npz has counters and du (data units) of the targets.
work/nov25_repeated_text/keys.npz has counters, ks and crc_supported of the targets.
work/ref/evs/build/EVS_cod.exe and EVS_dec.exe are the reference EVS encoder and decoder.
Each call has a 90 s timeout, and a call that fails raises RuntimeError.
All paths above are relative to the repository root. FFmpeg must be on the PATH.

Outputs:
DIR/UNVERIFIED_RECONSTRUCTION_<method>_<start>-<end>.wav is written for each target range
and passing method that is not rejected. Each is mono 16-bit PCM at 32 kHz.
DIR/report.json has controls (stoi, estoi and clipped_fraction per method and offset),
selection_offsets [300, 780], holdout_offset 500, selected_before_holdout,
passed_methods, target_outputs (file and seconds, or the rejection) and a note. The note
says that the scores apply only to the known control audio, that no new keys are
recovered, and that target intelligibility and broadcast correspondence are unverified.
DIR/calls.json has every FFmpeg, encoder and decoder command with its return code and
the last 1600 characters of its stderr.
The script prints one JSON line per control and then the report. A temporary directory
inside DIR holds the streams and is removed at the end.

Used by:
No record under docs/ or examples/ cites this script.
Tests: scripts/test_speech_reconstruction.py checks write_stream for the three methods.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


RATE = 32000
FRAME = RATE//50
DEC = ROOT/'work/ref/evs/build/EVS_dec.exe'
ENC = ROOT/'work/ref/evs/build/EVS_cod.exe'


def call(command, log):
    p = subprocess.run([str(x) for x in command], capture_output=True, timeout=90)
    log.append(dict(command=list(map(str, command)), returncode=p.returncode,
                    stderr=p.stderr.decode('utf-8', errors='replace')[-1600:]))
    if p.returncode:
        raise RuntimeError(log[-1])


def write_stream(path, frames, method):
    slots = np.arange(len(frames))
    if method == 'native_plc':
        sources = slots
        keep = slots % 4 == 0
    elif method == 'previous_packet':
        sources = slots//4*4
        keep = np.ones(len(frames), bool)
    elif method == 'nearest_packet':
        sources = np.minimum((slots+2)//4*4, (len(frames)-1)//4*4)
        keep = np.ones(len(frames), bool)
    else:
        raise ValueError(method)
    bits = np.unpackbits(frames[sources], axis=1)
    with path.open('wb') as f:
        for b,good in zip(bits,keep):
            if good:
                f.write(np.array([0x6b21,264],'<u2').tobytes())
                f.write(np.where(b,0x81,0x7f).astype('<u2').tobytes())
            else:
                f.write(np.array([0x6b20,0],'<u2').tobytes())


def decode(tmp, frames, method, log):
    stream, raw = tmp/'input.192', tmp/'output.raw'
    write_stream(stream, frames, method)
    call([DEC,'-q','-no_delay_cmp',32,stream,raw],log)
    pcm = np.fromfile(raw,'<i2')
    assert len(pcm) == len(frames)*FRAME
    return pcm


def control(tmp, seconds, log):
    source = ROOT/'work/live/session_20261125T054037Z/ref_20261125T054037Z.ts'
    raw, encoded, decoded = tmp/'reference.raw',tmp/'reference.192',tmp/'truth.raw'
    samples = 12*RATE
    call(['ffmpeg','-nostdin','-v','error','-y','-ss',seconds,'-i',source,
          '-map','0:a:0','-af',f'aresample={RATE},atrim=end_sample={samples}',
          '-t',14,'-ac',1,'-ar',RATE,'-f','s16le',raw],log)
    assert raw.stat().st_size == samples*2
    call([ENC,'-q','-no_delay_cmp','-max_band','SWB',13200,32,raw,encoded],log)
    words = np.fromfile(encoded,'<u2').reshape(-1,266)
    assert len(words) == 600 and np.all(words[:,0] == 0x6b21) and np.all(words[:,1] == 264)
    frames = np.packbits(words[:,2:] == 0x81,axis=1)
    call([DEC,'-q','-no_delay_cmp',32,encoded,decoded],log)
    truth = np.fromfile(decoded,'<i2')
    assert len(truth) == samples
    return frames,truth


def _stoi(*args, **kwargs):
    from pystoi import stoi          # imported on use: only scoring needs it
    return stoi(*args, **kwargs)


def metrics(pcm,truth):
    # Common startup/tail exclusion; no fitted lag or gain.
    x = truth[int(.24*RATE):-int(.12*RATE)].astype(float)/32768
    y = pcm[int(.24*RATE):-int(.12*RATE)].astype(float)/32768
    return dict(stoi=float(_stoi(x,y,RATE,extended=False)),
                estoi=float(_stoi(x,y,RATE,extended=True)),
                clipped_fraction=float(np.mean(np.abs(pcm.astype(float)) >= 32767)))


def target(start,end):
    counters = np.arange(start,end+1)
    with np.load(ROOT/'work/nov25_decode_salvaged/groups.npz') as d:
        ix = np.searchsorted(d['counters'],counters)
        assert np.array_equal(d['counters'][ix],counters)
        du = d['du'][ix].copy()
    with np.load(ROOT/'work/nov25_repeated_text/keys.npz') as d:
        ix = np.searchsorted(d['counters'],counters)
        assert np.array_equal(d['counters'][ix],counters)
        assert d['crc_supported'][ix,:11].all()
        keys = d['ks'][ix,:11].copy()
    p = np.stack([du[:,q,7+131*c:39+131*c] for q in range(3) for c in range(5)],axis=1)
    p[:,:,::3] ^= keys[:,None,:]
    modes = np.stack([du[:,q,2+c] for q in range(3) for c in range(5)],axis=1)
    f = np.zeros((len(counters)*60,33),np.uint8)
    f[::4] = np.column_stack((modes.reshape(-1),p.reshape(-1,32)))
    return f


def save_wav(path,pcm):
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,RATE,0,'NONE','not compressed'))
        w.writeframes(pcm.astype('<i2').tobytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',required=True)
    a = ap.parse_args()
    out = (ROOT/a.out).resolve(); out.mkdir(parents=True,exist_ok=False)
    log,results = [],[]
    methods = ('native_plc','previous_packet','nearest_packet')
    with tempfile.TemporaryDirectory(dir=out) as td:
        td = Path(td)
        for seconds in (300,780,500):
            frames,truth = control(td,seconds,log)
            scores = {m:metrics(decode(td,frames,m,log),truth) for m in methods}
            results.append(dict(reference_seconds=seconds,scores=scores))
            print(json.dumps(results[-1]),flush=True)
        def passes(method, control_results):
            return all(r['scores'][method]['estoi'] >= r['scores']['native_plc']['estoi']+.01 and
                       r['scores'][method]['stoi'] >= r['scores']['native_plc']['stoi'] and
                       r['scores'][method]['clipped_fraction'] <= .001 for r in control_results)
        selected = [m for m in methods[1:] if passes(m, results[:2])]
        passed = [m for m in selected if passes(m, results[2:])]
        target_outputs = []
        for start,end in ((43709920,43709921),(43709964,43709966)):
            frames = target(start,end)
            for method in passed:
                pcm = decode(td,frames,method,log)
                clipped = float(np.mean(np.abs(pcm.astype(float)) >= 32767))
                if clipped > .001:
                    target_outputs.append(dict(start=start,end=end,method=method,rejected='target_clipping'))
                    continue
                path = out/f'UNVERIFIED_RECONSTRUCTION_{method}_{start}-{end}.wav'
                save_wav(path,pcm)
                target_outputs.append(dict(start=start,end=end,method=method,file=path.name,
                                           seconds=len(pcm)/RATE,clipped_fraction=clipped))
        report = dict(controls=results,selection_offsets=[300,780],holdout_offset=500,
                      selected_before_holdout=selected,passed_methods=passed,target_outputs=target_outputs,
                      note='STOI/eSTOI are measured only against known encoded control audio. '
                           'No new keys recovered; copied packets replace unknown slots. '
                           'Target intelligibility and broadcast correspondence are unverified.')
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        (out/'calls.json').write_text(json.dumps(log,indent=2),encoding='utf-8')
        print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    main()
