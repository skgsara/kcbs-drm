"""Check whole-feature invariance when unavailable receiver octets are replaced."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import numpy as np
from fit import CORPUS,HERE,inputs,selector,sha,tables

def main():
    out={}
    rng=np.random.default_rng(68023)
    with TemporaryDirectory() as tmp:
        books=tables(Path(tmp))
        for folder in sorted((CORPUS/'holdouts').glob('s[0-9][0-9]')):
            with np.load(folder/'projected.npz') as z:
                words,mask=[z[key][:120] for key in ('words','observed')]
            alternative=np.where(mask,words,rng.integers(0,256,words.shape,dtype='u1'))
            index=np.arange(len(words))
            old=inputs(words,mask,index,books,True)
            new=inputs(alternative,mask,index,books,True)
            for k in old:np.testing.assert_equal(old[k],new[k])
            np.testing.assert_equal(selector(words,mask,old['layout'],books),
                                    selector(alternative,mask,new['layout'],books))
            out[folder.name]=dict(words=len(words),unavailable_octets=int((~mask).sum()),
                                  replaced_values=int((alternative!=words).sum()))
    (HERE/'invariance.json').write_text(json.dumps(dict(code_sha256=sha(Path(__file__)),cases=out),indent=2)+'\n')

if __name__=='__main__':main()
