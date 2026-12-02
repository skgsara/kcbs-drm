"""Key-chaining screen: is a group trailer ciphertext under the 16 known key bytes of a nearby group?

    python examples/dec02/keystream-recheck/chain.py CORPUS.npz   (examples/nov30/key-sweep/corpus.py)

For 1,200 sampled trailers, AES-128 ECB encrypt/decrypt of all 81 windows, AES-CBC, SM4 ECB and a
repeating-key XOR under ks[0..15] of groups c-3..c+3; a hit is any 6-byte window of ks[0..15] of
groups c-3..c+3.
"""
import numpy as np, sys
from Crypto.Cipher import AES
from gmssl.sm4 import CryptSM4, SM4_DECRYPT, SM4_ENCRYPT
z=np.load(sys.argv[1])
C=z['counter'].astype(np.int64); KS=z['ks']; T=z['trailer']; has=z['has_trailer']
idx={int(c):i for i,c in enumerate(C)}
W=6
hits=0; tested=0
rng=range(-3,4)
use=[i for i in range(len(C)) if has[i]]
import random; random.seed(1)
sample=use if len(use)<1200 else random.sample(use,1200)
for i in sample:
    c=int(C[i]); tr=bytes(T[i])
    tw=set()
    for e in rng:
        j=idx.get(c+e)
        if j is not None:
            k=bytes(KS[j]); tw|={k[a:a+W] for a in range(16-W+1)}
    if not tw: continue
    for d in rng:
        j=idx.get(c+d)
        if j is None: continue
        k=bytes(KS[j])
        outs=[]
        a=AES.new(k,AES.MODE_ECB)
        for o in range(0,81):
            blk=tr[o:o+16]; outs.append(a.decrypt(blk)); outs.append(a.encrypt(blk))
        outs.append(AES.new(k,AES.MODE_CBC,iv=bytes(16)).decrypt(tr))
        s=CryptSM4(); s.set_key(k,SM4_DECRYPT)
        for o in range(0,81,1):
            outs.append(bytes(s.crypt_ecb(tr[o:o+16]))[:16])
        x=bytes(a^b for a,b in zip(tr, (k*6)))
        outs.append(x)
        for ob in outs:
            tested+=1
            if {ob[a:a+W] for a in range(len(ob)-W+1)} & tw:
                hits+=1; print('hit',c,d,ob.hex())
print('tested',tested,'hits',hits)
