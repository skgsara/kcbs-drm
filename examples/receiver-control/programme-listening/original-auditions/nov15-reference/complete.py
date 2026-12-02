"""Build a separate complete catalogue original, reusing pinned ranges and confirming full-file digests."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import shutil
import time
from urllib.request import Request, urlopen

from acquire import CONTENT_SHA1, MEDIA, NAME, RANGES, SIZE, digest

MIN_FREE=1_500_000_000
CHUNK=16*1024**2


def layout():
    cursor=0
    for name,(lo,hi,pin) in sorted(RANGES.items(),key=lambda kv:kv[1][0]):
        while cursor<lo:
            stop=min(cursor+CHUNK,lo);yield cursor,stop,None;cursor=stop
        yield lo,hi,(name,pin);cursor=hi
    while cursor<SIZE:
        hi=min(cursor+CHUNK,SIZE);yield cursor,hi,None;cursor=hi


def fetch(a,b):
    for i in range(3):
        try:
            request=Request(MEDIA+f'?fill={a}-{b-1}',headers={'Range':f'bytes={a}-{b-1}'})
            with urlopen(request,timeout=90) as res:
                if res.status!=206 or res.headers.get('Content-Range')!=f'bytes {a}-{b-1}/{SIZE}':
                    raise ValueError('Unexpected Content-Range')
                buf=res.read(b-a+1)
            if len(buf)!=b-a:raise ValueError('Incomplete range')
            return buf
        except (OSError,ValueError):
            if i==2:raise
            time.sleep(i+1)


def run(folder):
    destination=folder/(NAME[:-4]+'.complete.m4a'); tmp=destination.with_suffix('.partial');log=folder/'full-download-ranges.jsonl'
    if destination.exists():
        if destination.stat().st_size!=SIZE or digest(destination,'sha1')!=CONTENT_SHA1:raise ValueError('Existing original fails its catalogue digest')
    else:
        old=[json.loads(v) for v in log.read_text().splitlines()] if log.exists() else []
        chunks=list(layout());finished=0
        if tmp.exists():
            with tmp.open('rb') as f:
                for j,row in enumerate(old):
                    a,b,_=chunks[j]
                    if (a,b)!=(row['start'],row['stop']) or sha256(f.read(b-a)).hexdigest()!=row['sha256']:raise ValueError('Partial prefix differs')
                    finished=b
        elif old:raise ValueError('Download ledger exists without partial output')
        # A stopped uncommitted final chunk is safe to truncate on resume.
        with tmp.open('r+b' if tmp.exists() else 'w+b') as out:
            out.truncate(finished);out.seek(finished)
            with log.open('a') as ledger:
                for a,b,reuse in chunks[len(old):]:
                    if shutil.disk_usage(folder).free-(b-a)<MIN_FREE:raise OSError('Free space would fall below 1.5 GB')
                    if reuse:
                        label,pin=reuse;p=folder/(label+'.bin');data=p.read_bytes()
                        if len(data)!=b-a or sha256(data).hexdigest()!=pin:raise ValueError('Cached bytes changed: '+label)
                    else:data=fetch(a,b)
                    out.write(data);out.flush();ledger.write(json.dumps(dict(start=a,stop=b,sha256=sha256(data).hexdigest(),reused=bool(reuse)))+'\n');ledger.flush()
                    print('verified extent',b,'of',SIZE,flush=True)
        if tmp.stat().st_size!=SIZE or digest(tmp,'sha1')!=CONTENT_SHA1:raise ValueError('Published whole-file SHA-1 mismatch')
        tmp.rename(destination)
    result=dict(stored_file=destination.name,source_url=MEDIA,bytes=SIZE,sha1=digest(destination,'sha1'),
                md5=digest(destination,'md5'),sha256=digest(destination),catalogue_crc32='6a322882',
                verified_against_catalogue_sha1=True,verified_against_catalogue_md5=digest(destination,'md5')=='a4d4169e95e4494fd61a4e15b5856e9a',
                reused_bytes=sum(b-a for a,b,src in layout() if src),new_http_bytes=sum(b-a for a,b,s in layout() if s is None),
                range_ledger=digest(log),acquirer=digest(Path(__file__)))
    if not result['verified_against_catalogue_md5']:raise ValueError('Published whole-file MD5 mismatch')
    (folder/'complete-original.json').write_text(json.dumps(result,indent=2)+'\n');print(result,flush=True)


if __name__=='__main__':
    cmd=argparse.ArgumentParser(description=__doc__);cmd.add_argument('folder',type=Path);args=cmd.parse_args();run(args.folder)
