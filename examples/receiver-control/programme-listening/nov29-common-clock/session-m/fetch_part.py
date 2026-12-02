"""Fetch one pinned Session M part and the three recorder manifests."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from fetch import COMMIT
from listen import digest, read

def main(work):
    survey=read(HERE.parent/'reference-access/results.json')
    row=next(r for r in survey['receipts'] if r['path']==survey['selected'])
    assert survey['analogue_sample']['passed']
    prefix=row['path'].removesuffix('receipt.json')
    base=f'https://raw.githubusercontent.com/skgsara/kcbs-drm/{COMMIT}/{prefix}'
    dest=work/'recordings/7l4iou'
    dest.mkdir(parents=True,exist_ok=True)
    for name, limit in [('receipt.json',8192),('parts.json',65536),('timing.csv.gz',2000000),('part-01.flac',50000000)]:
        fn=dest/name
        if not fn.exists():
            with urlopen(Request(base+name,headers={'User-Agent':'kcbs-public-reception-audit'}),timeout=60) as r:
                data=r.read(limit+1)
            assert len(data)<=limit
            if name=='part-01.flac':
                assert sha256(data).hexdigest()==read(dest/'parts.json')['parts'][0]['sha256']
            if name=='receipt.json':
                assert sha256(data).hexdigest()==row['sha256']
            fn.write_bytes(data)
    assert digest(dest/'part-01.flac')==read(dest/'parts.json')['parts'][0]['sha256']
    print(prefix,digest(dest/'part-01.flac'),flush=True)

if __name__=='__main__':
    main(Path(sys.argv[1]))
