"""Freeze both shipped receiver estimates, then produce matched stock and clean controls."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import file_digest,sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
OLD=ROOT/'work/dec02-spectrum/korean-readback'
WORK=OLD/'bandwidth-control'
PROTO='062605c0c63db33846a28c621e4a19bd3afbf1d5f98159a8014eb553af1a11db'
ORIGINAL='5ec487bea2c0cbea52978615e5a422ab416ceab6b94d15da78098d5585444248'
DECODER='e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
OLD_STREAM='fbbfb0d50023385f8ee10aaac417166a9a33ec668a6bf4fcf08729369fd66b53'
SOURCE='57851e91ecfe14c35f0c5ab0fb9eebb422081c5f4b250e7976499850985a198f'
ARMS=('baseline','waveform')
N,HOP,RATE=15660,640,32000


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(path,sha):
    if digest(path)!=sha:
        raise ValueError('unexpected checksum for '+str(path))
    return path


def read(path):
    return json.loads(path.read_bytes())


def write(path,record):
    with path.open('x') as f:
        json.dump(record,f,indent=2,allow_nan=False)
        f.write('\n')


def old_seal():
    return read(check(OLD/'frozen.json',ORIGINAL))


def track_wav(directory):
    report=read(directory/'report.json')
    row,=report['files']
    if (row['first_native_tick']!=4500000 or row['first_slot'] or row['received_ranges']!=[[0,N]]
            or row['timeline_slots']!=N or row['silence_samples'] or report['received_slots']!=N
            or report['rate_hz']!=RATE or report['estimated_samples']!=N*HOP):
        raise ValueError('wrong programme timing in '+str(directory))
    path=check(directory/row['file'],row['sha256'])
    rate,pcm=wavfile.read(path,mmap=True)
    if rate!=RATE or pcm.shape!=(N*HOP,) or pcm.dtype!=np.int16:
        raise ValueError('wrong delivered WAV format or length')
    return path,pcm,report


def render_raw(projection,out,raw_file,arm):
    """Observe pre-limiting values without changing the official render function or delivered WAV."""
    sys.path.insert(0,str(ROOT/'scripts'))
    import estimate_kcbs_speech as official
    sys.path.insert(0,str(HERE.parents[1]/'intelligibility-training'))
    from receiver import estimate
    coords,words=official.observed(projection)
    np.testing.assert_array_equal(coords,90000000+np.arange(N))
    check(official.MODEL,official.MODEL_SHA)
    if arm=='waveform':
        profile,fold_sha=official.load_waveform_profile()
        predictor=partial(estimate,spectrum_profile=profile)
    else:
        predictor,fold_sha=estimate,None
    raw_file.parent.mkdir(parents=True,exist_ok=True)
    if raw_file.exists():
        raise FileExistsError(raw_file)
    raw=np.lib.format.open_memmap(raw_file,mode='w+',dtype='<f8',shape=(N*HOP,))
    blocks=[]
    def observe(context,model):
        start=len(blocks)*6000
        end=min(start+6000,N)
        left,right=max(0,start-50),min(N,end+50)
        np.testing.assert_array_equal(context,words[left:right])
        no_gain,audit=predictor(context,model)
        raw[start*HOP:end*HOP]=no_gain[(start-left)*HOP:(end-left)*HOP]*audit['gain']
        blocks.append(dict(start_word=start,end_word=end,left_word=left,right_word=right,gain=audit['gain']))
        return no_gain,audit
    official.render(projection,out,observe,waveform_profile_sha256=fold_sha)
    raw.flush()
    path,pcm,report=track_wav(out)
    integer=np.rint(raw)
    np.testing.assert_array_equal(pcm,np.clip(integer,-32767,32767).astype('<i2'))
    count=int(np.count_nonzero(np.abs(integer)>32767))
    if count!=report['saturated_samples'] or len(blocks)!=3:
        raise ValueError('different clipping count or incomplete observed blocks')
    return dict(wav_sha256=digest(path),raw_file_sha256=digest(raw_file),samples=pcm.size,
                saturated_samples=count,whole_gain=blocks[0]['gain'],render_blocks=blocks)


def raw_job(projection,out,raw_file,arm):
    with threadpool_limits(limits=1):
        return render_raw(projection,out,raw_file,arm)


def prior(work):
    check(HERE/'protocol.md',PROTO)
    seal=old_seal()
    projection=check(OLD/'programme-slots.npz',seal['projection_sha256'])
    directory=work/'native-audit'
    directory.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={a:pool.submit(raw_job,projection,directory/a,directory/(a+'.npy'),a) for a in ARMS}
        profiles={k:j.result() for k,j in jobs.items()}
    for arm,r in profiles.items():
        if r['wav_sha256']!=seal['files'][arm]['sha256']:
            raise ValueError('native audit did not reproduce archived bundled WAV for '+arm)
    write(directory/'receipt.json',dict(projection_sha256=digest(projection),profiles=profiles))


def canonical(projection,folder,arm):
    cmd=[sys.executable,'-B',str(ROOT/'scripts/estimate_kcbs_speech.py'),str(projection),str(folder)]
    if arm=='waveform':
        cmd.append('--waveform-speech')
    with folder.with_suffix('.log').open('x') as f:
        subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
    return track_wav(folder)[0]


def freeze(work):
    check(HERE/'protocol.md',PROTO)
    tx=read(work/'transmitter.json')
    old=old_seal()
    direct={}
    for label in ('a','b'):
        pin=tx['variants'][label]
        path=check(work/label/'programme-slots.npz',pin['projection_sha256'])
        check(work/label/'challenge.wav',pin['iq_sha256'])
        with np.load(path,allow_pickle=False) as z:
            ticks,word,mask=z['ticks'],z['direct_octets'],z['direct_octet_mask']
            visible=np.arange(33)%3!=1
            np.testing.assert_array_equal(ticks,4500000+np.arange(N//20))
            np.testing.assert_array_equal(mask,np.broadcast_to(visible,(N//20,20,33)))
            if np.any(word[:,:,~visible]) or sha256(word[:,:,visible].tobytes()).hexdigest()!=pin['visible_sha256']:
                raise ValueError('different received payload projection')
            direct[label]=word
    np.testing.assert_array_equal(direct['a'],direct['b'])
    rawdir=work/'forced-audit'
    rawdir.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs={a:pool.submit(canonical,work/'a/programme-slots.npz',work/a,a) for a in ARMS}
        raw_jobs={a:pool.submit(raw_job,work/'b/programme-slots.npz',rawdir/a,rawdir/(a+'.npy'),a) for a in ARMS}
        lanes={a:j.result() for a,j in jobs.items()}
        audit={a:j.result() for a,j in raw_jobs.items()}
    files={}
    for a in ARMS:
        if digest(lanes[a])!=audit[a]['wav_sha256']:
            raise ValueError('changed filler affected receiver output for '+a)
        files[a]=dict(path=str(lanes[a].relative_to(work)),sha256=digest(lanes[a]))
    items=old['utterances']
    if (len(items)!=24 or len({u['prompt_id'] for u in items})!=24 or any(u['end_sample']-u['start_sample']!=2*u['original_samples'] for u in items)):
        raise ValueError('utterance alignment differs from the original enrollment')
    write(work/'predictions.json',dict(protocol_sha256=PROTO,transmitter_sha256=digest(work/'transmitter.json'),
          prior_seal_sha256=ORIGINAL,source_words=N,samples=N*HOP,sample_rate=RATE,utterances=items,
          variants={k:{key:v for key,v in tx['variants'][k].items() if key in ('iq_sha256','visible_sha256','projection_sha256','native_direct_sha256','source_words')} for k in ('a','b')},
          files=files,forced_raw_receipts=audit,all_four_waves_sealed_before_stock_decode=True))


def controls(work):
    check(HERE/'protocol.md',PROTO)
    seal=read(work/'predictions.json')
    tx=read(check(work/'transmitter.json',seal['transmitter_sha256']))
    old=old_seal()
    if (seal['protocol_sha256']!=PROTO or tx['stock']['stream_sha256']!=OLD_STREAM
            or seal['utterances']!=old['utterances']):
        raise ValueError('predictions not frozen on original cohort')
    files=dict(seal['files'])
    for r in files.values():
        check(work/r['path'],r['sha256'])
    stream=check(work/'forced/speech.192',tx['forced']['stream_sha256'])
    stock=work/'stock.pcm'
    if stock.exists():
        raise FileExistsError(stock)
    decoder=check(ROOT/'work/evs_gcc_independent/EVS_dec',DECODER)
    subprocess.run([decoder,'-q','32',stream,stock],capture_output=True,check=True)
    pcm=np.fromfile(stock,'<i2')
    if len(pcm)!=N*HOP:
        raise ValueError('different stock length')
    with (work/'stock.wav').open('xb') as f:
        wavfile.write(f,RATE,pcm)
    clean=check(OLD/'clean.wav',old['files']['clean']['sha256'])
    rate,source=wavfile.read(clean,mmap=True)
    if rate!=RATE or source.shape!=(N*HOP,) or sha256(source.tobytes()).hexdigest()!=SOURCE:
        raise ValueError('different unmodified PCM input')
    try:
        os.link(clean,work/'clean.wav')
    except OSError:
        if (work/'clean.wav').exists():
            raise
        shutil.copyfile(clean,work/'clean.wav')
    for name in ('stock','clean'):
        wav=work/(name+'.wav')
        files[name]=dict(path=wav.name,sha256=digest(wav))
    write(work/'frozen.json',dict(protocol_sha256=PROTO,predictions_sha256=digest(work/'predictions.json'),
          iq_sha256=seal['variants']['a']['iq_sha256'],iq_replay_sha256=seal['variants']['b']['iq_sha256'],
          projection_sha256=seal['variants']['a']['projection_sha256'],stock_decoder_sha256=DECODER,
          stock_stream_sha256=digest(stream),stock_pcm_sha256=digest(stock),sample_rate=RATE,
          samples=N*HOP,source_words=N,utterances=seal['utterances'],files=files))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('prior','predict','controls'))
    parser.add_argument('--work',type=Path,default=WORK)
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        {'prior':prior,'predict':freeze,'controls':controls}[args.stage](args.work)
