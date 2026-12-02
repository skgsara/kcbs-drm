"""Download the public catalogue's authenticated broadcasts into private RAM only."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest,sha256
import json
import os
from pathlib import Path
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

HERE=Path(__file__).resolve().parent
RAM=Path("/dev/shm/kcbs-nov19-daily-20261202")
ITEM="kcbs2.2026-11-19"
SOURCES={
    "04_17_21":(541700594,"4d8dc603db2708d0837af24624702aeff22770c6"),
    "23_05_37":(112902518,"6d54409b49b0306bf47a3ea19d6ab2a7ba941134"),
}
EARLY_RANGES=[(0,8000000,"e5e99132b3ea10683a201453460560ca0db42874878afce3c56fcb96f78a1f35"),
              (8000000,10500001,"48495af3dce3a4debb7ecf7db999b2f9d53a4240331b30aef9e34599cd3f126f"),
              (24000000,32000001,"9c7a44539829b9e885a2a18d01c3946f5460cd18319bfacd5637793ebe190b9a")]


def hashes(path):
    with path.open('rb') as f:
        sha1=file_digest(f,'sha1').hexdigest()
    with path.open('rb') as f:
        sha=file_digest(f,'sha256').hexdigest()
    return sha1,sha


def main():
    RAM.mkdir(exist_ok=True,mode=0o700)
    if RAM.stat().st_dev != Path('/dev/shm').stat().st_dev or RAM.stat().st_dev==HERE.stat().st_dev:
        raise RuntimeError("Large archive blobs must live on private RAM filesystem")
    url="https://archive.org/metadata/"+ITEM
    with urlopen(url,timeout=45) as f:
        meta=json.load(f)
    rows={}
    files={f["name"]:f for f in meta["files"] if f["name"].endswith('.m4a')}
    if set(files)!={f"{ITEM}.{c}.m4a" for c in SOURCES}:
        raise ValueError("Different public catalogue")
    for clock,(size,pin) in SOURCES.items():
        fname=f"{ITEM}.{clock}.m4a"
        tag=files[fname]
        if (int(tag['size']),tag['sha1'])!=(size,pin):
            raise ValueError("Public archive metadata changed")
        dest=RAM/fname
        url=f"https://archive.org/download/{ITEM}/{quote(fname)}"
        if not dest.exists():
            part=RAM/(fname+'.part')
            fd=os.open(part,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
            block=8*1024*1024
            def transfer(bounds):
                a,b=bounds
                for attempt in range(4):
                    try:
                        request=Request(url,headers={'Range':f'bytes={a}-{b-1}'})
                        with urlopen(request,timeout=65) as response:
                            if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {a}-{b-1}/{size}':
                                raise ValueError("Invalid archive range response")
                            data=response.read(b-a+1)
                        if len(data)!=b-a or os.pwrite(fd,data,a)!=len(data):
                            raise ValueError("Truncated archive range")
                        return (a,b)
                    except Exception:
                        if attempt==3:
                            raise
                        time.sleep(1+attempt)
            try:
                with ThreadPoolExecutor(max_workers=4) as pool:
                    for j,_ in enumerate(pool.map(transfer,[(a,min(a+block,size)) for a in range(0,size,block)])):
                        if j%8==7:
                            print(clock,"verified range extent through chunk",j+1,flush=True)
            finally:
                os.close(fd)
            if part.stat().st_size!=size or hashes(part)[0]!=pin:
                raise ValueError("Assembled bytes fail published SHA-1")
            part.rename(dest)
        actual,sha=hashes(dest)
        if dest.stat().st_size!=size or actual!=pin:
            raise ValueError("Whole archive fingerprint or extent differs")
        matches=[]
        if clock=='04_17_21':
            with dest.open('rb') as source:
                for a,b,p in EARLY_RANGES:
                    source.seek(a)
                    if sha256(source.read(b-a)).hexdigest()!=p:
                        raise ValueError("Archive differs from authenticated prior range")
                    matches.append([a,b,p])
        rows[clock]=dict(file=fname,size=size,sha1=actual,sha256=sha,url=url,previous_ranges=matches)
        print("authenticated",clock,sha,flush=True)
    (RAM/'sources.json').write_text(json.dumps(rows,indent=2)+'\n')


if __name__=="__main__":
    main()
