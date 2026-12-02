"""Read public recorder receipts and a bounded 6100 kHz analogue sample."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

import numpy as np
from scipy import signal
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate import am_health
from fetch import COMMIT
from listen import digest, save
from reference import filtered

BASE = f'https://raw.githubusercontent.com/skgsara/kcbs-drm/{COMMIT}/'


def request(url, limit, byte_range=False):
    headers = {'User-Agent': 'kcbs-public-reception-audit'}
    if byte_range:
        headers['Range'] = f'bytes=0-{limit-1}'
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        status = response.status
        data = response.read(limit if byte_range else limit+1)
        assert len(data) <= limit
        return data, status


def receipt(path):
    data, _ = request(BASE+path, 8192)
    row = json.loads(data)
    centre, rate = row['frequency_hz'], row['sample_rate_hz']
    lo, hi = centre-rate//2, centre+rate//2
    digital, analogue = (6140000,6100000) if centre>5000000 else (3205000,3250000)
    return dict(path=path, sha256=sha256(data).hexdigest(), start_utc=row['started_utc'],
                centre_hz=centre, sample_rate_hz=rate, first_timestamp=row.get('first_timestamp_sample_and_unix_ns'),
                duration_s=row.get('sample_seconds',row['sample_pairs']/rate), complex_band_hz=[lo,hi], drm_hz=digital, am_hz=analogue,
                am_in_band=bool(lo<=analogue<hi), am_margin_below_above_hz=[analogue-lo,hi-analogue])


def sample(row):
    url = BASE+row['path'].replace('receipt.json', 'part-01.flac')
    data, status = request(url, 6000000, True)
    with sf.SoundFile(BytesIO(data)) as src:
        assert src.samplerate == 48000 and src.channels == 2
        iq = src.read(28*48000, dtype='float32')
    assert len(iq) == 28*48000
    z = iq[:,0]+1j*iq[:,1]
    osc = np.exp(2j*np.pi*22000*(np.arange(len(z))%48000)/48000).astype(np.complex64)
    taps = signal.firwin(801,4300,fs=48000,window=('kaiser',9.5))
    am = signal.oaconvolve(z*osc,taps,mode='same')[::4]
    freq,power = signal.welch(am,12000,nperseg=12000,noverlap=6000,return_onesided=False,detrend=False)
    candidates=np.flatnonzero(abs(freq)<=150)
    peak=candidates[np.argmax(power[candidates])]
    carrier=float(freq[peak])
    floor=(abs(freq-carrier)>50)&(abs(freq-carrier)<250)
    aligned=am*np.exp(-2j*np.pi*carrier*(np.arange(len(am))%12000)/12000)
    pilot=filtered(aligned,12)
    synced=aligned*np.conj(pilot)/np.maximum(abs(pilot),1e-20)
    re=filtered(synced.real,75,3750)
    quadrature=signal.hilbert(filtered(synced.imag,75,3750)).imag
    tracks={k:filtered(filtered(re+sign*quadrature,100,3400),200,1400)
            for k,sign in [('upper-common',-1),('lower-common',1)]}
    return dict(url=url, http_status=status, bytes_read=len(data), prefix_sha256=sha256(data).hexdigest(),
                analysed_input_samples=len(iq), carrier_relative_hz=carrier,
                carrier_above_local_median_db=float(10*np.log10(power[peak]/np.median(power[floor]))),
                seconds=[2,26], **am_health(tracks,2,26))


def main():
    api = f'https://api.github.com/repos/skgsara/kcbs-drm/git/trees/{COMMIT}?recursive=1'
    data,_ = request(api, 1048576)
    tree = json.loads(data)
    assert not tree['truncated']
    paths=sorted(x['path'] for x in tree['tree'] if x['path'].endswith('/receipt.json'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(receipt, paths))
    candidate=min((r for r in rows if r['path'].startswith('session-M/7l4iou-6122-')),key=lambda r:r['start_utc'])
    experiment=sample(candidate)
    save(HERE/'results.json',dict(protocol_sha256=digest(HERE/'protocol.md'), code_sha256=digest(Path(__file__)),
                                  source_tree=api, receipt_count=len(rows), receipts=rows, selected=candidate['path'],
                                  analogue_sample=experiment))
    print(json.dumps(experiment,indent=2))


if __name__ == '__main__':
    main()
