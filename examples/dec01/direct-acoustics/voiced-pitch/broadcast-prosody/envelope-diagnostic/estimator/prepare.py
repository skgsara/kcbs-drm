"""Assemble aligned public-studio pairs and directly received 22-octet word evidence."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
PROSODY=HERE.parents[1]
sys.path.insert(0,str(PROSODY))
from forecast import AC,FIELD,ROOT,checked,read,save,sha
from voiced import frequencies_from_words
from kcbs_harmonic_speech import synthesize

OUT=FIELD/'broadcast-prosody/envelope-estimator'


def item(path):
    return dict(path=str(path.relative_to(ROOT)),sha256=sha(path))


def programme_projection(folder,spec,out):
    local=checked(folder/'projected.npz',spec['files']['projected.npz'])
    src=checked(folder/'rx/native/direct-slots.npz',spec['files']['rx/native/direct-slots.npz'])
    begin,end=spec['native_tick_half_open']
    with np.load(src,allow_pickle=False) as native, np.load(local,allow_pickle=False) as z:
        ticks=native['ticks']
        expected=np.arange(begin,end)
        index=np.searchsorted(ticks,expected)
        if len(index)!=150 or np.any(index>=len(ticks)) or not np.array_equal(ticks[index],expected):
            raise ValueError('Missing programme ticks in RF projection')
        data=native['direct_octets'][index]
        known=native['direct_octet_mask'][index]
        if data.shape!=(150,20,33) or known.shape!=data.shape:
            raise ValueError('Invalid RF programme projection shape')
        mask=np.broadcast_to(np.arange(33)%3!=1,(3000,33))
        np.testing.assert_array_equal(known.reshape(-1,33),mask)
        np.testing.assert_array_equal(z['observed'],mask)
        np.testing.assert_array_equal(z['words'],data.reshape(-1,33))
        np.testing.assert_array_equal(z['coords'],np.arange(3000))
        np.savez_compressed(out,ticks=ticks[index],direct_octets=data,direct_octet_mask=known)
        return local,src,int(begin)*20,len(index)*20,len(ticks)-len(index)


def stock_wave(name,spec,decoder,stream,temp,path):
    pin=spec['reference_pcm_s16le_sha256']
    cached=FIELD/'north-korean-narration/seoul'/name/'stock.pcm'
    if cached.is_file() and sha(cached)==pin:
        source=cached
    else:
        source=temp/(name+'-stock.pcm')
        subprocess.run([decoder,'-q','32',stream,source],check=True,capture_output=True)
    samples=np.fromfile(checked(source,pin),'<i2')
    if len(samples)!=spec['reference_samples'] or len(samples)!=3000*640:
        raise ValueError('Stock waveform does not have one word per 640 samples')
    wavfile.write(path,32000,samples)
    fs,roundtrip=wavfile.read(path,mmap=True)
    np.testing.assert_array_equal(samples,roundtrip)
    assert fs==32000 and roundtrip.dtype==np.int16
    return pin


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    records=read(AC/'waveform-speech-objective/level-calibration/fresh-eight.json')
    headroom=read(AC/'contextual-speech/waveform-objective/headroom/forecasts.json')['sources']
    decoder=checked(ROOT/'work/evs_gcc_independent/EVS_dec',records['decoder_sha256'])
    baseline_pins=read(PROSODY/'unvoiced-envelope/selection.json')['development']
    sources={}
    with TemporaryDirectory(dir=OUT) as scratch:
        temp=Path(scratch)
        for spec in records['sources']:
            name=spec['source']
            folder=FIELD/'speaker-diversity/holdouts'/name
            source_manifest=checked(folder/'manifest.json',spec['receiver']['fixture_manifest_sha256'])
            meta=read(source_manifest)
            direct=OUT/f'{name}-programme-slots.npz'
            local,full,first,n,guards=programme_projection(folder,meta,direct)
            if sha(full)!=spec['receiver']['direct_projection_sha256']:
                raise ValueError('Carrier source refers to a different RF projection')
            orig=headroom[name]['candidate']
            dry=checked(ROOT/orig['path'],orig['sha256'])
            phase,pitch=frequencies_from_words(local)
            carrier=OUT/f'{name}-carrier.wav'
            levels=synthesize(dry,carrier,pitch,phase,temp/(name+'-carrier.raw'))
            if sha(carrier)!=baseline_pins[name]['baseline']['sha256']:
                raise ValueError('4 kHz signed carrier differs from the independently checked playback baseline')
            rate,pcm=wavfile.read(carrier,mmap=True)
            if rate!=32000 or pcm.shape!=(n*640,) or pcm.dtype!=np.int16:
                raise ValueError('Carrier sample clock differs from RF word clock')
            stream=checked(folder/'speech.192',spec['reference_stream_sha256'])
            stock=OUT/f'{name}-stock.wav'
            stock_pin=stock_wave(name,spec,decoder,stream,temp,stock)
            sources[name]=dict(direct=item(direct),carrier=item(carrier),stock=item(stock),first=first,words=n,
                sample_rate=rate,samples=n*640,harmonic_phase_origin=phase,harmonic_words=levels['harmonic_words'],
                native_source=item(full),local_projection=item(local),source_manifest=item(source_manifest),
                contextual_input=item(dry),excluded_guard_ticks=guards,stock_pcm_s16le_sha256=stock_pin)
            print(name,first,n,guards,flush=True)
    assert set(sources)=={f's{i:02d}' for i in range(5,41,5)}
    save(HERE/'studio.json',dict(preparation=sha(Path(__file__)),sources=sources))


if __name__=='__main__':
    main()
