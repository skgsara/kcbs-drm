"""Describe the acoustic content of the independently selected reference passage."""
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import soundfile as sf

from recognize import FIELD, HERE, STORE, save, sha
from reference import CALIBRATION, check_seal

DEPS=FIELD/"rank-one-envelope/aircheck/secondary-deps"
sys.path.insert(0,str(DEPS/"py"))
from ai_edge_litert.interpreter import Interpreter

PIN="4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf"


def run():
    sealed=check_seal()
    model=DEPS/"yamnet.tflite"
    assert sha(model)==PIN
    net=Interpreter(model_path=str(model),num_threads=1)
    net.allocate_tensors()
    source,=net.get_input_details()
    dest,=net.get_output_details()
    with ZipFile(model) as archive:
        labels=archive.read("yamnet_label_list.txt").decode().splitlines()
    selected=[name for name in labels if name in ("Speech","Music","Narration, monologue","Conversation","Choir")
              or "singing" in name.lower()]
    width=int(source["shape"][-1])
    assert width==15600 and len(labels)==521
    paths={name:STORE/(name+".wav") for name in ("iq","clean","previous_hour","other_hour","english")}
    paths.update(am=CALIBRATION/"am-57.wav",korean=CALIBRATION/"control-stock.wav")
    results={}
    for group,path in paths.items():
        pcm,rate=sf.read(path,dtype="float32")
        assert rate==16000 and pcm.ndim==1
        frames=[]
        for start in range(0,len(pcm)-width+1,width):
            net.set_tensor(source["index"],pcm[start:start+width].reshape(source["shape"]))
            net.invoke()
            pred=net.get_tensor(dest["index"]).ravel()
            assert len(pred)==521
            index=int(np.argmax(pred))
            frames.append(dict(start_seconds=start/16000,top=labels[index],top_score=float(pred[index]),
                classes={name:float(pred[labels.index(name)]) for name in selected}))
        scores={}
        for name in selected:
            values=[row["classes"][name] for row in frames]
            scores[name]=dict(median=float(np.median(values)),maximum=float(np.max(values)),
                              over_half=int(np.sum(np.array(values)>=.5)))
        results[group]=dict(wav_sha256=sha(path),frames=len(frames),statistics=scores,observations=frames)
    save(HERE/"audio-classification.json",dict(iq_seal=sealed,protocol=sha(HERE/"audio-classification.md"),model_sha256=PIN,
                                               code=sha(Path(__file__)),sources=results))


if __name__=="__main__":
    run()
