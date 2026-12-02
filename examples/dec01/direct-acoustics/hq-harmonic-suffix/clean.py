"""Verify the ordinary music receiver's emitted HQ and FD-BWE CSV from a single Nov19 raw IQ."""
import argparse
import csv
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
PROFILE=ROOT/'examples/receiver-control/estimated-music'
IQ_SHA='ebfab80f511044e48966836b70516505c8ecccfce31c49277c9eae92908b3042'
GAIN=(0.3981071710586548,1.258925437927246,3.981071949005127,12.589254379272461)
FDS=('noise','transient','normal','harmonic')
LAGS=['hq_harmonic_lag_0','hq_harmonic_lag_1','hq_harmonic_gain_index','hq_harmonic_noise_amplitude_gain']
LEVELS=['fd_bwe_level_6150_6550_hz','fd_bwe_level_7150_7550_hz','fd_bwe_level_8150_8550_hz']
TIME=[f'fd_bwe_transient_gain_sf{i}' for i in range(3)]


def verify_csv(root):
    report=json.loads((root/'report.json').read_bytes())
    assert [s['service_id'] for s in report['services']]==['A00002']
    proj=root/report['direct_slots']['file']
    with np.load(proj,allow_pickle=False) as z:t,w,m=z['ticks'],z['direct_octets'],z['direct_octet_mask']
    # Extract unambiguous addresses directly, independently of the CSV writer's helpers.
    table={}
    logs={s:0 for s in FDS}
    hq=0
    with np.load(ROOT/'scripts/evs_fd_bwe_levels.npz',allow_pickle=False) as z: lookup=z['q1']
    for i,j in zip(*np.nonzero(m[:,:,0])):
        mode=int(w[i,j,0]);val={}
        if mode==249 and m[i,j,32]:
            n=int(w[i,j,32]);v=n%4
            val.update(zip(LAGS,[n//8%2,n//4%2,v,GAIN[v]]));hq+=1
        if mode//4 in [0x6c//4,0x74//4] and m[i,j,29]:
            a=int(w[i,j,29]);b=int(w[i,j,30])
            cl=(a//32)%4
            val['fd_bwe_class']=FDS[cl];logs[FDS[cl]]+=1
            if cl==1:
                val[TIME[0]]=2**((a//2)%16)
                if m[i,j,30]:
                    val[TIME[1]]=2**((a%2)*8+b//32)
                    val[TIME[2]]=2**((b//2)%16)
            elif m[i,j,30]:
                val.update(zip(LEVELS,lookup[a%32,b//2]*.5))
        if val:table[int(t[i])*20+int(j)]=val
    acoustic=report['direct_acoustics']
    path=root/acoustic['file']
    seen=set(); populated=0
    with path.open() as f:
        for row in csv.DictReader(f):
            key=60*int(row['counter'])+20*int(row['phase'])+4*int(row['cycle'])+int(row['position'])-1
            expect=table.get(key,{})
            if expect:
                assert key not in seen
                seen.add(key)
            for col in LAGS+['fd_bwe_class']+LEVELS+TIME:
                cell=row[col]
                if col not in expect:
                    assert not cell,(key,col,cell)
                elif col=='fd_bwe_class':
                    assert cell==expect[col]
                    populated+=1
                else:
                    assert float(cell)==float(expect[col]),(key,col,cell,expect[col])
                    populated+=1
    assert seen==set(table) and hq>0 and sum(logs.values())>0
    return dict(projection=proj,csv=path,hq_suffix_rows=hq,fd_class_rows=logs,
                csv_coordinates_with_new_fields=len(table),independently_matched_nonblank_fields=populated,
                full_eligible_cells_and_ineligible_blanks_checked=True)


def run(iq,dream,dest):
    spec=spec_from_file_location('fixture_stage',PROFILE/'standalone.py')
    staging=module_from_spec(spec);spec.loader.exec_module(staging)
    # The established staging helper's fixture constant defaults to the quiet Nov27
    # input. Pin the one positive, unmodified raw test input for this isolated replay.
    if staging.digest(iq)!=IQ_SHA:raise ValueError('Expected the registered November 19 17:09:40 IQ')
    staging.IQ_SHA=IQ_SHA
    with TemporaryDirectory(prefix='kcbs-active-fields-',dir='/tmp') as temp:
        stage=Path(temp)
        env,setup=staging.stage_runtime(stage,iq,dream,manifest=PROFILE/'runtime-files.json')
        (stage/'input.wav').rename(stage/'input.cs8')
        guard=stage/'guard';guard.mkdir()
        (guard/'sitecustomize.py').write_text("""import os,sys
base=os.environ['EXCLUDE_CHECKOUT']
def audit(name,args):
 if name=='open' and isinstance(args[0],(str,bytes)):
  path=os.path.realpath(os.fsdecode(args[0]))
  if path==base or path.startswith(base+os.sep):
   raise PermissionError('checkout reads blocked during receiver run')
sys.addaudithook(audit)
""")
        env.update(PYTHONPATH=str(guard),EXCLUDE_CHECKOUT=str(ROOT))
        subprocess.run([sys.executable,'-B','-c',"""import os
try: open(os.path.join(os.environ['EXCLUDE_CHECKOUT'],'README.md'))
except PermissionError: pass
else: raise RuntimeError('missing read guard')"""],cwd=stage,env=env,check=True)
        args=['scripts/receive_drm_iq.py','input.cs8','rx','--sample-rate','912000','--estimate-music']
        subprocess.run([sys.executable,'-B',*args],cwd=stage,env=env,check=True,stdout=subprocess.DEVNULL)
        checked=verify_csv(stage/'rx')
        result=dict(**setup,iq_sha256=IQ_SHA,sole_iq='input.cs8',cli=args,source_checkout_runtime_reads_blocked=True,
                    projection_sha256=staging.digest(checked.pop('projection')),csv_sha256=staging.digest(checked.pop('csv')),
                    **checked)
    with dest.open('x') as f:json.dump(result,f,indent=2);f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path);p.add_argument('dream',type=Path);p.add_argument('new_result',type=Path)
    a=p.parse_args();run(a.iq,a.dream,a.new_result)
