"""Check two independent KCBS-2 archive strips after identical stock analysis/synthesis."""
import numpy as np

from analysis import HERE,WORK,BASE,features,reference,digest,read,save,Scorer
from second_service import CLOCKS,LENGTH,outcome,pcm_source
from transfer import stock_control

PROTOCOL="28d61cd9289ff84403092b29cf6fcc25aa86f311726966461acdca98855f787c"


def main():
    if digest(HERE/"second-model-domain.md")!=PROTOCOL:
        raise ValueError("unexpected registration")
    a,info=pcm_source("19",False)
    a_receipt=stock_control(a,WORK/"second-domain-source")
    b_receipt=read(HERE/"second-controls.json")["receiver_transfer"]
    data=[]
    for r in (a_receipt,b_receipt):
        p=WORK/r["file"]
        if digest(p)!=r["renderer_music_sha256"]:
            raise ValueError("archived calibration waveform changed")
        data.append(features(reference(p)))
    templates=[data[0][0][k*50:k*50+LENGTH] for k in CLOCKS]
    control=outcome(Scorer(*data[1],LENGTH),templates,False)
    ok=all(t["above_own_q99"] for t in control["common_clock_strips"]) and control["joint_above_q99"] and control["known_anchor_within_1_second"]
    result=dict(protocol_sha256=PROTOCOL,input19=info,control_waveforms=[a_receipt,b_receipt],control=control,
                control_pass=ok,radio_searched=False,cross_date_pass=False)
    if ok:
        frozen=read(WORK/"frozen.json")
        if digest(WORK/"frozen.npz")!=frozen["frozen_sha256"]:
            raise ValueError("radio changed")
        with np.load(WORK/"frozen.npz",allow_pickle=False) as z:
            if int(z["native_origin"])!=BASE:
                raise ValueError("radio origin changed")
            radio=outcome(Scorer(z["features"],z["valid"],LENGTH),templates,True)
        gate=all(i["above_own_q99"] for i in radio["common_clock_strips"]) and all(radio["each_beats_both_earlier_maxima"]) and radio["max_null_exceedances"]==0
        result.update(radio_searched=True,radio=radio,cross_date_pass=gate,features_sha256=frozen["frozen_sha256"])
    save(HERE/"second-model-domain.json",result)


if __name__=="__main__":
    main()
