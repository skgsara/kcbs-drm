"""Check interval and error-substitution arithmetic against stock PVQ with synthetic inputs."""
import json
from pathlib import Path
import subprocess

import numpy as np

from probe import HERE, OUT, engine, SRC, prefix, ranks, PARAMS, digest


def run():
    units=['lib_com/'+n for n in ('bitstream','tools','pvq_com','index_pvq_opt','rom_com','basop_util',
                                   'basop32','basop_mpy','range_com','enh1632')]
    units+=['lib_dec/range_dec','lib_dec/pvq_decode']
    paths=[SRC/(u+'.c') for u in units]
    subprocess.run(['gcc','-std=gnu99','-O1','-ffunction-sections','-fdata-sections',
        *['-I'+str(SRC/d) for d in ('lib_com','lib_enc','lib_dec')],HERE/'stock5.c',*(p for p in paths if p.exists()),
        '-Wl,--gc-sections','-Wl,--wrap=mpvq_decode_vec','-lm','-o',OUT/'stock5'],check=True)
    fn=engine()
    rng=np.random.default_rng(903225)
    statistics={}
    for st,params in PARAMS.items():
        ws=rng.integers(256,size=(5000,33),dtype=np.uint8)
        ws[0]=0;ws[1]=255
        # Force repeated early alphabet and suffix overflow boundaries in addition to random cases.
        ws[2:80,st//8:st//8+6]=255
        obs=subprocess.run([OUT/'stock5',str(st)],input=ws.tobytes(),stdout=subprocess.PIPE,check=True).stdout
        truth=np.frombuffer(obs,'=u4').reshape(-1,3)
        m=np.ones(ws.shape,bool)
        n=len(ws)
        _,low,mask,sign,flags=prefix(ws,m,np.full(n,st),np.arange(n),fn)[st]
        fallback=0
        for i in range(n):
            for j,(g,k,size,position,width) in enumerate(params[2:],2):
                allowed,fb=ranks(flags[i,j-2],low[i,j],mask[i,j],width,size)
                assert np.array_equal(allowed,[truth[i,j-2]]),(st,i,j,allowed,truth[i,j-2])
                fallback+=fb
        statistics[str(st)]=dict(complete_inputs=n,exact_stock_subvector_ranks=3*n,rank_zero_fallbacks=fallback)
    record=dict(source_sha256=digest(HERE/'stock5.c'),engine_sha256=digest(HERE/'prefix.c'),
                check_sha256=digest(Path(__file__)),differential=statistics)
    (HERE/'stock-control.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    run()
