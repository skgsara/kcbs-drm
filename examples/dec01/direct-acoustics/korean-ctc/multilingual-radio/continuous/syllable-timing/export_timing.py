"""Export estimated acoustic syllable timings from one IQ capture or its signed listening report."""
import argparse
import csv
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'onset'))
from fit import d, features, predict

RATE=32000
HOP=640
MODEL='ffbab153d6c9eec18c6f5a0094c31aa70b2f13b581f38576c6de7ec98a2df9b2'
LISTEN=HERE.parents[6]/'scripts/listen_kcbs_iq.py'


def digest(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def signed_wav(path,row):
    if digest(path)!=row['sha256']:
        raise ValueError(f'Signed receiver waveform differs: {path}')
    rate,x=wavfile.read(path)
    if rate!=RATE or x.dtype!=np.int16 or x.ndim!=1 or len(x)!=row['samples'] or len(x)%HOP:
        raise ValueError(f'Expected mono signed 32 kHz native waveform: {path}')
    return x


def received_ranges(row,pcm):
    end=0; intervals=[]
    for offset,length in row['received_ranges']:
        if not isinstance(offset,int) or not isinstance(length,int) or length<=0:
            raise ValueError('Invalid received word range')
        lo,hi=HOP*offset,HOP*(offset+length)
        if not end<=lo<hi<=len(pcm) or np.any(pcm[end:lo]):
            raise ValueError('Invalid ranges or nonzero PCM in receiver gap')
        if intervals and lo==end:
            intervals[-1]=(intervals[-1][0],hi)
        else:
            intervals.append((lo,hi))
        end=hi
    if np.any(pcm[end:]) or len(pcm)-sum(b-a for a,b in intervals)!=row['silence_samples']:
        raise ValueError('Signed PCM padding and advertised native gaps disagree')
    return intervals


def landmarks(pcm,ranges,model):
    points=[]
    for a,b in ranges:
        obs=features(d.envelope(pcm[a:b].astype(float)/32768,RATE))
        on=predict(obs,model['kind'],model['value'],model['model'],(b-a)/RATE)
        for kind,events in [('onset',on),('nucleus',obs['nuc'])]:
            samples=np.clip(np.rint(RATE*events).astype('i8'),0,b-a-1)+a
            points.extend((int(sample),kind,b) for sample in samples)
    return sorted(points)


def excerpt(path,pcm,points,start,duration):
    first,stop=round(start*RATE),min(len(pcm),round((start+duration)*RATE))
    if not 0<=first<stop:
        raise ValueError('Requested excerpt lies outside the first signed speech file')
    track=np.zeros(stop-first,float)
    for index,kind,end in points:
        frequency,strength,ms=(540.,.16,18) if kind=='onset' else (1250.,.24,24)
        pulse_samples=round(RATE*ms/1000)
        lo=max(index,first);hi=min(index+pulse_samples,stop,end)
        if lo>=hi:continue
        pos=np.arange(lo-index,hi-index)
        pulse=np.sin(2*np.pi*frequency*pos/RATE)*np.sin(np.pi*pos/(pulse_samples-1))**2
        track[lo-first:hi-first]+=strength*pulse
    markers=np.clip(np.rint(track*32768),-32768,32767).astype('<i2')
    sf.write(path,np.column_stack((pcm[first:stop],markers)),RATE,format='FLAC',subtype='PCM_16')
    check,sr=sf.read(path,dtype='int16',always_2d=True)
    if sr!=RATE or not np.array_equal(check[:,0],pcm[first:stop]) or not np.array_equal(check[:,1],markers):
        raise ValueError('FLAC no longer contains the signed speech or exact timing markers')
    return dict(file=path.name,sha256=digest(path),start_sample=first,stop_sample=stop,
                onset_hz=540,nucleus_hz=1250,active_marker_samples=int(np.count_nonzero(markers)))


def export(listening,dest,iq,preview):
    report_path=listening/'report.json';report=json.loads(report_path.read_bytes())
    if iq and digest(iq)!=report['iq_sha256']:
        raise ValueError('IQ digest differs from listening receipt')
    if digest(listening/report['receiver_report'])!=report['receiver_report_sha256']:
        raise ValueError('Native receiver receipt hash changed')
    model_path=HERE/'onset/model.json'
    if digest(model_path)!=MODEL:raise ValueError('Different trained timing profile')
    model=json.loads(model_path.read_bytes());source=report['speech'];results=[];clip=None
    for i,row in enumerate(source['files'],1):
        p=listening/row['file'];pcm=signed_wav(p,row);runs=received_ranges(row,pcm);points=landmarks(pcm,runs,model)
        csvpath=dest/f'timing-{i:03}.csv';origin=20*row['first_native_tick']+row['first_slot']
        with csvpath.open('x',newline='') as f:
            w=csv.writer(f,lineterminator='\n');w.writerow(['landmark','sample','native_word','sample_in_native_word'])
            for sample,kind,_ in points:w.writerow([kind,sample,origin+sample//HOP,sample%HOP])
        if i==1 and preview:
            clip=excerpt(dest/'timing-excerpt.flac',pcm,points,*preview)
        results.append(dict(source_file=row['file'],source_sha256=row['sha256'],samples=len(pcm),first_native_word=origin,
                   received_sample_ranges=runs,onsets=sum(t[1]=='onset' for t in points),nuclei=sum(t[1]=='nucleus' for t in points),
                   file=csvpath.name,sha256=digest(csvpath)))
    bundle=dict(iq_sha256=report['iq_sha256'],listening_report_sha256=digest(report_path),receiver_profile=source['profile'],
                exporter_sha256=digest(Path(__file__)),model_sha256=MODEL,sample_rate_hz=RATE,
                native_word_samples=HOP,files=results,excerpt=clip)
    (dest/'timing.json').write_text(json.dumps(bundle,indent=2)+'\n')
    return bundle


def run(args):
    output=args.output.absolute()
    if output.exists():raise ValueError('Output directory already exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    if args.excerpt and (not np.isfinite(args.excerpt).all() or args.excerpt[0]<0 or args.excerpt[1]<=0):
        raise ValueError('Excerpt requires a nonnegative start and positive duration')
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage=Path(tmp)/'timing';stage.mkdir()
        if args.from_listening:
            listening=args.input;iq=None
        else:
            listening=Path(tmp)/'listening';iq=args.input
            cmd=[sys.executable,'-B',str(LISTEN),str(iq),str(listening)]
            for name in ('sample_rate','offset_hz','dream','graph'):
                val=getattr(args,name)
                if val is not None:cmd.extend(['--'+name.replace('_','-'),str(val)])
            for name in ('diversity','recover_fades','reacquire'):
                if getattr(args,name):cmd.append('--'+name.replace('_','-'))
            subprocess.run(cmd,check=True)
        result=export(listening,stage,iq,args.excerpt)
        stage.rename(output)
    print(f"Exported timing for {len(result['files'])} signed speech file(s) to {output}")


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path,help='broadcast IQ or completed listening directory')
    p.add_argument('output',type=Path,help='new directory for native-clock CSVs and receipt')
    p.add_argument('--from-listening',action='store_true',help='reuse the verified speech WAVs from a completed receiver run')
    p.add_argument('--excerpt',type=float,nargs=2,metavar=('START_SECONDS','DURATION_SECONDS'),help='stereo speech and timing markers from first file')
    p.add_argument('--sample-rate',type=int);p.add_argument('--offset-hz',type=float);p.add_argument('--graph',type=Path);p.add_argument('--dream',type=Path)
    for option in ('diversity','recover-fades','reacquire'):p.add_argument('--'+option,action='store_true')
    run(p.parse_args())
