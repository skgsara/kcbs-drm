"""Prepare eight fixed 60-second Seoul interview IQ fixtures and verify their received words."""
import argparse
import binascii
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ACOUSTICS = HERE.parent
sys.path.insert(0, str(ACOUSTICS / 'partial-speech-rf'))
from transmit import DIRECT_COLUMNS, FIRST_COUNTER, MODULATOR, pack

RECORDINGS = ('s05m16f1', 's10f17f1', 's15m22m1', 's20f24f1',
              's25m32f1', 's30f38m1', 's35m43f1', 's40f43f1')
OLD = ACOUSTICS / 'seoul-spectrum/receipt.json'
ARCHIVE = ROOT / 'work/dec01-iq/seoul-speech/sound-flac.zip'
WORK = ROOT / 'work/dec02-spectrum/speaker-diversity/holdouts'
ENCODER = ROOT / 'work/evs_gcc_independent/EVS_cod'
ENCODER_SHA = '3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7'
MODULATOR_SHA = '2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3'
REGISTRATION_SHA = '745db1ed6794bc097439553919f24264408f3ce836131e6c292c62c5f474ea07'
FRAMES = 3000
TICKS = FIRST_COUNTER * 3 + np.arange(FRAMES // 20)
SEED = 20270110


def digest(path):
    with path.open('rb') as src:
        return file_digest(src, 'sha256').hexdigest()


def fingerprint(data):
    return sha256(np.ascontiguousarray(data).tobytes()).hexdigest()


def save(path, values):
    encoded = (json.dumps(values, indent=2, allow_nan=False) + '\n').encode()
    if path.exists():
        if path.read_bytes() != encoded:
            raise ValueError(f'Existing receipt differs at {path}')
        return
    with path.open('xb') as f:
        f.write(encoded)


def register(work, archive):
    historical = [r['speaker'] for r in json.loads(OLD.read_bytes())['speakers']]
    roster = [s[:3] for s in RECORDINGS]
    if len(set(historical)) != 16 or len(set(roster)) != 8 or set(roster) & set(historical):
        raise ValueError('Unexpected historical speakers or overlapping holdouts')
    reg = dict(known_source='OpenSLR 113 Seoul Corpus recording 1', recordings=list(RECORDINGS),
               source_seconds_half_open=[0,60], rate_hz=32000, frame_count=FRAMES, source_rows=len(TICKS),
               leading_guards=30, trailing_guards=24, placeholder_seed_prefix=SEED, historical_seoul_speakers=historical)
    reg_path = work / 'registration.json'
    save(reg_path, reg)
    if digest(reg_path) != REGISTRATION_SHA:
        raise ValueError('Changed registered time, speaker, guard or seed')
    sources = {}
    with ZipFile(archive) as z:
        for name in RECORDINGS:
            info = z.getinfo(name + '.flac')
            raw = z.read(info)  # CRC checked by ZipFile before recording the full-source SHA.
            sources[name[:3]] = dict(recording=name, flac_sha256=sha256(raw).hexdigest(),
                                     zip_crc32=f'{info.CRC:08x}', flac_bytes=len(raw))
    pin = dict(registration_sha256=REGISTRATION_SHA, archive_sha256=digest(archive), sources=sources)
    save(work / 'sources.json', pin)
    return sources


def read_published_words(stream):
    rows = np.fromfile(stream, '<u2').reshape(FRAMES,266)
    if not (rows[:,:2] == [0x6b21,264]).all():
        raise ValueError('Unexpected encoder frame header')
    bits = rows[:,2:].reshape(FRAMES,33,8)[:,DIRECT_COLUMNS,:]
    if not ((bits == 0x7f) | (bits == 0x81)).all():
        raise ValueError('Unexpected public G.192 bit symbol')
    return np.packbits(bits == 0x81, axis=2).reshape(FRAMES,22)


def encode(archive, pin, directory):
    with ZipFile(archive) as z:
        raw = z.read(pin['recording'] + '.flac')
    if sha256(raw).hexdigest() != pin['flac_sha256']:
        raise ValueError('Original recording changed after source registration')
    with sf.SoundFile(BytesIO(raw)) as src:
        if src.channels != 1 or src.samplerate != 22050 or src.subtype != 'PCM_16' or src.frames < 60*22050:
            raise ValueError('Unexpected Seoul FLAC format or length')
        source_frames = src.frames
        samples = resample_poly(src.read(60*22050, dtype='float64'),640,441)
    rms, peak = np.sqrt(np.mean(samples**2)), np.max(np.abs(samples))
    gain = min(.1/rms, 10**(-1/20)/peak)
    pcm = np.clip(np.rint(samples * gain * 32768), -32768,32767).astype('<i2')
    if len(pcm) != FRAMES*640:
        raise ValueError('Incorrect input duration')
    input_file = directory/'input.pcm'
    pcm.tofile(input_file)
    stream = directory/'speech.192'
    subprocess.run([ENCODER,'-q','-max_band','SWB','13200','32',input_file,stream],
                   capture_output=True, check=True)
    return dict(original_flac_frames=source_frames, first_minute_rms=float(rms), first_minute_peak=float(peak),
                frozen_input_gain=float(gain)), read_published_words(stream)


def receive(iq, directory):
    native = directory/'rx/native'
    with TemporaryDirectory(dir=directory) as tmp:
        stage = Path(tmp)/'native'
        with (directory/'receive.log').open('w') as log:
            subprocess.run([sys.executable,'-B',ACOUSTICS/'vowel-rf/receive.py',iq,stage],
                           stdout=log,stderr=subprocess.STDOUT,check=True)
        native.parent.mkdir(exist_ok=True)
        stage.rename(native)
    return native


def verify_and_project(directory, native, expected_words):
    with np.load(native/'direct-slots.npz', allow_pickle=False) as data:
        ticks = data['ticks']
        speech = np.isin(ticks,TICKS)
        np.testing.assert_array_equal(ticks[speech], TICKS)
        np.testing.assert_array_equal(data['direct_octet_mask'][speech], np.broadcast_to(DIRECT_COLUMNS,(150,20,33)))
        if not data['packet_ok'][speech].all():
            raise ValueError('Incomplete RF source rows')
        received = data['direct_octets'][speech].reshape(FRAMES,33)
    with np.load(native/'transport/packets.npz',allow_pickle=False) as packets:
        np.testing.assert_array_equal(packets['ticks'],ticks)
        if not packets['packet_ok'][speech].all():
            raise ValueError('Missing IQ-derived speech packet')
        actual = packets['packets'][speech]
    submitted = np.fromfile(directory/'rows.bin',np.uint8).reshape(150,4,182)
    np.testing.assert_array_equal(actual, submitted[:,:,1:180])
    for packet in submitted.reshape(-1,182):
        crc = binascii.crc_hqx(packet[:-2].tobytes(),65535) ^ 65535
        if int.from_bytes(packet[-2:],'big') != crc:
            raise ValueError('Invalid source packet CRC')
    np.testing.assert_array_equal(received[:,DIRECT_COLUMNS], expected_words)
    # Only the receiver supplies the prediction arrays, including zero placeholders.
    words = np.where(DIRECT_COLUMNS,received,np.uint8(0))
    observed = np.broadcast_to(DIRECT_COLUMNS,words.shape)
    np.savez_compressed(directory/'projected.npz',words=words, observed=observed, coords=np.arange(FRAMES,dtype='<i8'))
    return fingerprint(words[:,DIRECT_COLUMNS])


def build_one(task):
    work,archive,name,pin = task
    folder = work/name
    folder.mkdir(exist_ok=True)
    manifest = folder/'manifest.json'
    if manifest.exists():
        row = json.loads(manifest.read_bytes())
        if (row['flac_sha256'] != pin['flac_sha256'] or row['code_sha256'] != digest(Path(__file__))
                or any(digest(folder/file) != value for file,value in row['files'].items())):
            raise ValueError(f'Existing fixture failed verification for {name}')
        return name,row
    source, visible = encode(archive,pin,folder)
    seed = [SEED,int(name[1:])]
    raw, filler = pack(visible,np.random.SeedSequence(seed))
    rows, iq = folder/'rows.bin', folder/'challenge.wav'
    rows.write_bytes(raw)
    with (folder/'modulation.log').open('w') as log:
        subprocess.run([MODULATOR,rows,iq],cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
    audio = sf.info(iq)
    if (audio.channels,audio.samplerate,audio.frames) != (2,48000,(30+150+24)*19200):
        raise ValueError('Incorrect IQ sample clock or guards')
    native = receive(iq,folder)
    direct_sha = verify_and_project(folder,native,visible)
    files = ('input.pcm','speech.192','rows.bin','challenge.wav','rx/native/direct-slots.npz',
             'rx/native/transport/packets.npz','projected.npz')
    row = dict(**pin,**source,code_sha256=digest(Path(__file__)),frames=FRAMES,received_packets=600,
               direct_octets_verified=66000,source_and_received_direct_sha256=direct_sha, placeholder_seed=seed,
               placeholder_sha256=fingerprint(filler),placeholder_octets=filler.size,iq_pairs=audio.frames,
               native_tick_half_open=[int(TICKS[0]),int(TICKS[-1]+1)],
               files={file:digest(folder/file) for file in files})
    save(manifest,row)
    print(f'{name} verified 3,000 words, 66,000 direct octets, 600/600 source packets',flush=True)
    return name,row


def main(work, archive, workers):
    work.mkdir(exist_ok=True,parents=True)
    sources = register(work,archive)
    if digest(ENCODER) != ENCODER_SHA or digest(MODULATOR) != MODULATOR_SHA:
        raise ValueError('Unexpected stock encoder or authored-IQ modulator')
    tasks=[(work,archive,name,pin) for name,pin in sources.items()]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        assembled = dict(pool.map(build_one,tasks))
    if len({r['placeholder_sha256'] for r in assembled.values()}) != 8:
        raise ValueError('Random placeholder fills must differ across speakers')
    save(work/'manifest.json',dict(registration_sha256=REGISTRATION_SHA,sources_manifest_sha256=digest(work/'sources.json'),
         encoder_sha256=ENCODER_SHA,modulator_sha256=MODULATOR_SHA,receiver_sha256=digest(ACOUSTICS/'vowel-rf/receive.py'),
         holdout_code_sha256=digest(Path(__file__)),speakers=list(assembled),
         receipts={name:digest(work/name/'manifest.json') for name in assembled},
         frames=sum(r['frames'] for r in assembled.values()),direct_octets_verified=sum(r['direct_octets_verified'] for r in assembled.values()),
         received_source_packets=sum(r['received_packets'] for r in assembled.values())))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--archive',type=Path,default=ARCHIVE)
    p.add_argument('--workers',type=int,default=3)
    args = p.parse_args()
    main(args.work.resolve(),args.archive.resolve(),args.workers)
