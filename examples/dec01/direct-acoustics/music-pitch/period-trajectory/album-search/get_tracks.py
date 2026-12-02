"""Stage and verify the 18 public album comparison MP3s outside receiver inference."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from urllib.request import Request,urlopen

HERE=Path(__file__).resolve().parent
BASE='https://archive.org/download/wangjaesangyongumaktan-che1chip/'


def valid(p,r):
    if not p.is_file() or p.stat().st_size!=r['size']:
        return False
    with p.open('rb') as f:
        return file_digest(f,'sha1').hexdigest()==r['sha1']


def get(r,d):
    dest=d/f"track-{r['track']:02d}.mp3"
    if valid(dest,r):return
    with NamedTemporaryFile(dir=d,delete=False) as tmp:
        path=Path(tmp.name)
        try:
            req=Request(BASE+quote(r['name']),headers={'User-Agent':'kcbs-drm-acoustic-comparison/1'})
            with urlopen(req,timeout=90) as response:copyfileobj(response,tmp)
            tmp.flush()
            if not valid(path,r):raise ValueError('incomplete or changed public file')
            path.replace(dest)
        finally:
            path.unlink(missing_ok=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path);args=p.parse_args()
    args.destination.mkdir(parents=True,exist_ok=True)
    rows=json.loads((HERE/'sources.json').read_bytes())
    with ThreadPoolExecutor(max_workers=3) as pool:
        for _ in pool.map(get,rows,[args.destination]*len(rows)):pass
