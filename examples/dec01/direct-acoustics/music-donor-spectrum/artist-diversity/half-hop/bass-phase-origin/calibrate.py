"""Interpolate the signed music errors on their previously frozen erasure curves."""
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent


def run():
    parent=HERE.parent/'erasure.json'
    scores=HERE/'results.json'
    curves=json.loads(parent.read_bytes())['panels']
    errors=json.loads(scores.read_bytes())['panels']
    cases={}
    for name,reference in [('historical','historical-3205'),('duet_stock_received','duet'),
               ('solo_stock_received','solo-primary-received'),('solo_stock_all','solo-primary-all')]:
        curve=curves[reference]
        rates,means=curve['rates'],curve['calibration_db']
        assert np.all(np.diff(means)>0) and np.all(np.diff(rates)>0)
        arms={}
        for arm,value in errors[name].items():
            assert means[0]<=value<=means[-1]
            arms[arm]=dict(distance_db=value,equivalent_erasure_percent=float(np.interp(value,means,rates)))
        assert abs(arms['current']['equivalent_erasure_percent']-curve['arms']['corrected']['equivalent_percent'])<.0001
        cases[name]=dict(calibration=reference,threshold_25_db=curve['threshold_25_db'],arms=arms)
    result=dict(frozen_curves_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),
        observed_scores_sha256=hashlib.sha256(scores.read_bytes()).hexdigest(),panels=cases)
    (HERE/'erasure.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run()
