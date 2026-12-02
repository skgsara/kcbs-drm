"""Verify the public station-speech listener against independently sealed full broadcast PCM."""
from collections import Counter
from hashlib import sha256
from importlib import metadata, util
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
ROOT=next(p for p in HERE.parents if (p/'scripts/listen_kcbs_iq.py').is_file())
PUBLIC=ROOT/'examples/receiver-control/programme-listening'
FIELD=ROOT/'work/dec02-spectrum'
RAW=FIELD/'simulcast-validation/6140-12k.cf32'
PRIOR=FIELD/'programme-listening/expanded/cf32'
GRAPH=Path('models/kcbs-korean-acoustic-layer9.onnx')
REG='0f1e7f11a59ecc01f5fd7904eb3a3e6deea4e7f50888fa3265875c98bde27d37'
SEALED='d19ca099673ad9dc78438777509a6cf00e862bb80cc60aeef4536a0766640032'
FIXED='b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63'
IQ='0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0'
SAMPLES=9497600

def load(name,path):
    spec=util.spec_from_file_location(name,path)
    m=util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

bundled=load('single_cf32_staging',HERE.parents[2]/'bundled-harmonics/verify_rx.py')
native=load('wire_verifier',PUBLIC/'original-auditions/bundled-stable/verify.py')
stage_wheels=load('standalone_package',PUBLIC/'standalone.py')
sha=bundled.sha
read=native.read
save=native.save


def models(stage,manifest,station):
    import onnx
    graph=onnx.load(str(stage/GRAPH),load_external_data=False)
    initializers=graph.graph.initializer
    fit=read(STUDY/'held.json')
    assert sha(STUDY/'weights.npz')==fit['weights']
    with np.load(stage/station,allow_pickle=False) as weights, np.load(STUDY/'weights.npz',allow_pickle=False) as research:
        for k in weights:
            np.testing.assert_array_equal(weights[k],research['base_'+k])
        assert set(weights)=={k[5:] for k in research if k.startswith('base_')}
        fields={k:dict(shape=list(weights[k].shape),dtype=weights[k].dtype.str,elements=weights[k].size) for k in weights}
    return dict(graph=dict(file=str(GRAPH),sha256=sha(stage/GRAPH),bytes=(stage/GRAPH).stat().st_size,
                           initializers=len(initializers),initializer_elements=sum(int(np.prod(v.dims)) for v in initializers)),
                station=dict(file=station,sha256=sha(stage/station),bytes=(stage/station).stat().st_size,
                             arrays=fields,stored_scalars=sum(v['elements'] for v in fields.values()),research_sha256=fit['weights'],fitted_array_values_identical=True),
                installed_static_assets={k:dict(bytes=(stage/k).stat().st_size,sha256=pin) for k,pin in manifest.items()
                                         if Path(k).suffix in ('.npz','.json')})


def stage_files(stage):
    manifest_path=PUBLIC/'runtime-files.json'
    manifest=read(manifest_path)
    station,=[k for k in manifest if k.endswith('.npz') and 'station' in k.lower()]
    for key,pin in manifest.items():
        dest=stage/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        if key.endswith('.py'):
            shutil.copy2(ROOT/key,dest)
        else:
            bundled.link(ROOT/key,dest)
        assert sha(dest)==pin
    for src,dest,pin in ((ROOT/GRAPH,stage/GRAPH,FIXED),(RAW,stage/'input.cf32',IQ)):
        bundled.link(src,dest)
        assert sha(dest)==pin
    expected=read(HERE.parents[2]/'clean-speech.json')
    binary=stage/'build/dream-src/dream'
    binary.parent.mkdir(parents=True)
    bundled.link(ROOT/'work/dream-clear-control/dream',binary)
    assert sha(binary)==expected['dream_sha256']
    libdir=stage/'lib'
    libdir.mkdir()
    env=dict(PATH=os.defpath,LC_ALL='C',HOME=str(stage),TMPDIR=str(stage/'tmp'),LD_LIBRARY_PATH=str(libdir),
             KCBS_STAGE=str(stage),KCBS_EXCLUDED_CHECKOUT=str(ROOT),KCBS_GRAPH=str(stage/GRAPH),
             KCBS_OPEN_LOG=str(stage/'opens'),KCBS_ENTRIES=str(stage/'entries'),PYTHONDONTWRITEBYTECODE='1',
             PYTHONNOUSERSITE='1',PYTHONPATH=str(stage/'packages'),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    Path(env['TMPDIR']).mkdir()
    private={}
    for name,src in bundled.libs(binary,env).items():
        if src.is_relative_to(ROOT):
            bundled.link(src,libdir/name)
            private[name]=sha(libdir/name)
    assert private==expected['staged_dream_libraries_sha256']
    assert all(bundled.libs(binary,env)[k]==libdir/k for k in private)
    site=stage/'packages'
    site.mkdir()
    stage_wheels.packages(site)
    shutil.copyfile(HERE/'sitecustomize.py',site/'sitecustomize.py')
    shutil.copyfile(HERE/'probe.py',stage/'probe.py')
    guard=stage/'lib/guard.so'
    subprocess.run(['cc','-shared','-fPIC','-O2','-o',str(guard),str(HERE/'open_guard.c'),'-ldl'],check=True)
    signals=sorted(str(p.relative_to(stage)) for p in stage.rglob('*') if p.is_file() and p.suffix.lower() in
                   ('.cf32','.cs8','.wav','.flac','.m4a','.mp3','.mp4','.192','.g192','.pcm','.aac','.ogg','.onnx'))
    assert signals==['input.cf32',str(GRAPH)]
    preread=models(stage,manifest,station)
    env['LD_PRELOAD']=str(guard)
    return env,dict(manifest=sha(manifest_path),manifest_files=len(manifest),all_staged_hashes_verified=True,
                    initial_signals=['input.cf32'],allowed_graphs=[str(GRAPH)],models=preread,dream=sha(binary),
                    private_libraries=private,python_audit=sha(HERE/'sitecustomize.py'),native_audit_source=sha(HERE/'open_guard.c'),
                    native_audit_library=sha(guard),runtime_wheels={k:metadata.version(k) for k in stage_wheels.PACKAGES})


def compared_transport(out):
    # This historical delivery predates automatic rebasing. Recheck its surviving native wire
    # with the same row indices in a temporary copy, preserving every original receipt.
    previous=PRIOR/'radio/transport'
    old_cert=read(previous/'assembled-text.json')
    old_ledger=read(previous/'provenance.json')
    assert old_cert['provenance_sha256']==sha(previous/'provenance.json')
    original_paths={Path(p) for rows in old_ledger.values() for p,i in rows}
    path,=original_paths
    assert path.parts[-4:]==('delivery','radio','rf','msc.bin')
    assert path.parents[3].name.startswith('.programme-listening-') and path.parents[4]==PRIOR.parent
    with TemporaryDirectory() as tmp:
        clone=Path(tmp)
        transport_dir=clone/'radio/transport'
        transport_dir.mkdir(parents=True)
        rf=clone/'radio/rf'
        rf.mkdir()
        for f in ('msc.bin','signalling.bits'):
            bundled.link(PRIOR/'radio/rf'/f,rf/f)
        for f in ('report.json','packets.npz','data_units.npz','groups.npz','direct-slots.npz'):
            bundled.link(previous/f,transport_dir/f)
        wire=rf/'msc.bin'
        normalized={k:[[str(wire),i] for p,i in rows] for k,rows in old_ledger.items()}
        save(transport_dir/'provenance.json',normalized)
        services={wire:native.inspect_file(wire.with_name('signalling.bits'))['fac_services']}
        cert=native.scan_assembled_text(transport_dir,services)
        assert cert==dict(old_cert,provenance_sha256=sha(transport_dir/'provenance.json'))
        save(transport_dir/'assembled-text.json',cert)
        transport,coords=native.transport(clone,out,'transport')
        transport['earlier_original_ledger_sha256']=old_cert['provenance_sha256']
        transport['earlier_original_certificate_sha256']=sha(previous/'assembled-text.json')
        transport['temporary_rebase_of_earlier_ledger_only']=True
        return transport,coords


def verify(stage):
    assert sha(HERE/'protocol.md')==REG and sha(STUDY/'held.json')==SEALED
    held=read(STUDY/'held.json')['files']['nov28']
    env,setup=stage_files(stage)
    env.update(KCBS_PROBE_IQ=str(RAW),KCBS_PROBE_AM=str(FIELD/'simulcast-validation/6100-12k.cf32'),
               KCBS_PROBE_ARCHIVE=str(FIELD/'original-nov15-reference/kcbs2.2026-11-15.04_15_01.complete.m4a'))
    for name in ('KCBS_PROBE_IQ','KCBS_PROBE_AM','KCBS_PROBE_ARCHIVE'):
        assert Path(env[name]).is_file()
    with TemporaryDirectory() as outside:
        external=Path(outside)/'reference.m4a'
        external.write_bytes(b'guard probe')
        extra_graph=stage/'probe-only.onnx'
        extra_graph.write_bytes(b'guard probe')
        env.update(KCBS_PROBE_EXTERNAL=str(external),KCBS_PROBE_GRAPH=str(extra_graph))
        subprocess.run([sys.executable,'-B','probe.py'],cwd=stage,env=env,check=True)
        extra_graph.unlink()
    probe=(stage/'opens').read_text().splitlines()
    assert Counter(t.split('\t')[1] for t in probe if t.startswith('DENY\t'))==dict(checkout=3,signal=1,graph=1)
    (stage/'opens').unlink()
    (stage/'entries').unlink()
    args=['scripts/listen_kcbs_iq.py','input.cf32','out','--sample-rate','12000','--station-speech','--stable-music']
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    initial_cpu=(before.ru_utime,before.ru_stime)
    started=time.monotonic()
    with (stage/'run.log').open('w') as log:
        proc=subprocess.run([sys.executable,'-B',*args],cwd=stage,env=env,stdout=log,stderr=subprocess.STDOUT)
    elapsed=time.monotonic()-started
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    if proc.returncode:
        raise ValueError((stage/'run.log').read_text()[-3500:])
    traces=(stage/'opens').read_text().splitlines()
    entries=(stage/'entries').read_text().splitlines()
    assert entries.count('listen_kcbs_iq.py')==entries.count('receive_drm_iq.py')==1
    assert not any('deny' in t.lower().split()[0] for t in traces)
    assert any(str(stage/GRAPH) in t for t in traces) and any(str(stage/'input.cf32') in t for t in traces)
    weight=setup['models']['station']['file']
    assert any(str(stage/weight) in t for t in traces)
    out=stage/'out'; delivery=read(out/'report.json'); radio=read(out/'radio/report.json')
    assert delivery['receiver_report_sha256']==sha(out/'radio/report.json')
    assert delivery['iq_sha256']==IQ and delivery['sample_rate_hz']==12000 and delivery['consumed_sample_pairs']==3600000
    assert not delivery['verified_audio_words'] and not delivery['verified_audio_files']
    before=read(PRIOR/'radio/report.json')
    for k in ('services','sample_pairs','consumed_sample_pairs','crc_valid_packets','crc_valid_assigned_units',
              'unique_complete_counters','coverage','direct_slots','assembled_text','audio'):
        assert radio[k]==before[k],k
    tr,coords=compared_transport(out)
    assert tr['sha256']['direct-slots.npz']==held['direct']['sha256']
    outputs={}
    for role in ('speech','music'):
        m=delivery[role]
        assert m['projection_sha256']==held['direct']['sha256']
        item,=m['files']
        assert item['received_ranges']==[[0,14840]] and not item['silence_samples']
        first=item['first_native_tick']*20+item['first_slot']
        np.testing.assert_array_equal(coords,np.arange(14840)+first)
        path=out/item['file']; assert sha(path)==item['sha256']
        pcm,rate=sf.read(path,dtype='int16')
        assert pcm.shape==(SAMPLES,) and rate==32000
        raw=sha256(pcm.astype('<i2',copy=False).tobytes()).hexdigest()
        peak=int(np.max(abs(pcm.astype(np.int32))))
        rails=int(np.count_nonzero((pcm==-32768)|(pcm==32767)))
        assert not rails
        outputs[role]=dict(profile=m['profile'],file=path.name,sha256=sha(path),pcm_sha256=raw,peak=peak,rails=rails,
                           samples=len(pcm),first_native_word=first,received_ranges=item['received_ranges'],absent_samples=0)
        if role=='speech':
            assert raw==held['arms']['received']['pcm'] and peak==held['arms']['received']['peak']
            assert held['baseline']['sha256']==item['station_source_sha256']
            assert item['station_model_sha256']==setup['models']['station']['sha256']
            assert item['station_gain']==held['arms']['received']['gain'] and item['station_peak']==peak
            assert item['sha256']=='a836fcbc091d9dfb0665c6d207262d853764f95755cd88e176fdaf793a84dd75'
            assert item['harmonic_words']==3150 and m['profile']=='station_adapted_pitch_synchronous_speech'
            # Open the original evaluator only in the parent, after the isolated CLI has exited.
            sys.path.insert(0,str(STUDY))
            from freeze_station import render
            expected,health=render('nov28','received')
            np.testing.assert_array_equal(pcm,expected)
            assert health['gain']==held['arms']['received']['gain']
            both=[]
            for cut in read(STUDY/'auditions/excerpts.json')['excerpts']:
                clip=STUDY/'auditions'/cut['file']
                assert sha(clip)==cut['sha256']
                y,rate=sf.read(clip,dtype='int16')
                a=cut['first_sample']; assert rate==32000
                np.testing.assert_array_equal(pcm[a:a+len(y)],y)
                both.append(dict(file=cut['file'],sha256=cut['sha256'],samples=len(y),first_sample=a))
            outputs[role].update(research_array_compared_samples=len(expected),changed_samples=0,matched_excerpts=both,
                                 station_gain=item['station_gain'],pitch_gain=item['harmonic_gain'],harmonic_words=item['harmonic_words'],
                                 harmonic_source_sha256=item['station_source_sha256'],station_model_sha256=item['station_model_sha256'])
        else:
            assert m['bass_phase_policy']=='broadband_anchored_quadrature_120ms'
            outputs[role]['bass_phase_policy']=m['bass_phase_policy']
    assert setup['manifest']==sha(PUBLIC/'runtime-files.json')
    normalized=lambda lines:[s.replace(str(stage),'<stage>') for s in lines]
    procstat=dict(wall_s=elapsed,user_s=after.ru_utime-initial_cpu[0],system_s=after.ru_stime-initial_cpu[1],
                  maximum_child_rss_kib=after.ru_maxrss)
    shutil.copyfile(out/'radio/report.json',HERE/'receiver-report.json')
    shutil.copyfile(out/'report.json',HERE/'listener-report.json')
    assert sha(HERE/'receiver-report.json')==delivery['receiver_report_sha256']
    return dict(protocol=REG,verifier=sha(Path(__file__)),command=args,stage=setup,protected_preflight_events=normalized(probe),
                observed_file_access_counts=dict(Counter(normalized(traces))),entrypoints=entries,process_time=procstat,
                input=IQ,held=SEALED,received_pairs=3600000,verified_complete_evs_words=0,outputs=outputs,transport=tr,
                source_receiver_report=sha(PRIOR/'radio/report.json'),fresh_receiver_report=sha(out/'radio/report.json'),
                native_report=sha(HERE/'receiver-report.json'),native_listening_report=sha(HERE/'listener-report.json'))


if __name__=='__main__':
    with TemporaryDirectory(prefix='kcbs-station-speech-',dir='/tmp') as folder:
        receipt=verify(Path(folder))
    save(HERE/'results.json',receipt)
