"""Demodulate one authored IQ, deliver both speech estimates, and seal the stock controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

from transmission import DIRECT_COLUMNS, FIRST_COUNTER, HERE, HOP, PROTOCOL, ROOT, WORK, check, digest, save


def receive(iq, work):
    # The synthetic service uses acquisition guards in a separate counter range.
    native = work/'native'
    if not native.exists():
        with (work/'receive.log').open('w') as log:
            subprocess.run([sys.executable,'-B',HERE.parent/'vowel-rf/receive.py',iq,native],
                           stdout=log,stderr=subprocess.STDOUT,check=True)
    projection = native/'direct-slots.npz'
    with np.load(projection,allow_pickle=False) as z:
        ticks = z['ticks']
        start = int(np.searchsorted(ticks,FIRST_COUNTER*3))
        if start == len(ticks) or ticks[start]!=FIRST_COUNTER*3:
            raise ValueError('fixture transmission did not lock')
        gap = np.flatnonzero(np.diff(ticks[start:])!=1)
        stop = start + int(gap[0])+1 if len(gap) else len(ticks)
        take = slice(start,stop)
        rows, mask = z['direct_octets'][take], z['direct_octet_mask'][take]
        if not z['packet_ok'][take].all() or not np.array_equal(mask,np.broadcast_to(DIRECT_COLUMNS,rows.shape)):
            raise ValueError('source has missing packets or direct octets')
        path = work/'programme-slots.npz'
        with path.open('xb') as out:
            np.savez_compressed(out,ticks=ticks[take],direct_octets=rows,direct_octet_mask=mask)
    def render(arm):
        command = [sys.executable,'-B',ROOT/'scripts/estimate_kcbs_speech.py',path,work/arm]
        if arm=='waveform':
            command.append('--waveform-speech')
        with (work/(arm+'.log')).open('w') as log:
            subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(render,('baseline','waveform')))


def seal_controls(work, protocol=PROTOCOL):
    sender = json.loads((work/'sender.json').read_bytes())
    check(work/'challenge.wav',sender['iq_sha256'])
    check(work/'rows.bin',sender['packets_sha256'])
    if sender['protocol_sha256']!=protocol:
        raise ValueError('different sender protocol')
    wires = (work/'rows.bin').read_bytes()
    submitted = np.frombuffer(wires,'u1').reshape(-1,4,182)
    with (work/'native/rf/msc.bin').open('rb') as f:
        native_rows = []
        while length := f.read(4):
            size, = struct.unpack('<I',length)
            row = f.read(size)
            if len(row)!=size or size!=728:
                raise ValueError('unexpected Dream data row')
            native_rows.append(row)
    air = b''.join(native_rows)
    start = air.find(wires)
    if start<0 or start%728 or air.count(wires)!=1:
        raise ValueError('full packet wires differ from original IQ')
    with np.load(work/'native/transport/packets.npz',allow_pickle=False) as z:
        tick = FIRST_COUNTER*3 + np.arange(len(submitted))
        selected = np.searchsorted(z['ticks'],tick)
        np.testing.assert_array_equal(z['ticks'][selected],tick)
        packets = z['packets'][selected]
        if not z['packet_ok'][selected].all() or not np.array_equal(packets,submitted[:,:,1:180]):
            raise ValueError('CRC-accepted packet payload differs from the original')
    with np.load(work/'programme-slots.npz',allow_pickle=False) as z:
        observed = z['direct_octets'][:,:,DIRECT_COLUMNS]
        if sha256(observed.tobytes()).hexdigest()!=sender['visible_sha256'] or observed.size!=sender['source_words']*22:
            raise ValueError('different projected speech octets')
    files = {}
    for arm in ('baseline','waveform'):
        report = json.loads((work/arm/'report.json').read_bytes())
        entry, = report['files']
        if report['silence_samples'] or entry['received_ranges']!=[[0,sender['source_words']]]:
            raise ValueError('incomplete estimated timeline')
        wave = work/arm/entry['file']
        check(wave,entry['sha256'])
        files[arm] = dict(path=str(wave.relative_to(work)),sha256=entry['sha256'])
    # Only evaluation reads the complete source EVS, after the two delivered estimates are closed.
    decoder = check(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    stream = check(work/'speech.192',sender['stream_sha256'])
    subprocess.run([decoder,'-q','32',stream,work/'stock.pcm'],capture_output=True,check=True)
    pcm = np.fromfile(work/'stock.pcm','<i2')
    if pcm.shape != (sender['source_words']*HOP,):
        raise ValueError('incorrect stock sample clock')
    with (work/'stock.wav').open('xb') as f:
        wavfile.write(f,32000,pcm)
    check(work/'clean.wav',sender['clean_wav_sha256'])
    for arm in ('clean','stock'):
        wave = work/(arm+'.wav')
        files[arm] = dict(path=wave.name,sha256=digest(wave))
    save(work/'frozen.json',dict(protocol_sha256=protocol,iq_sha256=sender['iq_sha256'],sample_rate=32000,samples=len(pcm),
         native_sha256=digest(work/'native/direct-slots.npz'),projection_sha256=digest(work/'programme-slots.npz'),
         source_words=sender['source_words'],received_packets=packets.shape[0]*4,received_octets=observed.size,
         sender_sha256=digest(work/'sender.json'),utterances=sender['utterances'],files=files))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--seal-only',action='store_true',help='verify already rendered estimates against the received packets')
    args = p.parse_args()
    folder = args.work.resolve()
    check(HERE/'protocol.md',PROTOCOL)
    if not args.seal_only:
        receive(folder/'challenge.wav',folder)
    seal_controls(folder)
