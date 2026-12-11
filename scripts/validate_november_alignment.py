"""Check counter-based alignment on a known EVS/loss control and held-out runs.

The script loads scripts/align_november_evs.py by path and uses its features,
score_offsets and invoke functions, so the score is the same alignment score. Query
features are taken at the centre of every fourth 20 ms frame of each run WAV, from frame
12 on (frames 12, 16, 20, ...). The first 240 ms are skipped. The reference features are
taken every 10 ms. A query frame maps to reference index (start counter - 43709059) * 120
plus its own position in 10 ms steps. So all runs share one reference offset, at 1.2 s per
group, and offsets are searched in 10 ms steps.

Per run: each run is scored alone. The report gives its best offset, its peak score and
its score at the fixed offset 36.34 s (index 3634).

Held-out test: the first three runs in file name order choose the offset with the highest
score. The other runs are scored at that offset. The report also gives the test runs' own
best offset and peak, and the fraction of offsets at which the test runs score at least
as high as at the chosen offset. The report fixes train_runs at 3 and test_runs at 2.

Positive control: the reference audio is cut at a known offset of 50.0 s plus 1.2 s per
group after counter 43709059, one cut per run with the run's length. Each cut is encoded
with EVS at 13.2 kbps from 16 kHz input. Every frame except frames 0, 4, 8, ... is then
replaced by an erasure. These are the same 75% of slots (roles 1 to 3) that
scripts/align_november_evs.py erases. The stream is decoded at 16 kHz.
The control passes when the recovered offset is within 0.15 s of 50.0 s. The report note
says the dataset is small and exploratory and makes no intelligibility claim.

Inputs:
--indir DIR (default work/nov25_evs_alignment): directory with the run WAVs
UNVERIFIED_EVS_<start>-<end>.wav that scripts/align_november_evs.py writes. Each WAV
must be at 16 kHz. A relative path is taken from the repository root.
--out DIR (default work/nov25_evs_alignment_validation): output directory, relative to
the repository root. It must not exist yet; the script creates it and any missing parents.
--compiler gcc or tcc (default tcc): the EVS build for the positive control. tcc runs
work/ref/evs/build/EVS_cod.exe and EVS_dec.exe. gcc runs work/evs_gcc_independent/EVS_cod
and EVS_dec through wsl -d Ubuntu, with paths converted by build_evs_gcc_independent.
work/live/session_20261125T054037Z/ref_20261125T054037Z.ts is the reference recording.
FFmpeg converts its first audio stream to 16 kHz mono.

Outputs:
DIR/report.json has compiler, input_dir, per_run (counter_start, counter_end,
best_offset_seconds, peak, at_joint_36_34), holdout (train_runs, test_runs,
train_chosen_offset, train_peak, test_at_train_offset, test_best_offset, test_peak,
test_offset_fraction_at_least_selected), positive_control (inserted_reference_offset,
recovered_offset, peak, passed) and the note.
DIR/calls.json has every FFmpeg, encoder and decoder command with its return code and
the tail of its stderr.
The script prints the report as JSON. A temporary directory inside DIR holds the
intermediate files and is removed at the end.

Used by:
No record under docs/ or examples/ cites this script.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('alignment', ROOT/'scripts/align_november_evs.py')
align = importlib.util.module_from_spec(spec); spec.loader.exec_module(align)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--indir', default='work/nov25_evs_alignment')
    ap.add_argument('--out', default='work/nov25_evs_alignment_validation')
    ap.add_argument('--compiler', choices=('gcc','tcc'), default='tcc')
    a = ap.parse_args()
    out = ROOT/a.out
    out.mkdir(parents=True, exist_ok=False)
    paths = sorted((ROOT/a.indir).glob('UNVERIFIED_EVS_*.wav'))
    query, indices, run_ids, runs = [], [], [], []
    base = 43709059
    log = []
    for number,p in enumerate(paths):
        start,end = map(int,p.stem.split('_')[-1].split('-'))
        pcm, rate = sf.read(p,dtype='float32')
        assert rate == 16000
        centers = np.arange(12, len(pcm)//320, 4)*320+160
        query.append(align.features(pcm,centers))
        indices.extend(((start-base)*120+centers//160).tolist())
        run_ids.extend([number]*len(centers))
        runs.append((start,end,len(pcm),centers))
    query = np.concatenate(query)
    indices, run_ids = np.array(indices), np.array(run_ids)
    with tempfile.TemporaryDirectory(dir=out) as td:
        td=Path(td); refpath=td/'ref.raw'
        refsource=ROOT/'work/live/session_20261125T054037Z/ref_20261125T054037Z.ts'
        align.invoke(['ffmpeg','-nostdin','-v','error','-i',refsource,'-map','0:a:0',
                      '-ac','1','-ar','16000','-f','f32le',refpath],log)
        ref=np.fromfile(refpath,'<f4')
        features=align.features(ref,np.arange(len(ref)//160)*160)
        maxoffset=len(features)-1-int(indices.max())
        per_run=[]
        for number,run in enumerate(runs):
            mask=run_ids==number
            scores=align.score_offsets(query[mask],features,indices[mask],maxoffset)
            per_run.append(dict(counter_start=run[0],counter_end=run[1],
                                best_offset_seconds=float(scores.argmax())*.01,
                                peak=float(scores.max()),at_joint_36_34=float(scores[3634])))
        train=run_ids<3; test=~train
        trainscores=align.score_offsets(query[train],features,indices[train],maxoffset)
        chosen=int(trainscores.argmax())
        testscores=align.score_offsets(query[test],features,indices[test],maxoffset)
        holdout=dict(train_runs=3,test_runs=2,train_chosen_offset=chosen*.01,
                     train_peak=float(trainscores[chosen]),test_at_train_offset=float(testscores[chosen]),
                     test_best_offset=float(testscores.argmax())*.01,test_peak=float(testscores.max()),
                     test_offset_fraction_at_least_selected=float(np.mean(testscores>=testscores[chosen])))
        # Known source alignment, actual encode/decode, same 75% erased slots.
        positive=[]; known_offset=50.0
        for start,end,n,centers in runs:
            sample=round((known_offset+(start-base)*1.2)*16000)
            wave=np.clip(np.rint(ref[sample:sample+n]*32768),-32768,32767).astype('<i2')
            assert len(wave)==n
            inp,encoded,lossy,decoded=[td/name for name in ('input.raw','encoded.192','lossy.192','decoded.raw')]
            wave.tofile(inp)
            if a.compiler == 'gcc':
                from build_evs_gcc_independent import linux
                align.invoke(['wsl','-d','Ubuntu','--',linux(ROOT/'work/evs_gcc_independent/EVS_cod'),
                              '-q','-no_delay_cmp','13200','16',linux(inp),linux(encoded)],log)
            else:
                align.invoke([ROOT/'work/ref/evs/build/EVS_cod.exe','-q','-no_delay_cmp','13200','16',inp,encoded],log)
            words=np.fromfile(encoded,'<u2').reshape(-1,266)
            assert len(words)==n//320 and np.all(words[:,1]==264)
            with lossy.open('wb') as f:
                for i,wordsrow in enumerate(words):
                    f.write(wordsrow.tobytes() if i%4==0 else np.array([0x6b20,0],'<u2').tobytes())
            if a.compiler == 'gcc':
                from build_evs_gcc_independent import linux
                align.invoke(['wsl','-d','Ubuntu','--',linux(ROOT/'work/evs_gcc_independent/EVS_dec'),
                              '-q','-no_delay_cmp','16',linux(lossy),linux(decoded)],log)
            else:
                align.invoke([ROOT/'work/ref/evs/build/EVS_dec.exe','-q','-no_delay_cmp','16',lossy,decoded],log)
            y=np.fromfile(decoded,'<i2').astype(np.float32)/32768
            assert len(y)==n
            positive.append(align.features(y,centers))
        pscores=align.score_offsets(np.concatenate(positive),features,indices,maxoffset)
        pos=dict(inserted_reference_offset=known_offset,recovered_offset=float(pscores.argmax())*.01,
                 peak=float(pscores.max()),passed=bool(abs(float(pscores.argmax())*.01-known_offset)<.15))
        report=dict(compiler=a.compiler,input_dir=a.indir,per_run=per_run,holdout=holdout,positive_control=pos,
                    note='Small exploratory dataset; no intelligibility claim. Held-out test uses a lag selected only on first three runs.')
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        (out/'calls.json').write_text(json.dumps(log,indent=2),encoding='utf-8')
        print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    main()
