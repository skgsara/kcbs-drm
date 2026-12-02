"""Receipt masking, order, interval monotonicity and timeline reset regressions."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from bounds import project, public_tables
from observe import KNOWN, globals_for


def main():
    rng=np.random.default_rng(5234002)
    with TemporaryDirectory() as tmp:
        tables=public_tables(Path(tmp))
    w=rng.integers(0,256,(12,33),dtype=np.uint8)
    w[:,0]=0xfc+np.arange(len(w))%4
    mask=np.broadcast_to(KNOWN,w.shape).copy()
    coords=np.arange(len(w))
    idx,initial,endpoint,valid=project(w,mask,coords,tables)
    with_filler=w.copy()
    with_filler[:,~KNOWN]^=255
    _,other,_,_=project(with_filler,np.ones_like(mask),coords,tables)
    np.testing.assert_array_equal(other,initial)
    narrower_mask=mask.copy();narrower_mask[::2,3]=False
    _,wider,_,_=project(w,narrower_mask,coords,tables)
    assert (wider[:,0]<=initial[:,0]).all() and (wider[:,1]>=initial[:,1]).all()
    just_mode=np.zeros_like(mask);just_mode[:,0]=True
    _,unrestricted,_,_=project(w,just_mode,coords,tables)
    expected,_=globals_for(tables)
    np.testing.assert_array_equal(unrestricted,np.broadcast_to(expected,unrestricted.shape))
    sparse=coords.copy();sparse[5:]+=1
    assert not np.isfinite(project(w,mask,sparse,tables)[2][5]).any()
    missing=mask.copy();missing[4,0]=False
    assert 4 not in project(w,missing,coords,tables)[0]
    # For known bits in reserved octets, neither claim nor shape passes through.
    assert not np.isfinite(endpoint[0]).any()
    assert np.array_equal(idx,coords) and valid.dtype==bool
    print("Direct masks, original octet limits, monotonicity, layout hull and gap controls passed.")


if __name__=="__main__":
    main()
