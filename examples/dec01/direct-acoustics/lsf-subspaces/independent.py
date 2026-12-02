"""Count masked populations below public lattice division boundaries, then use QR."""
from pathlib import Path
import hashlib,json
import numpy as np
from scipy.linalg import qr
W=Path('work/dec02-spectrum/lsf-subspaces')
E=Path('examples/dec01/direct-acoustics/lsf-subspaces')
D=Path('work/dec02-pitch/6140-diversity/diversity/transport/direct-slots.npz')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def comparecounts(N, fixed):
    below=np.zeros(len(N),dtype='i8')
    equal=N < (1<<30)
    free=sum(not present for present,bit in fixed)
    below[~equal]=1<<free
    for j in range(29,-1,-1):
        present,bit=fixed[j]
        free-=not present
        b=((N>>j)&1)!=0
        if not present or bit==0:
            below += (equal&b).astype('i8')*(1<<free)
        if present: equal &= (b==bit)
    return below
with (W/'public.bin').open('rb') as f:
    for code in range(2):
        m=np.fromfile(f,dtype='<u4',count=9)
        assert m[0]==code
        b=np.fromfile(f,dtype='<f4',count=16)
        st=np.fromfile(f,dtype='<f4',count=16*int(m[5])).reshape(-1,16)
        q=np.fromfile(f,dtype='<f4',count=8*int(m[7])).reshape(-1,8).astype(float)
assert m[6]==30 and m[8]==20897 and len(st)==1 and np.max(abs(st))==0
with np.load(D) as a:
    coords=(a['ticks'][:,None]*20+np.arange(20)).ravel()
    observed=a['direct_octet_mask'].reshape(-1,33); data=a['direct_octets'].reshape(-1,33)
s=np.load(E/'6140.npz')
assert set(s['mode_octet'])<=set([0x68,0x69])
worst=np.zeros(3); sample=None
for ix,coord in enumerate(s['native_word']):
    idx=np.flatnonzero(coords==coord).item(); assert data[idx,0] in (0x68,0x69)
    fixed=[None]*30
    for offset in range(30):
        stream=7+offset; physical=offset//15*15+14-offset%15
        b,bit=divmod(stream,8); allowed=bool(observed[idx,b])
        fixed[physical]=(allowed,((int(data[idx,b])>>(7-bit))&1) if allowed else 0)
    limits=np.minimum(1<<30,20897*np.arange(len(q)+1,dtype='i8'))
    populations=np.diff(comparecounts(limits,fixed))
    rows=q[populations>0]
    if populations.sum() < 1<<sum(not v[0] for v in fixed): rows=np.row_stack((rows,np.zeros(8)))
    assert len(rows)==s['compatible_low_vectors'][ix]
    # Column-pivoted QR of differences, independent of the original SVD basis.
    Q,R,_=qr((rows-rows[0]).T,mode='economic',pivoting=True)
    rank=np.count_nonzero(abs(np.diag(R))>1e-6); assert rank==s['affine_rank'][ix]
    Q=Q[:,:rank]; P=np.eye(8)-Q@Q.T; p=rows[0]@P
    worst=np.maximum(worst,[np.max(abs(P-s['orthogonal_projector'][ix])),np.max(abs(p-s['signed_residual_hz'][ix])),np.max(abs(rows@P-p))])
    if coord==2627425851: sample=dict(native_word=int(coord),public_quotients=len(rows),
                   p_hz=p.tolist(),rank=int(rank),symmetry_max=float(abs(P-P.T).max()),
                   idempotence_max=float(abs(P@P-P).max()))
assert sample['public_quotients']==50 and max(worst)<1e-7
r=dict(projection_sha256=sha(D),sparse_sha256=sha(E/'6140.npz'),public_books_sha256=sha(W/'public.bin'),rows=len(s['native_word']),
     maximum_absolute_error=dict(projector=float(worst[0]),projected_residual_hz=float(worst[1]),range_constraint_hz=float(worst[2])),example=sample,
     method='Bounded bit-count DP over public quotient boundaries and column-pivoted QR. Never materializes any missing bit assignment.')
(W/'audit/result.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r))
