"""Fresh file-only EF0201 transmission, observed-only production speech, and offline stock."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.signal import welch
from threadpoolctl import threadpool_limits

from source_screen import HERE, AC, ROOT, FIELD, WORK, REFS, PROTO, SOURCES, sha, check, decode
from importlib.util import module_from_spec,spec_from_file_location
sys.path.insert(0,str(ROOT/'scripts'))
import listen_kcbs_iq as listen
sys.path.insert(0,str(AC/'partial-speech-rf'))
spec=spec_from_file_location('ef0201_source_sender',AC/'partial-speech-rf/transmit.py')
sender=module_from_spec(spec);spec.loader.exec_module(sender)
from render import read_test_projection

ENC=ROOT/'work/evs_gcc_independent/EVS_cod'
DEC=ROOT/'work/evs_gcc_independent/EVS_dec'
DREAM=ROOT/'work/dream-clear-control/dream'
RATE=32000


def capture(cmd, log, cwd):
    with log.open('wb') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,cwd=cwd)


def write(path,row):
    path.write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')


def bandwidth(pcm):
    f,p=welch(pcm.astype(float),fs=RATE,nperseg=2048,noverlap=1024,detrend='constant',scaling='spectrum')
    p[0]=0;cum=np.cumsum(p)/p.sum()
    return dict(ac_power_quantile_hz={str(q):float(f[np.searchsorted(cum,q)]) for q in (.95,.99)},
                fraction_4k_to_8k=float(np.sum(p[(f>=4000)&(f<8000)])/p.sum()),
                fraction_8k_to_16k=float(np.sum(p[f>=8000])/p.sum()))


def prepare(name,row,speech,state,seed,original=None):
    dest=WORK/name
    dest.mkdir(exist_ok=False)
    original=check(original or REFS/(name+'.mp3'),row.get('source_sha256',row.get('original_sha256')))
    a,b=(int(round(row['chosen'][k]*RATE)) for k in ('start','end'))
    raw=decode(original,RATE,'f32le')[a:b].astype(float)
    if len(raw)!=(b-a) or len(raw)%(60*640):raise ValueError('Unexpected original clip clock')
    n=len(raw)//640
    gain=min(.1/np.sqrt((raw**2).mean()),10**(-1/20)/np.max(abs(raw)))
    amplitude=np.rint(raw*(gain*32768))
    if np.max(abs(amplitude))>32767:raise ValueError('Input clipping')
    pcm=amplitude.astype('<i2');pcm.tofile(dest/'input.pcm')
    wavfile.write(dest/'input.wav',RATE,pcm)
    capture([ENC,'-q','-max_band','SWB','13200','32',dest/'input.pcm',dest/'speech.192'],dest/'encode.log',dest)
    capture([DEC,'-q','32',dest/'speech.192',dest/'stock.pcm'],dest/'decode.log',dest)
    stock=np.fromfile(dest/'stock.pcm',dtype='<i2')
    if len(stock)!=len(pcm):raise ValueError('Stock sample count mismatch')
    wavfile.write(dest/'stock.wav',RATE,stock)
    g=np.fromfile(dest/'speech.192',dtype='<u2').reshape(n,266)
    if not np.all(g[:,:2]==[0x6b21,264]):raise ValueError('Invalid G.192 shape')
    exposed=g[:,2:][:,np.repeat(sender.DIRECT_COLUMNS,8)]
    if not np.isin(exposed,[0x7f,0x81]).all():raise ValueError('Invalid observable G.192 bit')
    visible=np.packbits(exposed==0x81,axis=1)
    rows,filler=sender.pack(visible,seed)
    (dest/'rows.bin').write_bytes(rows)
    capture([sender.MODULATOR,dest/'rows.bin',dest/'challenge.wav'],dest/'modulate.log',dest)
    capture([sys.executable,'-B',AC/'vowel-rf/receive.py',dest/'challenge.wav',dest/'native','--dream',DREAM],
            dest/'receive.log',dest)
    ticks,seen=read_test_projection(dest/'native')
    mask=np.broadcast_to(sender.DIRECT_COLUMNS,(n//20,20,33))
    if not (np.array_equal(ticks,sender.FIRST_COUNTER*3+np.arange(n//20)) and np.array_equal(seen[:,sender.DIRECT_COLUMNS],visible)
            and seen.shape==(n,33) and not np.any(seen[:,~sender.DIRECT_COLUMNS])):raise ValueError('Incomplete RF recovery')
    np.savez_compressed(dest/'trimmed.npz',ticks=ticks,direct_octets=seen.reshape(-1,20,33),direct_octet_mask=mask)
    np.save(dest/'words.npy',seen)
    capture([sys.executable,'-B',ROOT/'scripts/estimate_kcbs_speech.py',dest/'trimmed.npz',dest/'released',
             '--waveform-speech'],dest/'released.log',dest)
    release=json.loads((dest/'released/report.json').read_bytes())
    artifact,=release['files']; released_file=dest/'released'/artifact['file']
    check(released_file,artifact['sha256'])
    sr,baseline=wavfile.read(released_file)
    if sr!=RATE or baseline.dtype!=np.int16 or baseline.shape!=pcm.shape or artifact['received_ranges']!=[[0,n]]:
        raise ValueError('Invalid released timeline')
    protected=speech.equalize_range(baseline,*state)
    if protected.dtype!=np.int16 or protected.shape!=pcm.shape:raise ValueError('Protected clock mismatch')
    wavfile.write(dest/'protected.wav',RATE,protected)
    modes,counts=np.unique(seen[:,0],return_counts=True)
    iq=sf.info(dest/'challenge.wav')
    if (iq.samplerate,iq.channels,iq.frames)!=(48000,2,(30+n//20+24)*19200):raise ValueError('IQ framing differs')
    rows=json.loads((dest/'native/report.json').read_bytes())
    result=dict(original_path=str(original.relative_to(ROOT)),source_sha256=sha(original),source_url=row['source_url'],
                source_rate=row['source_rate'],source_seconds=[a/RATE,b/RATE],actual_seconds=len(stock)/RATE,
                input_factor=float(gain),source_vad_seconds=sum(row['chosen']['speech_seconds_by_third']),
                screening=row['chosen'],bandwidth=bandwidth(pcm),native_20ms_words=n,observed_octets=n*22,
                missing_source_words=0,emission='authored EF0201 file-only, ordinary stock EVS SWB ceiling',
                source_mode_counts={f'{m:02x}':int(c) for m,c in zip(modes,counts)},relative_first_native_tick=int(ticks[0]),
                protection_graph_sha256=speech.GRAPH_SHA,protection_weights_sha256=speech.WEIGHT_SHA,
                stock_role='offline only, full unmodified 3GPP decoder output',stock_samples=len(stock),
                visible_row_major_sha256=sha256(visible.tobytes()).hexdigest(),
                filler_seed=seed,filler_sha256=sha256(filler.tobytes()).hexdigest(),iq_pairs=iq.frames,rf=rows,
                files={})
    for relative in ('input.pcm','input.wav','speech.192','stock.pcm','stock.wav','rows.bin','challenge.wav','trimmed.npz',
                     'native/direct-slots.npz','native/report.json','words.npy',str(released_file.relative_to(dest)),'protected.wav'):
        p=dest/relative;result['files'][relative]={'path':str(p.relative_to(ROOT)),'sha256':sha(p)}
    write(dest/'receipt.json',result)
    print(name,'rendered',n,result['observed_octets'],result['bandwidth'],flush=True)
    return result


def run():
    check(HERE/'protocol.md',PROTO)
    check(ENC,'3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7')
    check(sender.MODULATOR,'2bce8932cf906866341126d5d670c7ccabd3411af640cbc37899fea6775f12a3')
    reg=json.loads((WORK/'screen.json').read_bytes())
    if reg['protocol_sha256']!=PROTO or reg['script_sha256']!=sha(HERE/'source_screen.py'):
        raise ValueError('Original-only registration changed')
    speech,state=listen.prepare_speech(listen.GRAPH)
    sites={}
    for n,name in enumerate(('williams','reiff')):
        row=reg['sources'][name]
        if row['chosen'] is not None:sites[name]=prepare(name,row,speech,state,2026120509+n)
    if not sites:raise ValueError('Neither domestic aircheck passed the source speech evidence rule')
    pins={k:sha(p) for k,p in [('encoder',ENC),('decoder',DEC),('modulator',sender.MODULATOR),('dream',DREAM),
                                ('projection_receiver',AC/'vowel-rf/receive.py'),('pack',AC/'partial-speech-rf/transmit.py'),
                                ('speech_renderer',ROOT/'scripts/estimate_kcbs_speech.py')]}
    sealed=dict(protocol_sha256=PROTO,screen_sha256=sha(WORK/'screen.json'),prepare_sha256=sha(Path(__file__)),
                tool_sha256=pins,sources=sites)
    write(WORK/'sealed.json',sealed)
    print('seal',sha(WORK/'sealed.json'))


if __name__=='__main__':
    with threadpool_limits(1):run()
