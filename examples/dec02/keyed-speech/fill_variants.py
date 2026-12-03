#!/usr/bin/env python3
"""Policy test: fill hidden roles 2-3 from exact neighbouring words instead of concealing them.

    work/venv311/bin/python examples/dec02/keyed-speech/fill_variants.py
    work/venv311/bin/python examples/dec02/keyed-speech/score_am.py work/nov28/am/6100.wav \
        work/nov28/scores-fillvariants.json fill_r2=work/nov28/fill-r2.wav fill_r23=work/nov28/fill-r23.wav

Starts from the keyed_listen.py output for the November 28 6140 kHz recording (keys.npz and the
receiver transport). Role 0 is exact and role 1 is the 'fill' policy, as in keyed_listen.py. Then:
  r2   role-2 ACELP words: the 11 masked bytes copied from the role-1 word before them;
  r23  as r2, and role-3 ACELP words: the 10 masked bytes copied from the role-0 word after them.
The 21 clear bytes of each word are kept. Result in scores-fillvariants.json: both are worse
than concealment on every panel, secondary and primary, so keyed_listen.py keeps concealing.
"""
import sys, numpy as np
ROOT=__import__('pathlib').Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT/'scripts')); __import__('os').chdir(ROOT)
from keyed_listen import load_transport, words, is_acelp, decode, KEYED
from group_key_audit import write_g192
tr='work/nov28/keyed/rx/transport'
counters,du,present=load_transport(tr)
z=np.load('work/nov28/keyed/keys.npz'); ks=z['ks']; acc=z['accepted']
first,last=int(counters[0]),int(counters[-1])
idx={int(c):i for i,c in enumerate(counters)}
def build(policy):
    n=(last-first+1)*60; F=np.zeros((n,33),np.uint8); keep=np.zeros(n,bool)
    plains={}
    for c in range(first,last+1):
        i=idx.get(c)
        if i is None or not acc[i] or not present[i].all(): continue
        m,p=words(du[i]); pl=p.copy(); k=ks[i]
        pl[0::4][:,KEYED]^=k[:11]; pl[1::4][:,KEYED[:5]]^=k[11:16]
        plains[c]=(m,pl)
    for c,(m,pl) in plains.items():
        base=(c-first)*60
        F[base:base+60,0]=m; F[base:base+60,1:]=pl
        for s in range(60):
            r=s%4; ac=is_acelp(m[s])
            if r==0: keep[base+s]=True
            elif r==1 and ac:
                F[base+s,1:][KEYED[5:]]=pl[s-1][KEYED[5:]]; keep[base+s]=True
            elif r==2 and ac and policy in ('r2','r23'):
                F[base+s,1:][KEYED]=F[base+s-1,1:][KEYED]; keep[base+s]=True
            elif r==3 and ac and policy=='r23':
                # next role-0 frame
                nxt = pl[s+1] if s+1<60 else (plains[c+1][1][0] if c+1 in plains else None)
                if nxt is not None:
                    F[base+s,1:][KEYED[:10]]=nxt[KEYED[:10]]; keep[base+s]=True
    return F,keep
for pol in ['r2','r23']:
    F,keep=build(pol)
    write_g192(f'work/nov28/fill-{pol}.192',F,keep)
    decode(f'work/nov28/fill-{pol}.192',f'work/nov28/fill-{pol}.wav',32,'work/evs_gcc_independent/EVS_dec')
    print(pol,'supplied',keep.sum())
