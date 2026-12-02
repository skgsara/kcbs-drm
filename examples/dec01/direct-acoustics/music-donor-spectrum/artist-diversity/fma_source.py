"""Read selected artists reproducibly from the published FMA-small ZIP by HTTP range."""
import argparse
import bz2
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZIP_BZIP2, ZIP_DEFLATED, ZIP_STORED, ZIP_LZMA, LZMADecompressor
import zlib

BASE = 'https://os.unil.cloud.switch.ch/fma/'
OBJECTS = {
    'fma_small.zip': (7679594875, '"0c99b6eda4ec8d7f62f635c4f65d7c9f-1465"'),
    'fma_metadata.zip': (358412441, '"64dd28f582705ace094de08c63643be6-69"'),
}


def span(name, start, stop):
    total, etag = OBJECTS[name]
    stop = min(stop, total)
    if not 0 <= start < stop:
        raise ValueError('empty or out-of-bounds range')
    headers = {'Range':f'bytes={start}-{stop-1}', 'User-Agent':'KCBS-audio-research/1'}
    # A unique URL also separates ranges in HTTP caches which ignore Range.
    req = Request(BASE+name+f'?range={start}-{stop-1}', headers=headers)
    for attempt in range(3):
        try:
            with urlopen(req, timeout=90) as response:
                expected = f'bytes {start}-{stop-1}/{total}'
                if response.status != 206 or response.headers['Content-Range'] != expected or response.headers['ETag'] != etag:
                    raise ValueError('published archive has changed or ignores the range')
                data = response.read()
                if len(data) != stop-start:
                    raise ValueError('incomplete HTTP range')
                return data
        except OSError:
            if attempt == 2:
                raise


class RangeReader:
    """Small read cache used only for ZIP central-directory access."""
    def __init__(self, name):
        self.name = name
        self.end = OBJECTS[name][0]
        self.position = self.first = 0
        self.data = b''

    def seek(self, offset, whence=0):
        self.position = (0, self.position, self.end)[whence] + offset
        if self.position < 0:
            raise OSError('negative seek')
        return self.position

    def tell(self):
        return self.position

    def seekable(self):
        return True

    def read(self, n=-1):
        stop = self.end if n < 0 else min(self.position+n, self.end)
        if stop <= self.position:
            return b''
        if not self.first <= self.position <= stop <= self.first+len(self.data):
            self.first = self.position
            self.data = span(self.name, self.first, max(stop, self.first+65536))
        data = self.data[self.position-self.first:stop-self.first]
        self.position = stop
        return data


def member(info):
    return dict(name=info.filename, offset=info.header_offset, compressed=info.compress_size,
                size=info.file_size, method=info.compress_type, crc32=info.CRC)


def read_member(name, entry):
    blob = span(name, entry['offset'], entry['offset']+entry['compressed']+4096)
    h = struct.unpack_from('<4s5H3I2H', blob)
    if h[0] != b'PK\x03\x04' or h[3] != entry['method'] or blob[30:30+h[9]].decode() != entry['name']:
        raise ValueError('unexpected local ZIP header')
    start = 30+h[9]+h[10]
    data = blob[start:start+entry['compressed']]
    if h[3] == ZIP_DEFLATED:
        data = zlib.decompress(data, -15)
    elif h[3] == ZIP_BZIP2:
        data = bz2.decompress(data)
    elif h[3] == ZIP_LZMA:
        data = LZMADecompressor().decompress(data)
    elif h[3] != ZIP_STORED:
        raise ValueError(f'unknown compression {h[3]}')
    if len(data) != entry['size'] or zlib.crc32(data) != entry['crc32']:
        raise ValueError('ZIP member failed size or CRC check')
    return data


def eligible_tracks(cache):
    csv.field_size_limit(8*1024*1024)
    with ZipFile(RangeReader('fma_metadata.zip')) as z:
        entries = [i for i in z.infolist() if i.filename.endswith('/tracks.csv')]
        if len(entries) != 1:
            raise ValueError('ambiguous metadata member')
    if cache.exists():
        data = cache.read_bytes()
        if zlib.crc32(data) != entries[0].CRC or len(data) != entries[0].file_size:
            raise ValueError('changed local FMA metadata')
    else:
        data = read_member('fma_metadata.zip', member(entries[0]))
        cache.write_bytes(data)
    it = csv.reader(StringIO(data.decode()))
    columns = list(zip(next(it),next(it),strict=True))
    next(it)
    with ZipFile(RangeReader('fma_small.zip')) as z:
        files = {int(Path(i.filename).stem):member(i) for i in z.infolist() if i.filename.lower().endswith('.mp3')}
    eligible = []
    for row in it:
        tid = int(row[0])
        if tid not in files:
            continue
        rec = dict(zip(columns,row,strict=True))
        lic = rec['track','license']
        permitted = ('creativecommons.org/licenses/by/' in lic or 'creativecommons.org/licenses/by-sa/' in lic
                     or 'creativecommons.org/publicdomain/' in lic or lic.lower().removeprefix('creative commons ').startswith(('attribution','public domain','cc0'))
                     and not any(tag in lic.lower().replace('-','').replace(' ','') for tag in ('noncommercial','noderiv')))
        if not permitted:
            continue
        eligible.append(dict(track_id=tid,artist_id=int(rec['artist','id']),artist=rec['artist','name'],
                             title=rec['track','title'],album=rec['album','title'],genre=rec['track','genre_top'],
                             split=rec['set','split'],license=lic,zip=files[tid]))
    return sha256(data).hexdigest(), eligible


def select(output):
    metadata_sha, eligible = eligible_tracks(output.parent/'tracks.csv')
    roster = []
    used = set()
    genres = sorted({r['genre'] for r in eligible})
    if len(genres) != 8:
        raise ValueError(f'unexpected genre roster {genres}')
    for split, number in [('test',2), ('training',16)]:
        for genre in genres:
            pool = [r for r in eligible if r['genre']==genre and (r['split']==split or split=='test' and r['split']=='validation')]
            pool.sort(key=lambda r:(r['split']!=split,sha256(f"KCBS-FMA-1/{r['track_id']}".encode()).hexdigest()))
            take = 0
            for r in pool:
                if r['artist_id'] in used:
                    continue
                used.add(r['artist_id'])
                roster.append(dict(r, role=split))
                take += 1
                if take == number:
                    break
            if take == 0 or split == 'test' and take != number:
                raise ValueError(f'insufficient {split} artists for {genre}: {take}')
    result=dict(metadata_tracks_sha256=metadata_sha, eligible=len(eligible), registry=roster)
    output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')


def download(row, directory):
    dest = directory / f"{row['track_id']:06d}.mp3"
    if dest.is_file():
        data=dest.read_bytes()
        if len(data)!=row['zip']['size'] or zlib.crc32(data)!=row['zip']['crc32']:
            raise ValueError('local music member changed')
    else:
        data=read_member('fma_small.zip',row['zip'])
        with NamedTemporaryFile(dir=directory,delete=False) as f:
            f.write(data)
            temp=Path(f.name)
        temp.replace(dest)
    return dict(track_id=row['track_id'],sha256=sha256(data).hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('select','download'))
    p.add_argument('registry',type=Path)
    p.add_argument('--audio',type=Path)
    a=p.parse_args()
    if a.action=='select':
        select(a.registry)
    else:
        if a.audio is None:
            p.error('download requires --audio')
        a.audio.mkdir(parents=True,exist_ok=True)
        rows=json.loads(a.registry.read_bytes())['registry']
        with ThreadPoolExecutor(max_workers=5) as pool:
            hashes=list(pool.map(download,rows,[a.audio]*len(rows)))
        (a.audio/'hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
