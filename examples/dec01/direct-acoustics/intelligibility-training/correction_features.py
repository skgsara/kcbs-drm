"""Build the acoustic correction input from a contiguous sequence of received frames."""
import numpy as np

OFFSETS=np.array([-4,-2,-1,0,1,2,4])


def feature_matrix(base, physical):
    if (len(base)!=len(physical) or base.ndim!=2 or base.shape[1]!=32
            or physical.shape!=(len(base),315) or not np.isfinite(base).all()):
        raise ValueError('incompatible base or direct features')
    indices=np.clip(np.arange(len(base))[:,None]+OFFSETS,0,len(base)-1)
    return np.column_stack([base[indices].reshape(len(base),-1),physical]).astype(np.float32)
