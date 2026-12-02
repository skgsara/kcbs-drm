"""Assemble the 14 November 27 groups whose 43 mask bytes are all measured, with their trailers.

    python examples/dec02/keystream-recheck/fullkeys.py OUT.npz
"""
import numpy as np, json, binascii
def crc(b): return binascii.crc_hqx(bytes(b),0xffff)^0xffff
z=np.load('examples/nov27/receiver/packets.npz')
P=z['packets']; ok=z['packet_ok']; ticks=z['ticks']
dus=[]
for i in range(len(P)):
    du=P[i].reshape(-1)
    good=ok[i].all() and crc(du[:714])==int.from_bytes(bytes(du[714:716]),'big')
    dus.append((ticks[i], du, good))
groups={}
for i in range(len(dus)-2):
    a,b,c=dus[i],dus[i+1],dus[i+2]
    if all(x[2] for x in (a,b,c)) and [x[1][1]>>4 for x in (a,b,c)]==[0,1,2]:
        cnt=int.from_bytes(bytes(a[1][664:668]),'big')
        groups[cnt]=np.stack([a[1],b[1],c[1]])
print('complete groups', sorted(groups))
zk=np.load('examples/nov27/receiver/keys.npz')
K={int(c):(k,s) for c,k,s in zip(zk['counters'],zk['ks'],zk['crc_supported'])}
d=json.load(open('dumps/nov27-measured-masks.json'))['groups']
rows=[]
for c,v in sorted(d.items()):
    c=int(c); m=v['masks']
    if not all(r in m for r in '234'): continue
    if '1' in m: r0=bytes.fromhex(m['1'])
    elif c in K and K[c][1].all(): r0=bytes(K[c][0][:11]); assert bytes(K[c][0][11:16])==bytes.fromhex(m['2'])[:5]
    else: continue
    full=r0+bytes.fromhex(m['2'])+bytes.fromhex(m['3'])+bytes.fromhex(m['4'])[:10]
    assert len(full)==43
    g=groups.get(c)
    tr=np.concatenate([g[0,668:698],g[1,665:698],g[2,664:697]]) if g is not None else None
    rows.append((c,full,tr))
    print(c, full.hex(), 'trailer' if tr is not None else '-')
import sys
np.savez(sys.argv[1],
 counter=np.array([r[0] for r in rows]), ks=np.array([list(r[1]) for r in rows],np.uint8),
 trailer=np.array([r[2] if r[2] is not None else np.zeros(96,np.uint8) for r in rows],np.uint8),
 has=np.array([r[2] is not None for r in rows]))
