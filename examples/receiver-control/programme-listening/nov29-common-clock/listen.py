"""Seal one ordinary listener run after extracting only 6140 kHz from verified public IQ."""
import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np
import soundfile as sf
from scipy.signal import freqz

from fetch import PIN, HERE, SITES, COMMIT
ROOT = next(p for p in HERE.parents if (p/'scripts/listen_kcbs_iq.py').is_file())
sys.path.insert(0, str(ROOT/'scripts'))
from extract_iq_channel import extract, channel_filter


def digest(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def clock(source, limit, begin=0):
    prev, first, last, gaps = None, None, None, []
    with gzip.open(source, 'rt') as f:
        for row in csv.DictReader(f):
            pos, n, raw = (int(row['sample_offset']), int(row['sample_pairs']), row['receiver_unix_ns'])
            if pos >= limit:
                break
            if pos < begin or not raw:
                continue
            tick = int(raw)
            if first is None:
                first = pos,tick
            if prev:
                diff = tick-prev[1]-round((pos-prev[0])*1e9/48000)
                if abs(diff) > 1e9/48000:
                    gaps.append([pos,diff])
            prev = pos,tick
            last = pos+min(n,limit-pos),tick+round(min(n,limit-pos)*1e9/48000)
    return dict(first_direct_pair_and_ns=first, end_pair_and_ns=last, discontinuities_over_one_pair=gaps,
                first_direct_utc=datetime.fromtimestamp(first[1]/1e9, timezone.utc).isoformat(),
                end_exclusive_utc=datetime.fromtimestamp(last[1]/1e9, timezone.utc).isoformat())


def main(site, sources, output, part_index=0):
    assert digest(HERE/'protocol.md') == PIN
    path = sources/site
    part = read(path/'parts.json')['parts'][part_index]
    source = path/part['file']
    assert part['first_sample_pair']==14400000*part_index and part['sample_pairs']==14400000 and digest(source)==part['sha256']
    info = read(path/'receipt.json')
    assert info['frequency_hz']==6122000 and info['sample_rate_hz']==48000
    key = site if part_index==0 else site+f'-part{part_index+1:02}'
    dest = output/key
    dest.mkdir(parents=True, exist_ok=True)
    digital = dest/'digital-6140.wav'
    if digital.exists() or (dest/'listen').exists():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=dest) as tmp:
        wide = Path(tmp)/'raw.wav'
        codec = hashlib.sha256()
        with sf.SoundFile(source) as src, sf.SoundFile(wide,'w',samplerate=48000,channels=2,subtype='PCM_16') as out:
            assert src.channels==2 and src.samplerate==48000 and len(src)==part['sample_pairs']
            for chunk in src.blocks(blocksize=120000,dtype='int16'):
                codec.update(chunk.astype('<i2',copy=False).tobytes())
                out.write(chunk)
        extraction = extract(wide, digital, 18000)
    with sf.SoundFile(digital) as fp:
        assert fp.channels==2 and fp.samplerate==12000 and len(fp)==3600000
        samples = hashlib.sha256()
        for block in fp.blocks(blocksize=120000, dtype='float32'):
            samples.update(block.astype('<f4',copy=False).tobytes())
    kernel, _ = channel_filter(48000,1,4)
    # AM frequencies wrap to +8 kHz after mixing the digital carrier to DC.
    # The upper end of the allowed AM lower side is 6.6 kHz after wrapping.
    f, response = freqz(kernel, worN=262144, fs=48000)
    band = (f>=6600)&(f<=11400)
    rejection = -20*np.log10(np.max(abs(response[band])))
    assert rejection >= 80
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1',
               KCBS_DREAM=str(ROOT/'work/dream-clear-control/dream'), TMPDIR=str(dest),
               PYTHONPATH=str(HERE/'guard'), KCBS_REFERENCE_DENY=os.pathsep.join([str(sources.resolve()),str((output/'reference').resolve())]))
    check = """import os
import shutil
try:
    open(os.environ['KCBS_REFERENCE_DENY'].split(os.pathsep)[0]+'/7l4iou/part-01.flac','rb')
except PermissionError:
    pass
else:
    raise RuntimeError('reference guard did not block the wide capture')"""
    subprocess.run([sys.executable,'-c',check],env=env,check=True)
    args=[sys.executable,'-B',ROOT/'scripts/listen_kcbs_iq.py',digital,dest/'listen',
          '--recover-narrow-lines','--bundled-pitch','--stable-music','--station-speech']
    start=time.monotonic()
    save(dest/'input.json',dict(protocol=PIN,source_branch=COMMIT,source_part=part,
                                source_complete_pcm_sha256=codec.hexdigest(),source_manifests={n:digest(path/n) for n in ('parts.json','receipt.json','timing.csv.gz')},
                                digital_subband_pcm_sha256=samples.hexdigest(),digital_wav_sha256=digest(digital),
                                extraction=extraction,rejection_db_over_observed_am=float(rejection),clock=clock(path/'timing.csv.gz',part['first_sample_pair']+part['sample_pairs'],part['first_sample_pair']),
                                source_directory_denied=True))
    with (dest/'listen.log').open('w') as fp:
        subprocess.run(args,cwd=ROOT,env=env,check=True,stdout=fp,stderr=subprocess.STDOUT)
    report=read(dest/'listen/report.json')
    assert report['iq_sha256']==digest(digital) and report['consumed_sample_pairs']==3600000
    speaker=report['speech']['files']
    for item in speaker:
        assert item['sha256']==digest(dest/'listen'/item['file'])
    save(dest/'seal.json',dict(command=[str(c) for c in args[2:]],seconds=round(time.monotonic()-start,3),
                              report_sha256=digest(dest/'listen/report.json'),status=report['receiver_status'],services=report['services'],
                              speech=speaker,native_sha256=report['speech'].get('projection_sha256'),verified_words=report['verified_audio_words']))
    retained = sources.parent/'digital-results'/key
    retained.mkdir(parents=True, exist_ok=True)
    files = ['input.json', 'seal.json', 'listen/report.json', 'listen/radio/report.json', 'listen.log']
    if speaker:
        source_report=read(dest/'listen/radio/report.json')
        candidates=[source_report.get('diversity',{}).get('direct_slots',{}),source_report.get('direct_slots',{})]
        direct=next('listen/radio/'+r['file'] for r in candidates if r.get('file') and digest(dest/'listen/radio'/r['file'])==report['speech']['projection_sha256'])
        files.append(direct)
        files.extend('listen/'+item['file'] for item in speaker)
    for name in files:
        out = retained/name
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(dest/name, out)
    print(site,'sealed',report['receiver_status'],len(speaker),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('site',choices=SITES)
    p.add_argument('sources',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--part',type=int,choices=(1,2),default=1)
    a=p.parse_args()
    main(a.site,a.sources.resolve(),a.output.resolve(),a.part-1)
