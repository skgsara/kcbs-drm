"""Compare the unchanged IQ query to the already registered station and performance references."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from register import ERASURE,HERE,digest,read,save

spec=spec_from_file_location("duet_matched_quality",HERE.parent/"measure.py")
duet=module_from_spec(spec)
spec.loader.exec_module(duet)
stock, ref = duet.stock, duet.ref


def frame_dist(a,b):
    return duet.distances(a,ref.levels(b))


def main(path):
    clock=read(HERE/"registration.json")
    assert clock["confirmed"] and clock["protocol"]==digest((HERE/"protocol.md").read_bytes())
    daily_master=np.fromfile(path,"<i2")
    assert digest(daily_master.tobytes())==clock["station_master_pcm_sha256"]
    prior=read(HERE.parent/"results.json")
    audio,rate=sf.read(HERE.parent/prior["listening_file"]["file"],dtype="int16")
    assert rate==32000 and ref.raw(audio)==prior["signed_query"]["pcm_sha256"]
    sealed=read(duet.PHASE/"catalogue/queries.json")
    npz=duet.catalogue.SCRATCH/"catalogue/queries.npz"
    ref.checked(npz,sealed["arrays"])
    with np.load(npz,allow_pickle=False) as z:
        received=~z["gap-nov19-duet"]
    assert ref.raw(~received)==prior["signed_query"]["gap_mask_sha256"]
    studio,_,_,_,_=stock.originals("duet")
    start=prior["stock"]["first_sample"]
    sl=slice(start,start+audio.size)
    shift=slice(start+5*rate,start+audio.size+5*rate)
    sources={}
    for key,master in (("studio",studio),("station",daily_master)):
        with TemporaryDirectory() as scratch:
            frames=stock.bits_from(master,Path(scratch))
            g192=ref.checked(Path(scratch)/"stock.192")
        good=stock.decode(b"".join(frames),len(frames))
        if key=="studio":
            assert g192==prior["stock"]["g192_sha256"] and ref.raw(good)==prior["stock"]["pcm_sha256"]
        curves=[]
        for draw in range(8):
            dropped=np.random.default_rng([2026120301,2,draw]).random(len(frames))<.25
            dropped[:10]=False
            bad=stock.decode(b"".join(stock.LOST if lost else frame for frame,lost in zip(frames,dropped,strict=True)),len(frames))
            curves.append(frame_dist(bad[sl],good[sl]))
        sources[key]=dict(master=master,decoded=good,good_sha=ref.raw(good),g192=g192,curves=np.asarray(curves),
                          estimate=frame_dist(audio,good[sl]),shifted=frame_dist(audio,good[shift]))
    studio,station=sources["studio"],sources["station"]
    active=ref.active(studio["decoded"][sl])
    selected=received & active
    metrics={}
    for label,m in (("all_active",active),("active_received",selected)):
        results=dict(words=int(m.sum()),
            studio_to_station_master_db=float(frame_dist(studio["master"][sl],station["master"][sl])[m].mean()),
            shifted_master_db=float(frame_dist(studio["master"][sl],station["master"][shift])[m].mean()),
            studio_to_station_decoded_db=float(frame_dist(studio["decoded"][sl],station["decoded"][sl])[m].mean()),
            shifted_decode_db=float(frame_dist(studio["decoded"][sl],station["decoded"][shift])[m].mean()))
        for key,source in sources.items():
            result=duet.score_panel(m,source["estimate"],source["shifted"],source["curves"])
            results[key]=result
        expected=prior["panels"][label]
        assert all(abs(results["studio"][k]-expected[k])<1e-5 for k in ("iq_db","stock_25_db","shifted_db"))
        np.testing.assert_allclose(results["studio"]["draw_db"],expected["draw_db"],rtol=0,atol=1e-5)
        results["change_in_shortfall_db"]=results["station"]["gap_to_target_db"]-results["studio"]["gap_to_target_db"]
        metrics[label]=results
    windows=[]
    for i,row in enumerate(prior["windows"]):
        ix=slice(i*100,(i+1)*100)
        m=selected[ix]
        result=duet.score_panel(m,station["estimate"][ix],station["shifted"][ix],station["curves"][:,ix])
        windows.append(dict(start=row["start_s"],end=row["end_s"],words=int(m.sum()),qualified=row["qualified"],
                            master_meets_target=row["meets_target"],**result))
    result=dict(protocol=clock["protocol"],scorer=digest(Path(__file__).read_bytes()),registration=digest((HERE/"registration.json").read_bytes()),
                prior=digest((HERE.parent/"results.json").read_bytes()),signed_query=prior["signed_query"],
                stock_hashes={k:dict(g192=v["g192"],decoded=v["good_sha"]) for k,v in sources.items()},
                station_active_on_studio_mask=int(ref.active(station["decoded"][sl])[selected].sum()),
                panels=metrics,windows=windows)
    save(HERE/"results.json",result)


if __name__=="__main__":
    main(Path(sys.argv[1]))
