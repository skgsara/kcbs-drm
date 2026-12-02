"""Check received transition innovation and gained glottal onsets in rejected partial words."""
from pathlib import Path
import argparse
import sys
import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from gaps import digest, read, save, projection
from evs_transition_glottal import transition_glottal
from evs_transition_innovation import transition_innovation


def recover(folder, peer_dir=None):
    sealed = read(folder/'receipt.json')
    artifact = folder/'fields.npz'
    assert digest(artifact) == sealed['fields']
    with np.load(artifact,allow_pickle=False) as z:
        positions, words, mask = z['native_words'], z['direct_octets'], z['direct_columns']
    pulses, known = transition_innovation(words,mask)
    glottal = transition_glottal(words,mask)
    no_mode = mask.copy()
    no_mode[:,0] = False
    assert not transition_innovation(words, no_mode)[1].any()
    assert not len(transition_glottal(words,no_mode)['source_row'])
    changed = np.where(mask,words,words^255)
    for a,b in zip((pulses,known), transition_innovation(changed,mask),strict=True):
        np.testing.assert_array_equal(a,b)
    for key,val in transition_glottal(changed,mask).items():
        np.testing.assert_array_equal(val,glottal[key])
    counts = dict(seal=digest(artifact), transition_words=int((mask[:,0] & ((words[:,0]&252)==96)).sum()),
                  exact_innovation_samples=int(known.sum()), nonzero_innovation=int(np.count_nonzero(pulses)),
                  words_with_nonzero_innovation=int(np.any(pulses!=0,axis=(1,2)).sum()),
                  glottal_words=positions[glottal['source_row']].tolist(),
                  glottal_known_samples=int(glottal['prototype'].size))
    if len(glottal['source_row']) and folder.name.startswith('original'):
        index = int(glottal['source_row'][0])
        artifact_out = HERE/(folder.name+'-glottal.flac')
        preview = np.zeros(51*256,np.int16)
        signed = np.rint(8 * glottal['prototype'][0])
        assert np.abs(signed).max()<32767
        preview[25*256:25*256+64] = signed.astype('i2')
        sf.write(artifact_out,preview,12800,subtype='PCM_16')
        check, sr = sf.read(artifact_out,dtype='int16')
        assert sr==12800
        np.testing.assert_array_equal(check,preview)
        counts['monitor'] = dict(file=artifact_out.name,sha256=digest(artifact_out),
                                 prototype_native_word=int(positions[index]),samples=len(preview),
                                 nonzero_samples=int(np.count_nonzero(preview)))
    if peer_dir is not None:
        report,_,peer_coords,pw,pm = projection(peer_dir)
        assert report['iq_sha256'] != sealed['input']
        i = peer_coords.searchsorted(positions)
        ok=i<len(peer_coords)
        ok[ok]=(peer_coords[i[ok]]==positions[ok]) & (pm[i[ok]].sum(axis=1)==22)
        ix=i[ok]
        q,k = transition_innovation(pw[ix],pm[ix])
        assert not np.any(known[ok]&~k)
        np.testing.assert_array_equal(q[known[ok]],pulses[ok][known[ok]])
        peer_glot=transition_glottal(pw[ix],pm[ix])
        peer_full = {int(peer_coords[ix[row]]):value for row,value in zip(peer_glot['source_row'],peer_glot['prototype'],strict=True)}
        verified = 0
        for row,vector in zip(glottal['source_row'],glottal['prototype'],strict=True):
            if ok[row]:
                np.testing.assert_array_equal(peer_full[int(positions[row])],vector)
                verified+=1
        counts['independent_full_word_checks']=dict(exact_innovation_samples=int(known[ok].sum()),
            nonzero_innovation=int(np.count_nonzero(pulses[ok])),full_glottal_vectors=verified)
    return counts


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--member',type=Path)
    p.add_argument('--edogawa',type=Path)
    args=p.parse_args()
    cases={}
    for name in ['original-3205','original-6140','nov27-120909','edogawa','member']:
        source=HERE.parent/name
        if (source/'receipt.json').exists():
            peer={'member':args.edogawa,'edogawa':args.member}.get(name)
            cases[name]=recover(source,peer)
    save(args.output,dict(protocol=digest(HERE/'protocol.md'),code=digest(Path(__file__)),cases=cases))
