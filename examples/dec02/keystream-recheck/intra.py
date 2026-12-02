"""Intra-group derivation screen: can ks[16..42] be computed from ks[0..15], the counter or the trailer?

    python examples/dec02/keystream-recheck/intra.py FULLKEYS.npz

AES/SM4 encrypt and decrypt of counter, constant, key and trailer blocks under ks[0..15], trailer
windows and counter-derived keys; AES ECB/CBC/CTR/OFB/CFB and RC4 streams; ten hashes, SM3 and HMAC
of the same material. A hit is any 6-byte window shared with ks[16..42] (or its reverse).
"""
import numpy as np, hashlib, hmac, struct, itertools
from Crypto.Cipher import AES, DES3, Blowfish, CAST, ARC4, ChaCha20, Salsa20
from gmssl.sm4 import CryptSM4, SM4_ENCRYPT, SM4_DECRYPT
z=np.load(__import__('sys').argv[1])
C=z['counter']; KS=z['ks']; T=z['trailer']
W=6
hits=[]
def windows(b,w=W): return {bytes(b[i:i+w]) for i in range(len(b)-w+1)}
def sm4(key,data,enc):
    s=CryptSM4(); s.set_key(bytes(key), SM4_ENCRYPT if enc else SM4_DECRYPT)
    return bytes(s.crypt_ecb(bytes(data)))[:len(data)]  # gmssl pads
total=0
for g in range(len(C)):
    c=int(C[g]); ks=bytes(KS[g]); K0=ks[:16]; H=ks[16:]; tr=bytes(T[g])
    target=windows(H)
    # also target: neighbor-insensitive; and reversed H
    targetr=windows(H[::-1])
    cands=[]  # (label, bytes)
    cenc=[]
    for fmt in ['>I','<I','>Q','<Q']:
        cb=struct.pack(fmt,c)
        cenc.append(('c'+fmt,cb))
    blocks=[('zero',bytes(16)),('ff',b'\xff'*16),('K0',K0),('K0r',K0[::-1])]
    for lab,cb in cenc:
        blocks.append((lab+'_pre',cb.ljust(16,b'\0')));blocks.append((lab+'_post',cb.rjust(16,b'\0')))
        for i in (1,2,3):
            ci=struct.pack(lab[1:],c*0+ (c<<0)) # placeholder
    for i in range(1,4):
        for fmt in ['>I','<I']:
            blocks.append((f'ctr{i}{fmt}post', (struct.pack(fmt,c)+struct.pack(fmt,i)).rjust(16,b'\0')))
            blocks.append((f'ctr{i}{fmt}pre', (struct.pack(fmt,c)+struct.pack(fmt,i)).ljust(16,b'\0')))
            blocks.append((f'blk{i}{fmt}', struct.pack(fmt,i).rjust(16,b'\0')))
            blocks.append((f'K0xor{i}', bytes(a^b for a,b in zip(K0, struct.pack('>I',i).rjust(16,b'\0')))))
            blocks.append((f'K0inc{i}', ((int.from_bytes(K0,'big')+i)%(1<<128)).to_bytes(16,'big')))
    for o in range(0,81):
        blocks.append((f'T{o}',tr[o:o+16]))
    keys=[('K0',K0),('K0r',K0[::-1])]+[(f'T{o}',tr[o:o+16]) for o in range(0,81,1)]
    keys+=[(lab+'_k',b[:16]) for lab,b in blocks if lab.startswith('c') or lab.startswith('ctr')]
    for kl,k in keys:
        a=AES.new(k,AES.MODE_ECB)
        for bl,b in blocks:
            cands.append((f'AESe[{kl}]({bl})',a.encrypt(b)))
            cands.append((f'AESd[{kl}]({bl})',a.decrypt(b)))
            try:
                cands.append((f'SM4e[{kl}]({bl})',sm4(k,b,True)))
                cands.append((f'SM4d[{kl}]({bl})',sm4(k,b,False)))
            except Exception as e: pass
        # decrypt whole trailer under key, ECB/CBC/CTR variants
        cands.append((f'AESecb_d[{kl}](T)',a.decrypt(tr)))
        cands.append((f'AEScbc0_d[{kl}](T)',AES.new(k,AES.MODE_CBC,iv=bytes(16)).decrypt(tr)))
        for nl,nb in [('zero',bytes(16))]+[(lab,b) for lab,b in blocks if lab.startswith('c')]:
            cands.append((f'AESctr[{kl}]iv{nl}', AES.new(k,AES.MODE_CTR,initial_value=nb,nonce=b'').encrypt(bytes(96))))
            cands.append((f'AESctrT[{kl}]iv{nl}', AES.new(k,AES.MODE_CTR,initial_value=nb,nonce=b'').encrypt(tr)))
            cands.append((f'AESofb[{kl}]iv{nl}', AES.new(k,AES.MODE_OFB,iv=nb).encrypt(bytes(64))))
            cands.append((f'AEScfbT[{kl}]iv{nl}', AES.new(k,AES.MODE_CFB,iv=nb,segment_size=128).decrypt(tr)))
        cands.append((f'RC4[{kl}]',ARC4.new(k).encrypt(bytes(1100))))
    # hashes
    mats=[('K0',K0),('T',tr),('K0T',K0+tr),('TK0',tr+K0)]+[(f'K0{l}',K0+b) for l,b in cenc]+[(f'{l}K0',b+K0) for l,b in cenc]+[(f'T{l}',tr+b) for l,b in cenc]+[(f'{l}T',b+tr) for l,b in cenc]
    for ml,m in mats:
        for hn in ['md5','sha1','sha256','sha512','sha3_256','sha3_512','blake2b','blake2s','sha224','sha384']:
            cands.append((f'{hn}({ml})',hashlib.new(hn,m).digest()))
        try: cands.append((f'sm3({ml})', bytes.fromhex(__import__('gmssl').sm3.sm3_hash(list(m)))))
        except Exception: pass
    for kl,k in [('K0',K0),('T',tr)]:
        for ml,m in cenc+[('T',tr),('K0',K0)]:
            for hn in ['md5','sha1','sha256']:
                cands.append((f'hmac_{hn}[{kl}]({ml})',hmac.new(k,m,hn).digest()))
    # XOR relations K0 with trailer
    for o in range(0,81):
        cands.append((f'K0^T{o}', bytes(a^b for a,b in zip(K0,tr[o:o+16]))))
    for lab,b in cands:
        total+=1
        bw=windows(b)
        if bw & target or bw & targetr:
            hits.append((c,lab,b.hex()))
print('candidates tested', total, 'hits', len(hits))
for h in hits[:50]: print(h)
# XOR constancy: H ^ T[o:o+27] constant across groups?
for o in range(0,70):
    X=np.array([[KS[g][16+i]^T[g][o+i] for i in range(27)] for g in range(len(C))])
    const=(X==X[0]).all(0).sum()
    if const>2: print('xor-const offset',o,const)
# hidden byte equality with any trailer byte at same position across groups
for i in range(27):
    for j in range(96):
        eq=sum(KS[g][16+i]==T[g][j] for g in range(len(C)))
        if eq>=4: print('eq hidden',i,'trailer',j,eq)
