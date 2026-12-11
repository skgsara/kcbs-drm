"""Apply a modest gain and oversampled peak guard to a rendered listening WAV.

The script runs FFmpeg on the source WAV. The filter chain applies the gain, resamples to 4
times the source rate, runs alimiter (limit 0.73, attack 3 ms, release 25 ms, auto level off,
latency compensation on) and resamples back to the source rate. The script checks that the
number of samples did not change. It then sets every silent gap listed in the report to
zero and writes the result.

Inputs: source is the rendered WAV. It must be mono 16-bit PCM at 16, 32 or 48 kHz.
--report is the JSON report of that render (required). Its output_seconds must match the
length of the source, its timeline field must not be empty or false, and each entry of
silent_gaps gives start_seconds and duration_seconds inside the timeline.
--out is the WAV file to write (required). It must not exist yet.
--gain-db is the gain in dB, from -12 to 12 (default 2.2).
FFmpeg must be on the PATH.

Outputs: --out is a mono 16-bit PCM WAV at the source rate with the same number of samples.
The script prints nothing. A gain outside -12 to 12 dB is an argparse error with exit
status 2. Other failures raise an exception, ValueError for a source or report that fails a
check.

Used by: README.md, section "Render the contributed November recording", as the last step.
There it reads the --timeline render and its report.json, uses --gain-db 2.2 and writes
KCBS2_NOV25_UNVERIFIED_QUIET_17m40_32k.wav.
No record under docs/ or examples/ cites this script.
"""
import argparse
import json
from pathlib import Path
import subprocess
import wave

import numpy as np


def finish(source, report, dest, gain_db):
    with wave.open(str(source),'rb') as w:
        rate = w.getframerate()
        if (w.getnchannels(),w.getsampwidth()) != (1,2) or rate not in (16000,32000,48000):
            raise ValueError('expected a mono 16-bit PCM render at 16, 32, or 48 kHz')
        samples = w.getnframes()
    metadata = json.loads(report.read_text(encoding='utf-8'))
    if round(metadata['output_seconds']*rate) != samples or not metadata['timeline']:
        raise ValueError('report does not describe this counter timeline')
    ranges = [(round(g['start_seconds']*rate),round(g['duration_seconds']*rate))
              for g in metadata['silent_gaps']]
    if any(lo < 0 or size < 0 or lo+size > samples for lo, size in ranges):
        raise ValueError('silence interval falls outside the timeline')
    fx = (f'aformat=sample_fmts=flt,volume={gain_db:.2f}dB,aresample={4*rate},'
          f'alimiter=limit=0.73:attack=3:release=25:level=false:latency=true,aresample={rate}')
    output = subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(source.resolve()),
                             '-map','0:a:0','-af',fx,'-c:a','pcm_s16le','-f','s16le','pipe:1'],
                            check=True,capture_output=True,timeout=300)
    pcm = np.frombuffer(output.stdout,dtype='<i2').copy()
    if len(pcm) != samples:
        raise ValueError(f'peak processing changed the sample count: {samples} to {len(pcm)}')
    for lo,size in ranges:
        pcm[lo:lo+size] = 0
    with dest.open('xb') as file, wave.open(file,'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE','not compressed'))
        wav.writeframes(pcm.tobytes())


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path)
    ap.add_argument('--report',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--gain-db',type=float,default=2.2)
    a = ap.parse_args()
    if not -12 <= a.gain_db <= 12:
        ap.error('gain must be between -12 and 12 dB')
    finish(a.source,a.report,a.out,a.gain_db)
