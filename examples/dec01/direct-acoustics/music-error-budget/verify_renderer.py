"""Check portable music inference against both native replays and the measured RF waveform."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

import numpy as np


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
SPECTRUM=ROOT/'work/dec02-spectrum'
PREVIOUS=SPECTRUM/'music-waveform-training'
ESTIMATOR=SPECTRUM/'music-error-budget/estimator'
sys.path.insert(0,str(ROOT/'scripts'))
import estimate_kcbs_music as writer
import kcbs_music_waveform as receiver


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def array_input(name):
    source=PREVIOUS/'input/fold-rf'/(name+'.npz')
    with np.load(source,allow_pickle=False) as z:
        words,coords,selected,ridge=(z[k] for k in ('words','coords','score_mask','bands'))
    return words,coords,selected,ridge


def file_edge(scratch,words,coords,expected,model):
    if writer.MAX_FILE_WORDS!=90000 or coords[0]%20 or len(coords)%20:
        raise ValueError('Expected ordinary production file limit and whole native rows')
    # Preserve the real received word coordinates and move only the origin of the
    # file grid by prepending one separated test word. The genuine continuous
    # radio run then straddles the actual 30-minute write boundary at row 240.
    boundary=int(coords[240])
    origin=boundary-writer.MAX_FILE_WORDS
    ticks=np.r_[origin//20,coords[::20]//20]
    grid=np.zeros((len(ticks),20,33),np.uint8)
    mask=np.zeros_like(grid,dtype=bool)
    grid[0,0]=words[0]; mask[0,0]=receiver.VISIBLE
    grid[1:]=words.reshape(-1,20,33); mask[1:]=receiver.VISIBLE
    projected=scratch/'edge.npz'
    np.savez(projected,ticks=ticks,direct_octets=grid,direct_octet_mask=mask)
    out=scratch/'audio'
    info=writer.render(projected,out,model,receiver.iter_run,receiver.MODEL_SHA256)
    if [p['timeline_slots'] for p in info['files']]!=[1,240,len(coords)-240]:
        raise ValueError('Unexpected production segment layout')
    playback=[]
    for row in info['files'][1:]:
        with wave.open(str(out/row['file'])) as src:
            playback.append(np.frombuffer(src.readframes(src.getnframes()),dtype='<i2').reshape(-1,640))
    actual=np.concatenate(playback)
    np.testing.assert_array_equal(expected,actual)
    return dict(production_file_words=writer.MAX_FILE_WORDS,artificial_origin_native_word=origin,
                real_native_split_word=boundary,compared_radio_words=len(expected),exact=True,
                eight_words_straddling_split_pcm_sha256=raw(actual[236:244]),
                layout_test='One earlier separated fixture word places the 30-minute file boundary inside the genuine RF run.')


def isolated(work,words,coords,expected):
    # An isolated Python subprocess imports the three runtime modules from its
    # scratch directory. Training code, acoustic datasets and the project are
    # absent from its module path. Only the signed model and direct run are input.
    for name in ('kcbs_music_waveform.py','evs_direct_tcx.py','evs_direct_acoustics.py'):
        shutil.copyfile(ROOT/'scripts'/name,work/name)
    shutil.copyfile(receiver.DEFAULT_MODEL,work/'model.npz')
    np.savez(work/'direct.npz',words=words,coords=coords)
    code="""from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from kcbs_music_waveform import load_model, estimate_run
with np.load('direct.npz') as src:
    estimate_run(src['words'],src['coords'],load_model('model.npz'),max_block_frames=127).tofile('estimated.pcm')
"""
    subprocess.run([sys.executable,'-I','-B','-c',code],cwd=work,capture_output=True,check=True)
    result=np.fromfile(work/'estimated.pcm','<i2').reshape(-1,640)
    np.testing.assert_array_equal(result,expected)
    return raw(result)


def verify():
    pin=json.loads((HERE/'estimator-manifest.json').read_bytes())
    model=receiver.load_model()
    reports={}
    for name in ('3205','6140'):
        words,coords,selected,ridge=array_input(name)
        p=pin['sources'][name]
        path=ESTIMATOR/p['file']
        if digest(path)!=p['sha256']:
            raise ValueError('Research receiver archive differs')
        with np.load(path,allow_pickle=False) as z:
            ref=z['coarse']
            np.testing.assert_array_equal(coords,z['coordinates'])
        with np.load(PREVIOUS/'models'/(name+'.npz'),allow_pickle=False) as z:
            baseline=z['candidate']
        X,Y=receiver._predict_bands(words,model)
        np.testing.assert_array_equal(X,ridge)
        np.testing.assert_array_equal(Y,baseline)
        tested=(73,256,512,len(coords)+1)
        for size in tested:
            chunks=list(receiver.iter_run(words,coords,model,max_block_frames=size))
            if max(map(len,chunks))>size or min(map(len,chunks))<=0:
                raise ValueError('Output block size differs')
            for x in chunks:
                if x.dtype!=np.int16 or x.ndim!=2 or x.shape[1]!=640:
                    raise ValueError('Invalid chunked PCM format')
            np.testing.assert_array_equal(np.concatenate(chunks),ref)
        if raw(ref[selected])!=p['signed_scored_pcm_sha256']['coarse']:
            raise ValueError('Scored reference PCM checksum differs')
        reports[name]=dict(total_received_words=len(words),scored_words=int(selected.sum()),
                   frozen_ridge_sha256=raw(X),frozen_corrected_bands_sha256=raw(Y),
                   complete_pcm_sha256=raw(ref),scored_pcm_sha256=raw(ref[selected]),verified_chunk_sizes=tested,
                   all_complete_samples_identical=True)
        if name=='3205':
            with TemporaryDirectory() as directory:
                root=Path(directory)
                edge=file_edge(root,words,coords,ref,model)
                isolated_hash=isolated(root,words,coords,ref)
            segment=words[225:238].copy()
            altered=segment.copy()
            altered[:,~receiver.VISIBLE]=np.uint8(255)-altered[:,~receiver.VISIBLE]
            ids=coords[225:238]
            np.testing.assert_array_equal(receiver.estimate_run(segment,ids,model,max_block_frames=1),
                                          receiver.estimate_run(altered,ids,model,max_block_frames=13))
            single=receiver.estimate_run(segment[:1],ids[:1],model)
            if single.shape!=(1,640) or receiver.estimate_run(segment[:0],ids[:0],model).shape!=(0,640):
                raise ValueError('Empty or single-word endpoint failed')
    return dict(code_sha256=digest(ROOT/'scripts/kcbs_music_waveform.py'),model_sha256=digest(receiver.DEFAULT_MODEL),
                builder_sha256=digest(ROOT/'models/build_music_renderer.py'),synth_halo_words=receiver.HALO_FRAMES,
                receiver=reports,isolated_runtime_sha256=isolated_hash,file_boundary=edge,
                placeholder_invariance=True,one_word_blocks_and_singleton_run=True,
                research_manifest_sha256=digest(HERE/'estimator-manifest.json'),verification_sha256=digest(Path(__file__)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    out=json.dumps(verify(),indent=2)+'\n'
    with args.output.open('x') as f:
        f.write(out)
