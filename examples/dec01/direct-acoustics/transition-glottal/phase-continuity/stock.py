"""Change only an authored transition's unseen first-lag bits and compare stock excitation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import numpy as np
from scipy.signal import butter, sosfiltfilt

from inventory import FIELD, HERE, EST, ROOT, checked, read, save, sha

WORK=FIELD/"glottal-phase-continuity"
DEC=ROOT/"work/evs_gcc_independent/EVS_dec"
TYPE=np.dtype([("frame","<i4"),("sub","<i4"),("core","<i4"),("lag","<i4"),("frac","<i4"),("exc","<f4",(64,))])
FILTER=butter(4,[100,3400],btype="bandpass",fs=32000,output="sos")

def run(folder,tag,original,frames):
    dest=folder/str(tag);dest.mkdir()
    stream=original.copy()
    bits=2+np.arange(58,64)
    stream[np.ix_(frames,bits)]=0x7f
    if tag:stream[frames,2+63]=0x81
    assert np.all(np.isin(stream[:,2:],[0x7f,0x81]))
    same=(stream[:,2:]!=original[:,2:])
    assert not same[:,np.arange(264)//8%3!=1].any()
    assert not same[np.setdiff1d(np.arange(3000),frames)].any()
    path=dest/"stream.192";stream.tofile(path)
    targets=np.zeros(3000,np.uint8);targets[frames]=1;targets.tofile(dest/"targets.bin")
    for binary,file in ((WORK/"observer","observed.pcm"),(DEC,"stock.pcm")):
        subprocess.run([binary,"-q","32",path,dest/file],check=True,cwd=dest,capture_output=True)
    assert sha(dest/"stock.pcm")==sha(dest/"observed.pcm")
    lag=np.fromfile(dest/"lag.bin","<i4").reshape(-1,3)
    np.testing.assert_array_equal(lag[:,0],frames)
    assert np.all(lag[:,1]+lag[:,2]/4==(33.5 if tag else 64))
    trace=np.fromfile(dest/"adaptive.bin",TYPE).reshape(-1,4)
    np.testing.assert_array_equal(trace["frame"],np.broadcast_to((frames+1)[:,None],(len(frames),4)))
    np.testing.assert_array_equal(trace["sub"],np.broadcast_to(np.arange(4)*64,(len(frames),4)))
    assert np.all(trace["core"]==256)
    pcm=np.fromfile(dest/"stock.pcm","<i2")
    assert len(pcm)==3000*640
    return trace,pcm,dict(input=sha(path),stock_and_observer=sha(dest/"stock.pcm"),adaptive=sha(dest/"adaptive.bin"),
                          actual_changed_bits=int(same.sum()))

def main():
    coverage=read(HERE/"coverage.json")["sources"]
    studio=read(EST/"studio.json")["sources"]
    rows={}
    for name,rec in studio.items():
        folder=FIELD/"speaker-diversity/holdouts"/name
        spec=read(checked(ROOT/rec["source_manifest"]["path"],rec["source_manifest"]["sha256"]))
        raw=np.fromfile(checked(folder/"speech.192",spec["files"]["speech.192"]),"<u2").reshape(3000,266)
        assert np.all(raw[:,0]==0x6b21) and np.all(raw[:,1]==264)
        words=np.packbits(raw[:,2:]==0x81,axis=1)
        events=coverage[name]["events"]
        frames=np.array([e["onset"] for e in events],int)
        assert np.all((words[frames,0]&0xfe)==0x62) and not np.isin(frames+1,frames).any()
        with TemporaryDirectory(dir=WORK) as d:
            a,x,first=run(Path(d),0,raw,frames)
            b,y,second=run(Path(d),1,raw,frames)
            # The earliest eligible example has completely identical decoder history.
            assert np.array_equal(x[:max(0,frames[0]*640-74)],y[:max(0,frames[0]*640-74)])
            same_pitch=((a["lag"]==b["lag"])&(a["frac"]==b["frac"])).all(1)
            p=(a["lag"]+a["frac"]/4).repeat(64,axis=1)
            phase=2*np.pi*np.cumsum(1/p,axis=1)
            basis=np.hanning(256)*np.exp(-1j*phase)
            exa=a["exc"].reshape(-1,256);exb=b["exc"].reshape(-1,256)
            za=(basis*exa).sum(1);zb=(basis*exb).sum(1)
            valid=same_pitch&(abs(za)>1e-8)&(abs(zb)>1e-8)
            angle=np.abs(np.angle(za*np.conj(zb)))*180/np.pi
            band=sosfiltfilt(FILTER,x.astype(float)-y.astype(float)).reshape(-1,640)[frames+1]
            pcm_diff=x.reshape(-1,640)[frames+1]!=y.reshape(-1,640)[frames+1]
            diff=(exa!=exb)
            data=dict(common_earliest_word=int(frames[0]),common_earliest_pcm_differences=int(pcm_diff[0].sum()),
                      common_earliest_excitation_differences=int(diff[0].sum()),
                      common_earliest_equal_successor_lags=bool(same_pitch[0]),
                      common_earliest_angle_deg=float(angle[0]) if valid[0] else None,
                      equal_successor_lags=int(same_pitch.sum()),different_signed_excitation_words=int(diff.any(1).sum()),
                      changed_excitation_samples=int(diff.sum()),different_signed_pcm_words=int(pcm_diff.any(1).sum()),
                      measurable_band_difference_words=int(np.sum(np.sqrt((band**2).mean(1))>1)),
                      valid_phase=int(valid.sum()),phase_greater_45deg=int(np.sum(valid&(angle>45))),
                      phase_change_degrees=angle[valid].tolist())
        rows[name]=dict(words=len(frames),source=spec["files"]["speech.192"],zero_index=first,one_index=second,**data)
    save(HERE/"stock.json",dict(code=sha(Path(__file__)),coverage=sha(HERE/"coverage.json"),build=read(WORK/"build.json"),
         decoder=sha(DEC),index_zero_lag=64.,index_one_lag=33.5,sources=rows))
if __name__=="__main__":
    main()
