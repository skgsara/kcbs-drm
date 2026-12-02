"""Acquire checksummed byte ranges of the Nov 15 KCBS-2 catalogue original and decode clock candidates."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import numpy as np
import soundfile as sf

ITEM='kcbs2.2026-11-15'
NAME=ITEM+'.04_15_01.m4a'
META='https://archive.org/metadata/'+ITEM
MEDIA='https://archive.org/download/'+ITEM+'/'+NAME
SIZE=654799392
CONTENT_SHA1='a21b03968841e09ff0b9260b2c47acc975ab8e51'
WINDOWS={'utc':24079.,'kst':56479.,'utc-hourly':24979.928,'kst-hourly':57379.928}
# Byte intervals are half-open, read from the original MP4 packet table at ±3 s of preroll/guard.
RANGES={
 'head':(0,65536,'9d921958d5517fff624ec457f4a1dc41b327d5942d5b71122006f80750fdd16b'),
 'moov-tail':(65536,7674624,'beae3464caedf3579c88f30956c2e16e91c6ab8728703b27b1bb3b0cbf78650f'),
 'primer':(7674624,7714624,'e8cbebe5a3d46298ab595ac2828b710b89b33e2b5c64a187b03ca9fb5868c0cd'),
 'utc':(198243368,201466601,'3728a517df01cd02e8805d8088abdf25a98201039c44ea2b52a89a9ad432335c'),
 'kst':(454728356,457952292,'5e550fd00961adb7a5f9d80dd0a15910501e70cafec9dabdd6379fd6859b4cfe'),
 'utc-hourly':(205380023,208600842,'f0140632e16cc3aa9a2e2e8226995a45cc63fd327fdad13e80aa1ecc2e9ebf3a'),
 'kst-hourly':(461866507,465086176,'dee3c50fe05bbb7069e17e4f9d154a2b12ba06e6937c96dac02dcd8e59c9145f'),
}


def digest(path,algorithm='sha256'):
    with path.open('rb') as f:return file_digest(f,algorithm).hexdigest()


def metadata(folder,fetch):
    p=folder/'metadata.json'
    if not p.exists() and fetch:
        with urlopen(META,timeout=45) as response:blob=response.read(1_000_000)
        obj=json.loads(blob);assert obj['metadata']['identifier']==ITEM;p.write_bytes(blob)
    obj=json.loads(p.read_bytes());record,=[r for r in obj['files'] if r['name']==NAME]
    if (record['source']!='original' or record['sha1']!=CONTENT_SHA1 or int(record['size'])!=SIZE
            or obj['metadata']['date']!='2026-11-15'):
        raise ValueError('Unexpected archival identity')
    fields=('identifier','creator','date','description','language','title','publicdate','addeddate')
    return dict(url=META,raw_metadata_sha256=digest(p),item={k:obj['metadata'][k] for k in fields},
                media_url=MEDIA,original={k:record[k] for k in ('name','format','source','size','sha1','crc32','md5','length','mtime','rclone-mtime')})


def source(folder,fetch):
    media=folder/'source.m4a'
    with media.open('r+b' if media.exists() else 'w+b') as output:
        output.truncate(SIZE)
        for k,(lo,hi,expected) in RANGES.items():
            p=folder/(k+'.bin')
            if not p.exists() and fetch:
                req=Request(MEDIA+'?part='+k,headers={'Range':f'bytes={lo}-{hi-1}'})
                with urlopen(req,timeout=90) as response:
                    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {lo}-{hi-1}/{SIZE}':
                        raise ValueError('Unexpected response to byte range '+k)
                    blob=response.read(hi-lo+1)
                if len(blob)!=hi-lo or sha256(blob).hexdigest()!=expected:raise ValueError('New archive range differs: '+k)
                p.write_bytes(blob)
            if p.stat().st_size!=hi-lo or digest(p)!=expected:raise ValueError('Stored range differs: '+k)
            output.seek(lo);output.write(p.read_bytes())
    return media


def ffprobe(media,*args):
    cmd=['ffprobe','-v','error',*args,'-of','json',str(media)]
    return json.loads(subprocess.check_output(cmd))


def encode(media,folder,k,start):
    stereo=folder/(k+'-48000-stereo.flac');mono=folder/(k+'-12000-mono.wav')
    with TemporaryDirectory(dir=folder) as temp:
        tmp=Path(temp);native=tmp/stereo.name;reduced=tmp/mono.name
        subprocess.run(['ffmpeg','-v','error','-nostdin','-ss',f'{start:.3f}','-i',str(media),'-t','400','-map','0:a:0',
                        '-map_metadata','-1','-acodec','flac','-sample_fmt','s16',str(native)],check=True)
        subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(native),'-ar','12000','-ac','1','-c:a','pcm_s16le',
                        '-map_metadata','-1',str(reduced)],check=True)
        result={}
        for path,dest,rate,channels in ((native,stereo,48000,2),(reduced,mono,12000,1)):
            x,sr=sf.read(path,dtype='int16',always_2d=True)
            if sr!=rate or x.shape!=(400*rate,channels) or not np.any(x):raise ValueError('Wrong audio extent')
            raw=sha256(x.astype('<i2',copy=False).tobytes()).hexdigest()
            if dest.exists():
                y,old=sf.read(dest,dtype='int16',always_2d=True)
                if old!=sr or not np.array_equal(y,x):raise ValueError('Previous decoded PCM changed: '+k)
            else:
                path.rename(dest)
            result['stereo' if channels==2 else 'mono']=dict(file=dest.name,sha256=digest(dest),
                     pcm_s16le_sha256=raw,rate=rate,channels=channels,sample_frames=len(x))
    return result


def run(folder,fetch):
    folder.mkdir(parents=True,exist_ok=True)
    cat=metadata(folder,fetch);media=source(folder,fetch)
    info=ffprobe(media,'-show_format','-show_streams');stream,=info['streams'];dur=float(info['format']['duration'])
    if (stream['profile']!='HE-AAC' or stream['sample_rate']!='48000' or stream['time_base']!='1/48000'
            or stream['start_pts']!=0 or stream['channels']!=2 or abs(dur-81754.24)>1e-6):
        raise ValueError('Original timeline or decoder profile differs')
    windows={}
    for name,start in WINDOWS.items():
        packets=ffprobe(media,'-select_streams','a:0','-read_intervals',f'{start-3:.3f}%+407',
                    '-show_entries','packet=pts,duration,pos,size')['packets']
        pts=np.array([int(p['pts']) for p in packets]);sz=np.array([int(p['size']) for p in packets]);pos=np.array([int(p['pos']) for p in packets]);
        if (len(pos)!=9540 or not np.array_equal(pos[1:],(pos+sz)[:-1]) or not np.all(np.diff(pts)==2048)
                or not np.array_equal([pos[0],pos[-1]+sz[-1]],RANGES[name][:2]) or pts[0]>48000*start
                or pts[-1]+int(packets[-1]['duration'])<48000*(start+400)):
            raise ValueError('The independent MP4 packet map does not cover '+name)
        windows[name]=dict(media_seconds=[start,start+400],nominal_1058_utc_or_1958_kst_media_seconds=start+100,
             nominal_capture_offset_seconds=100,mp4_packets=len(packets),guard_pts_48000=[int(pts[0]),int(pts[-1]+2048)],
             **encode(media,folder,name,start))
    receipt=dict(source=cat,ffmpeg_version=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],
            media_profile=stream['profile'],channels=stream['channels'],media_rate_hz=int(stream['sample_rate']),
            duration_seconds=dur,mp4_time_base=stream['time_base'],mp4_start_pts=stream['start_pts'],
            frame_count=int(stream['nb_frames']),container_tags=info['format']['tags'],
            downloaded_original_bytes=sum(b-a for a,b,_ in RANGES.values()),
            ranges={k:dict(start=a,stop=b,sha256=h) for k,(a,b,h) in RANGES.items()},windows=windows,
            code_sha256=digest(Path(__file__)))
    report=folder/'reference.json';body=json.dumps(receipt,indent=2,ensure_ascii=False)+'\n'
    if report.exists() and report.read_text()!=body:raise ValueError('Previous receipt differs')
    report.write_text(body)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);p.add_argument('--fetch',action='store_true');args=p.parse_args();run(args.directory,args.fetch)
