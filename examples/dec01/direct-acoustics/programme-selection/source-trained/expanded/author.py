"""Build and transmit the registered continuous eight-source holdout into two offline IQ files."""
from hashlib import sha256
from io import BytesIO
from math import gcd
from pathlib import Path
import subprocess
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

import study as s
import controls_prepare as tx

CUTS = (("126588",3,12),("s02",120,10),("011204",4,14),("s07",150,12),
        ("054465",6,10),("s04",180,14),("086634",5,12),("s09",210,12))


def run():
    s.register()
    dest = s.WORK/"authored"
    dest.mkdir(parents=True,exist_ok=False)
    known = s.read(s.AC/"music-donor-spectrum/artist-diversity/recording-spectrum/sources.json")["sources"]
    music = {str(r["track_id"]).zfill(6):r for r in known}
    artists = set(r["artist_id"] for r in s.read(s.FIELD/"music-artist-diversity/stock/stock.json")["sources"] if r["role"]=="training")
    sources = s.read(s.FIELD/"speaker-diversity/donors/manifest.json")
    assert not set(x[0] for x in CUTS)&set(sources["familiar"]+sources["fresh"])
    taper = np.sin(np.linspace(0,np.pi/2,160))**2
    position = 0
    waves,scenes = [],[]
    with ZipFile(s.checked(tx.ARCHIVE,sources["zip_sha256"])) as archive:
        for name,start,duration in CUTS:
            if name in music:
                entry = music[name]
                assert entry["artist_id"] not in artists
                pin = entry["source_sha256"]
                path = s.checked(s.FIELD/"music-artist-diversity/audio"/(name+".mp3"),pin)
                file = sf.SoundFile(path)
                kind,artist = "music",entry["artist_id"]
            else:
                fn, = [k for k in archive.namelist() if k.startswith(name) and k.endswith("1.flac")]
                data = archive.read(fn)
                file = sf.SoundFile(BytesIO(data))
                pin,kind,artist = sha256(data).hexdigest(),"speech",name
            with file:
                fs = file.samplerate
                file.seek(start*fs)
                raw = file.read(duration*fs,dtype="float64",always_2d=True)
            assert len(raw)==duration*fs
            div = gcd(fs,32000)
            x = resample_poly(raw.mean(axis=1),32000//div,fs//div)
            gain = min(.1/np.sqrt(np.mean(x*x)),10**(-1/20)/abs(x).max())
            x *= gain
            x[:160] *= taper
            x[-160:] *= taper[::-1]
            waves.append(np.clip(np.rint(x*32768),-32768,32767).astype("<i2"))
            scenes.append(dict(source=name,name=name,kind=kind,source_artist=artist,source_sha256=pin,
                               source_start_s=start,start_word=position,end_word=position+duration*50,gain=float(gain)))
            position += duration*50
    assert position==4800
    samples = np.concatenate(waves)
    samples.tofile(dest/"input.pcm")
    encoder = s.checked(s.ROOT/"work/evs_gcc_independent/EVS_cod",tx.ENC_SHA)
    stream = dest/"programme.192"
    subprocess.run([encoder,"-q","-max_band","SWB","13200","32",dest/"input.pcm",stream],capture_output=True,check=True)
    rows = np.fromfile(stream,"<u2").reshape(position,266)
    assert np.all(rows[:,:2]==[0x6b21,264])
    bits = rows[:,2:][:,np.repeat(tx.DIRECT_COLUMNS,8)]
    assert np.isin(bits,[0x007f,0x0081]).all()
    visible = np.packbits(bits==0x0081,axis=1)
    mod = s.checked(tx.MODULATOR,tx.MOD_SHA)
    variants = {}
    for seq,name in enumerate(("a","b"),1):
        folder = dest/name
        folder.mkdir()
        packets,filler = tx.pack(visible,[2026120327,seq])
        packet = folder/"rows.bin"
        packet.write_bytes(packets)
        iq = folder/"challenge.wav"
        with (folder/"modulation.log").open("w") as log:
            subprocess.run([mod,packet,iq],cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
        info = sf.info(iq)
        assert (info.samplerate,info.channels,info.frames)==(48000,2,(30+240+24)*19200)
        variants[name] = dict(iq_sha256=s.digest(iq),physical_pairs=info.frames,filler=tx.raw(filler),rows=s.digest(packet))
    assert variants["a"]["iq_sha256"]!=variants["b"]["iq_sha256"] and variants["a"]["filler"]!=variants["b"]["filler"]
    report = dict(protocol=s.REG,evaluation=s.EVAL,encoder_sha256=tx.ENC_SHA,modulator_sha256=tx.MOD_SHA,
                  source_code=s.digest(Path(__file__)),segments=scenes,words=position,first_native_word=90000000,
                  input_pcm=s.digest(dest/"input.pcm"),encoded=s.digest(stream),direct_octets=tx.raw(visible),variants=variants)
    s.write(dest/"generation.json",report)
    s.write(s.HERE/"transmission.json",report)


if __name__=="__main__":
    run()
