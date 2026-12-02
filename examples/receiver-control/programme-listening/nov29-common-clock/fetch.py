"""Fetch the registered public November 29 IQ parts and small recorder manifests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
PIN = '259a9cbde7ee32177e3aab68e140da349c95dc22f8f47f599e0281559c243f13'
COMMIT = '871ff9c5b50f9545cc5924e533ca8d1601ec7478'
SITES = ('7l4iou', 'jl1edu')


def acquire(folder, site, adjacent=False):
    base = f'https://raw.githubusercontent.com/skgsara/kcbs-drm/{COMMIT}/session-E/{site}-6122-20261129T122127Z/'
    dest = folder/site
    dest.mkdir(parents=True, exist_ok=True)
    def get(name, limit, expected=None):
        path = dest/name
        if path.exists():
            data = path.read_bytes()
            if expected and sha256(data).hexdigest()!=expected:
                raise ValueError(f'Existing public input checksum mismatch: {path}')
            return data
        with urlopen(Request(base+name,headers={'User-Agent':'kcbs-public-reception-audit'}),timeout=60) as r:
            data = r.read(limit+1)
        if len(data)>limit or (expected and sha256(data).hexdigest()!=expected):
            raise ValueError(f'Public input size or checksum mismatch: {name}')
        path.write_bytes(data)
        return data
    parts = json.loads(get('parts.json', 65536))
    get('receipt.json',65536)
    get('timing.csv.gz',3_000_000)
    count=2 if adjacent and site=='7l4iou' else 1
    for row in parts['parts'][:count]:
        data=get(row['file'], row['bytes'],row['sha256'])
        assert len(data)==row['bytes'] and row['sample_pairs']==14_400_000
        print(site,row['file'],row['sha256'],flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--adjacent',action='store_true')
    args=parser.parse_args()
    assert sha256((HERE/'protocol.md').read_bytes()).hexdigest()==PIN
    if args.adjacent:
        assert sha256((HERE/'adjacent/protocol.md').read_bytes()).hexdigest()=='1fa95ce5fd480924a6baa3b9522acd4e7dcd23756cb5041730ceef1169eb92c3'
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda s: acquire(args.folder, s, args.adjacent), SITES))
