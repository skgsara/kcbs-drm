"""Author, receive and verify an IQ-only noisy AUDIO control using registered Seoul words."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
ROOT = ACOUSTICS.parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
from evs_gsc_excitation import gsc_excitation
from evs_direct_gsc_envelope import gsc_envelope, export_gsc_envelope
from received_gsc_excitation import export_gsc_excitation
from receive_drm_iq import offline_dream

SEEDS = (2026122201, 2026122202)
COHORT = ACOUSTICS/'seoul-spectrum/receipt.json'
PREPARED = ROOT/'work/dec01-iq/seoul-speech/prepared'
STOCK = ROOT/'work/ref/evs/src/c-code'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tx = load('partial_speech_sender', ACOUSTICS/'partial-speech-rf/transmit.py')
verify_fields = load('noisy_audio_stock', ACOUSTICS/'gsc-excitation/verify.py')


def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def afh(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def ledger():
    sources = json.loads(COHORT.read_text())['speakers']
    blocks, speakers, frames, counts = [], [], [], []
    for i, source in enumerate(sources):
        path = PREPARED/source['speaker']/'speech.192'
        if digest(path) != source['stream_sha256']:
            raise ValueError('registered Seoul G.192 bytes changed')
        rows = np.fromfile(path, '<u2').reshape(-1,266)
        assert len(rows) == source['frames'] and (rows[:,:2] == [0x6b21,264]).all()
        bits = rows[:,2:][:,np.repeat(tx.DIRECT_COLUMNS, 8)]
        assert np.isin(bits,(0x7f,0x81)).all()
        visible = np.packbits(bits == 0x81,axis=1)
        mode, flags = visible[:,0], visible[:,int(tx.DIRECT_COLUMNS[:5].sum())]
        band = (flags >> 3) & 15
        eligible = np.flatnonzero(((mode & 0xfc)==0x68) & ((flags & 128)!=0) & (band>=1) & (band<=10))
        blocks.append(visible[eligible])
        speakers.append(np.full(len(eligible),i,dtype=np.uint8))
        frames.append(eligible.astype('<i4'))
        runs = [len(v) for v in np.split(eligible,np.flatnonzero(np.diff(eligible)!=1)+1) if len(v)]
        counts.append(dict(speaker=source['speaker'],recording=source['recording'],source_frames=len(rows),
                           gsc_frames=len(eligible),runs=len(runs),longest_source_run_frames=max(runs,default=0),
                           g192_sha256=source['stream_sha256'], full_pcm_sha256=source['decoded_pcm_sha256']))
    v, s, f = map(np.concatenate, (blocks,speakers,frames))
    original = len(f)
    n = (-original) % 60
    order = np.r_[np.arange(original),np.arange(n)]
    return v[order], s[order], f[order], original, counts


def transmit_and_receive(directory, visible, seed):
    directory.mkdir()
    data, filler = tx.pack(visible,seed)
    packets, iq = directory/'rows.bin', directory/'test.wav'
    packets.write_bytes(data)
    modulator = tx.MODULATOR.resolve(strict=True)
    with (directory/'modulate.log').open('wb') as log:
        subprocess.run([modulator,packets,iq],cwd=directory,stdout=log,stderr=subprocess.STDOUT,check=True)
    info=sf.info(iq)
    assert (info.channels,info.samplerate,info.frames)==(2,48000,(30+len(visible)//20+24)*19200)
    native=directory/'receiver'
    # The native receiver process gets the IQ file and a fresh output directory only.
    with (directory/'receive.log').open('wb') as log:
        subprocess.run([sys.executable,'-B',ACOUSTICS/'vowel-rf/receive.py',iq,native],
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    projection=native/'direct-slots.npz'
    export_gsc_excitation(projection,native/'direct-gsc-excitation.npz')
    export_gsc_envelope(projection,native/'direct-gsc-envelope.npz')
    return dict(seed=seed,filler_sha256=afh(filler),packets_sha256=digest(packets),
                iq_sha256=digest(iq),iq_sample_pairs=info.frames,iq_rate_hz=info.samplerate)


def verify_radio(native, visible):
    first, ticks = 3*tx.FIRST_COUNTER, len(visible)//20
    target = np.arange(first,first+ticks)
    projection_path = native/'direct-slots.npz'
    with np.load(projection_path,allow_pickle=False) as arc:
        rf_ticks=arc['ticks']
        where=np.searchsorted(rf_ticks,target)
        np.testing.assert_array_equal(rf_ticks[where],target)
        mask=arc['direct_octet_mask'][where].reshape(-1,33)
        data=arc['direct_octets'][where].reshape(-1,33)
        np.testing.assert_array_equal(mask,np.broadcast_to(tx.DIRECT_COLUMNS,mask.shape))
        np.testing.assert_array_equal(data[:,tx.DIRECT_COLUMNS],visible)
        assert not data[:,~tx.DIRECT_COLUMNS].any()
    word=np.zeros((len(visible),33),np.uint8)
    word[:,tx.DIRECT_COLUMNS]=visible
    reference=gsc_excitation(word,mask)
    field_hashes={}
    with np.load(native/'direct-gsc-excitation.npz',allow_pickle=False) as arc:
        on_programme=(arc['ticks']>=first)&(arc['ticks']<first+ticks)
        idx=(arc['ticks'][on_programme].astype(np.int64)-first)*20+arc['slots'][on_programme]
        np.testing.assert_array_equal(idx,np.arange(len(visible)))
        np.testing.assert_array_equal(arc['mode_octets'][on_programme],word[:,0])
        fields={k:arc[k][on_programme] for k in reference if k!='source_row'}
        for k,value in fields.items():
            np.testing.assert_array_equal(value,reference[k])
            field_hashes[k]=afh(value)
        guard_exc=int((~on_programme).sum())
    rel,abs_target=gsc_envelope(word,mask)
    with np.load(native/'direct-gsc-envelope.npz',allow_pickle=False) as arc:
        on_programme=(arc['ticks']>=first)&(arc['ticks']<first+ticks)
        idx=(arc['ticks'][on_programme].astype(np.int64)-first)*20+arc['slots'][on_programme]
        np.testing.assert_array_equal(idx,np.arange(len(visible)))
        np.testing.assert_array_equal(arc['relative_log10'][on_programme],rel)
        np.testing.assert_array_equal(arc['absolute_log10'][on_programme],abs_target)
        assert arc['relative_mask'][on_programme,:8].all()
        assert not arc['absolute_mask'][on_programme,:8].any()
        guard_bands=int(arc['relative_mask'][~on_programme,:8].all(axis=1).sum())
    field_hashes['eight_relative_log10_bands']=afh(rel[:,:8])
    return (dict(submitted_ticks=ticks,recovered_ticks=len(where),outside_submitted_range_ticks=len(rf_ticks)-ticks,
                 guard_noisy_excitation_rows=guard_exc,guard_low_band_rows=guard_bands,
                 direct_octets_matching=int(mask.sum()),direct_octets_sha256=afh(visible),
                 field_array_sha256=field_hashes),fields,rel[:,:8])


def stock_control(tmp, fields, low_bands, speakers, frames, sources, original):
    # Reuse the public stock field observer. Add its published GSC low-band trace
    # to the same binary so both originate in the intact source decoding pass.
    src=tmp/'src'
    (src/'lib_com').mkdir(parents=True)
    for directory in ('lib_dec','lib_enc'):
        (src/directory).symlink_to(STOCK/directory,target_is_directory=True)
    for path in (STOCK/'lib_com').iterdir():
        dest=src/'lib_com'/path.name
        if path.name!='gs_gains.c':
            dest.symlink_to(path)
            continue
        text=path.read_text()
        anchor='    return mean_4g;'
        pos=text.index(anchor,text.index('float gsc_gaindec('))
        hook=('    fprintf(stderr,"GSC_B %d",gsc_frame);\n'
              '    for (i=0;i<8;i++) fprintf(stderr," %a",(double)old_y_gain[i]);\n'
              "    fputc('\\n',stderr);\n")
        dest.write_text('extern int gsc_frame;\n'+text[:pos]+hook+text[pos:])
    binary=verify_fields.observer(src,tmp)
    counts=dict(intervals=0,joint_gain_pairs=0,signed_pulses=0,relative_bands=0)
    for speaker,source in enumerate(sources):
        subset=np.flatnonzero(speakers[:original]==speaker)
        if not len(subset):
            continue
        select={int(frames[j]):j for j in subset}
        stream=PREPARED/source['speaker']/'speech.192'
        output=tmp/'observer.pcm'
        result=subprocess.run([binary,'-q','32',stream,output],capture_output=True,check=True)
        if digest(output)!=source['full_pcm_sha256']:
            raise ValueError('stock hook changed registered whole-source PCM')
        seen=set()
        for line in result.stderr.splitlines():
            if not line.startswith(b'GSC_'):
                continue
            label,frame,*items=line.split()
            frame=int(frame)
            if frame not in select:continue
            j=select[frame]
            if label==b'GSC_B':
                key=frame,-1,label
                np.testing.assert_array_equal(low_bands[j],
                    np.array([float.fromhex(v.decode()) for v in items],np.float32))
                counts['relative_bands']+=8
            else:
                sf=int(items.pop(0))
                key=frame,sf,label
                if label==b'GSC_P':
                    lag=float.fromhex(items[1].decode())
                    assert fields['lag_bounds'][j,sf,0]<=lag<=fields['lag_bounds'][j,sf,1]
                    counts['intervals']+=1
                elif label==b'GSC_G' and sf<3:
                    assert fields['gain_indices'][j,sf]==int(items[2])
                    stock=[float.fromhex(x.decode()) for x in items[3:]]
                    np.testing.assert_array_equal([fields['pitch_gains'][j,sf],fields['innovation_factors'][j,sf]],stock)
                    counts['joint_gain_pairs']+=1
                elif label==b'GSC_C' and sf>=2:
                    code=np.array(items[1:],np.int8)
                    for col,delta,start in ([(0,2,1)] if sf==2 else [(1,4,2),(2,4,3)]):
                        pos=np.flatnonzero(code[start::delta])*delta+start
                        np.testing.assert_array_equal(pos,[fields['pulse_positions'][j,col]])
                        assert code[pos[0]]==fields['pulse_signs'][j,col]
                        counts['signed_pulses']+=1
            assert key not in seen
            seen.add(key)
        assert len(seen)==13*len(subset)
    assert counts==dict(intervals=4*original,joint_gain_pairs=3*original,signed_pulses=3*original,relative_bands=8*original)
    return counts


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path,help='fresh work directory, or previous successful receivers using --reuse')
    p.add_argument('--receipt',type=Path,required=True)
    p.add_argument('--reuse',action='store_true')
    args=p.parse_args()
    work=args.work.resolve()
    work.mkdir(parents=True,exist_ok=args.reuse)
    visible,speaker,frame,original,sources=ledger()
    reports=[]
    for i,seed in enumerate(SEEDS):
        directory=work/f'variant-{i+1}'
        if not args.reuse:
            sent=transmit_and_receive(directory,visible,seed)
            (directory/'sender.json').write_text(json.dumps(sent,indent=2)+'\n')
        else:
            sent=json.loads((directory/'sender.json').read_text())
            assert sent['iq_sha256']==digest(directory/'test.wav')
        validation,fields,relative=verify_radio(directory/'receiver',visible)
        reports.append(dict(**sent,**validation))
    assert reports[0]['field_array_sha256']==reports[1]['field_array_sha256']
    assert reports[0]['iq_sha256']!=reports[1]['iq_sha256']
    assert reports[0]['filler_sha256']!=reports[1]['filler_sha256']
    with TemporaryDirectory() as temp:
        stock=stock_control(Path(temp),fields,relative,speaker,frame,sources,original)
    np.savez_compressed(work/'source-slots.npz',speaker=speaker,frame=frame,
                        is_padding=np.arange(len(frame))>=original)
    result=dict(registered_corpus='OpenSLR 113 Seoul Corpus CC BY-NC 2.0',sources=sources,
                original_eligible_frames=original,transmitted_slots=len(frame),
                duplicate_padding=len(frame)-original,first_native_tick=3*tx.FIRST_COUNTER,
                source_contiguous_runs=sum(s['runs'] for s in sources),
                longest_source_run_frames=max(s['longest_source_run_frames'] for s in sources),
                native_dream_sha256=digest(offline_dream(None)),
                speakers_with_eligible_frames=sum(s['gsc_frames']>0 for s in sources),
                submission_order='registered speaker order, ascending source frame, then prefix padding to complete final group',
                speaker_index_sha256=afh(speaker),source_frame_index_sha256=afh(frame),
                full_stock_checks_on_unique_source_frames=stock,radio=reports,
                provenance_sha256={str(path.relative_to(ROOT)):digest(path) for path in
                    (HERE/'control.py',HERE/'protocol.md',COHORT,ACOUSTICS/'partial-speech-rf/transmit.py',
                     ACOUSTICS/'vowel-rf/receive.py',ACOUSTICS/'gsc-excitation/verify.py',tx.MODULATOR,
                     STOCK/'lib_com/gs_gains.c')})
    args.receipt.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
