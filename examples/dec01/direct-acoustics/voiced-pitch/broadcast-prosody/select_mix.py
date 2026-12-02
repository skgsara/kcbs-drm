"""Choose the stronger spectrum-shaped source solely on the eight Seoul studio controls."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from forecast import AC, FIELD, HERE, ROOT, WORK, checked, read, save, sha
from harmonic import components, render
from voiced import frequencies_from_words
from voiced_score import accuracy, estoi, word_pitch

PIN = "a1e2179c12eb8bcd89492b9a882703aaab16622a1e4170d101e9e6a4aa418b33"
CONFIG = ((2500,.64),(2500,.9),(2500,1.),(4000,.9),(4000,1.))


def main():
    checked(HERE/"harmonic-protocol.md",PIN)
    archive=read(AC/"contextual-speech/waveform-objective/headroom/forecasts.json")["sources"]
    cohort=read(AC/"waveform-speech-objective/level-calibration/fresh-eight.json")
    prior=read(WORK/"voiced-results.json")["studio"]
    decoder=checked(ROOT/"work/evs_gcc_independent/EVS_dec",cohort["decoder_sha256"])
    rows={}
    with TemporaryDirectory(dir=WORK) as tmp:
        for row in cohort["sources"]:
            name=row["source"]
            source=archive[name]["candidate"]
            wave=wavfile.read(checked(ROOT/source["path"],source["sha256"]))[1]
            base=FIELD/"speaker-diversity/holdouts"/name
            ck=checked(base/"speech.192",row["reference_stream_sha256"])
            path=Path(tmp)/(name+".pcm")
            subprocess.run([decoder,"-q","32",ck,path],check=True,capture_output=True)
            stock=np.fromfile(checked(path,row["reference_pcm_s16le_sha256"]),"<i2")
            first,pitch=frequencies_from_words(base/"projected.npz")
            pos=np.flatnonzero(np.isfinite(pitch))
            reference=word_pitch(stock,pos)
            metrics={"baseline":dict(estoi=prior[name]["estoi"]["baseline"],pitch=prior[name]["pitch"]["baseline"])}
            for upper in (2500,4000):
                pair=components(wave,pitch,first,upper)
                for top,power in CONFIG:
                    if top==upper:
                        y,levels=render(wave,pair,power)
                        measure=accuracy({"x":word_pitch(y,pos)},reference)["x"]
                        metrics[f"{upper}/{power:g}"]=dict(estoi=estoi(stock,y),pitch=measure,**levels)
            rows[name]=metrics
            print(name,flush=True)
    summary={}
    for upper,power in CONFIG:
        key=f"{upper}/{power:g}"
        change=[q[key]["estoi"]-q["baseline"]["estoi"] for q in rows.values()]
        summary[key]=dict(paired_median=float(np.median(change)),improved=int(np.sum(np.array(change)>0)),
                          hits_added=sum(q[key]["pitch"]["hits"]-q["baseline"]["pitch"]["hits"] for q in rows.values()))
    choices=[]
    for upper,power in CONFIG[1:]:
        s=summary[f"{upper}/{power:g}"]
        if s["paired_median"]>=0 and s["improved"]>=4:
            choices.append((s["hits_added"],s["paired_median"],-upper,-power))
    best=max(choices) if choices else None
    select=None if best is None else dict(upper=-best[2],power=-best[3])
    save(WORK/"mix-selection.json",dict(protocol=PIN,selector=sha(Path(__file__)),renderer=sha(HERE/"harmonic.py"),
         training=rows,summary=summary,selection=select))
    print(select,summary,flush=True)


if __name__=="__main__":
    main()
