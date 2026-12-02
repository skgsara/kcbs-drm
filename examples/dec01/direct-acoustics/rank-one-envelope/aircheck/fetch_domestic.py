"""Fetch named archive prefixes or complete small airchecks; record exact provenance."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256,sha1
from pathlib import Path
import json
from urllib.parse import quote
from urllib.request import Request,urlopen

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[4];WORK=ROOT/'work/dec02-spectrum/rank-one-envelope/aircheck'
BASE='https://static1.squarespace.com/static/5bdb9aa7620b85e2da2e1b88/t/'
IA='https://archive.org/download/6140-dprk-drm/'
SIZE=32*1024*1024
ITEMS={
    'oct08':(BASE+'5bebe870b8a0453e2e2083ae/1542504502402/KCBS+Pyongyang+819+kHz+-+0748PM+to+0018AM+-+8th+October+2013.mp3',None),
    'oct09':(BASE+'5bebe4d5cd836686b4d793e6/1542504502406/KCBS+Pyongyang+819+kHz+-+0547AM+to+0758AM+-+9th+October+2013.mp3',None),
    'hourly':(IA+quote('6140 DPRK DRM.mp3'),'84738365db2841b9adb8af37f299e03b0c4dafce'),
    'oct04_3205':(IA+quote('KCBS DPRK 3205 2022-10-04.mp3'),'fb836caab9e496e7a49090bc0f6913ae9d4e0d35'),
    'oct04_6140':(IA+quote('KCBS DPRK 6140 2022-10-04.mp3'),'7991bdf143cfc5f2c5ccac2867843664659d6842')}


def fetch(item):
    name,(url,complete)=item
    folder=WORK/'sources';folder.mkdir(parents=True,exist_ok=True)
    path=folder/(name+'.mp3');origin='public HTTP';headers={}
    if name in ('oct04_3205','oct04_6140'):
        p=WORK.parents[1]/'march-signon/references'/('fahey-'+name[-4:]+'.mp3')
        if p.is_file():blob=p.read_bytes();origin='locally cached complete public asset'
        else:origin='public HTTP'
    if origin=='public HTTP':
        h={'User-Agent':'KCBS-public-aircheck-research'}
        if complete is None:h['Range']=f'bytes=0-{SIZE-1}'
        with urlopen(Request(url,headers=h),timeout=120) as r:
            headers={k:r.headers.get(k) for k in ('Content-Range','ETag','Last-Modified','Content-Length')}
            blob=r.read(SIZE if complete is None else None)
            if complete is None and not (r.status==206 and len(blob)==SIZE and r.headers.get('Content-Range','').startswith(f'bytes 0-{SIZE-1}/')):
                raise ValueError(f'Changed archive fetch interval for {name}, {r.status}/{headers}/{len(blob)}')
    if complete is not None and sha1(blob).hexdigest()!=complete:raise ValueError(f'Changed IA original for {name}')
    path.write_bytes(blob)
    row=dict(path=str(path.relative_to(ROOT)),byte_count=len(blob),sha256=sha256(blob).hexdigest(),
             sha1=sha1(blob).hexdigest(),complete_file=complete is not None,url=url,origin=origin,http_headers=headers)
    print(name,len(blob),row['sha256'],flush=True)
    return name,row


if __name__=='__main__':
    with ThreadPoolExecutor(3) as pool:sources=dict(pool.map(fetch,ITEMS.items()))
    (WORK/'originals.json').write_text(json.dumps(sources,indent=2)+'\n')
