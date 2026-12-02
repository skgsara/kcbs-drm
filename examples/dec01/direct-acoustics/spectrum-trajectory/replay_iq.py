"""Reproduce the research estimates on the continuous November 28 reception from IQ alone."""
import argparse
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from fit import MODEL,ROOT,WORK,v
# The packaged speech carrier imports its own legacy module named "predict".
from importlib.util import module_from_spec, spec_from_file_location
spec = spec_from_file_location('spectrum_trajectory_predictor',Path(__file__).with_name('predict.py'))
predictor = module_from_spec(spec)
spec.loader.exec_module(predictor)
program, selfcheck = predictor.program, predictor.selfcheck
sys.path.insert(0,str(ROOT/'scripts'))
from receive_drm_iq import assemble,kcbs_identity,native_pass,offline_dream,save_packet_projection


def replay(iq,out,dream):
    # Only the IQ and static receiver/model files are required here. The
    # validation study separately compares these results with its forecast.
    executable=offline_dream(dream)
    out.mkdir(parents=True,exist_ok=False)
    native=out/'native'
    native.mkdir()
    _,demod=native_pass(iq,native,executable,'wiener',1)
    if not kcbs_identity(demod['services']):
        raise ValueError('the KCBS radio service was not received')
    demod.update(assemble([native/'rf/msc.bin'],native))
    projection=native/'transport/direct-slots.npz'
    save_packet_projection(native/'transport/packets.npz',projection)
    fit=v.read(WORK/'fit.json')
    with np.load(v.checked(MODEL,fit['weights_sha256']),allow_pickle=False) as z:
        model={k:z[k] for k in z.files}
    error=selfcheck()
    # Keep output references meaningful when the destination is outside the project.
    if not out.is_relative_to(ROOT):
        predictor.ROOT = out
    result=program(projection,out/'estimates',model,v.engine())
    v.write(out/'report.json',dict(iq_sha256=v.digest(iq),dream_sha256=v.digest(executable),model_sha256=fit['weights_sha256'],
                 solver_max_error=error,reception=demod,estimates=result))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--dream',type=Path,default=ROOT/'work/dream-clear-control/dream')
    a=p.parse_args()
    with threadpool_limits(limits=1):
        replay(a.iq.resolve(),a.output.resolve(),a.dream)
