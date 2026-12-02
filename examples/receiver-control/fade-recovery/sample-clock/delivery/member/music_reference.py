"""Compute a complete signed music reference from the independently rebuilt member reception."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from speech_reference import CLOCK, HERE, digest, projection, read


def predict(path):
    shared=HERE.parent/"march/audio_reference.py"
    spec=spec_from_file_location("member_quadrature_reference",shared)
    reference=module_from_spec(spec)
    spec.loader.exec_module(reference)
    sys.path.insert(0,str(reference.ANCHOR))
    import anchor
    coords,words=reference.direct_words(path)
    models=anchor.runtime.load_models()
    runs=np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1)
    first=int(coords[0])
    total=sha256()
    gap_samples=0
    cursor=first
    receipts=[]
    for indices in runs:
        start=int(coords[indices[0]])
        gap=(start-cursor)*640
        assert gap>=0
        gap_samples+=gap
        total.update(bytes(2*gap))
        current=sha256()
        count=0
        for block in reference.music_blocks(anchor,words[indices],coords[indices],models):
            data=np.ascontiguousarray(block,dtype="<i2")
            packed=memoryview(data).cast("B")
            count+=data.size
            total.update(packed)
            current.update(packed)
        assert count==640*len(indices)
        receipts.append(dict(first=start,words=len(indices),signed_pcm_sha256=current.hexdigest()))
        cursor=int(coords[indices[-1]])+1
        print("Verified native run",len(receipts),"of",len(runs),flush=True)
    return dict(first_native_word=first,received_words=len(coords),samples=(cursor-first)*640,
                silence_samples=gap_samples,signed_pcm_sha256=total.hexdigest(),natural_runs=receipts,
                quadrature_reference=digest(shared),phase_reference=digest(reference.ANCHOR/"anchor.py"))


if __name__=="__main__":
    study=read(CLOCK/"wide/native.json")
    restoration=read(CLOCK/"wide/restoration.json")
    scratch=Path(sys.argv[1])
    scratch.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=scratch) as tmp:
        native=projection(Path(tmp),study,restoration)
        result=predict(native)
        lookup={r["first"]:r for r in result["natural_runs"]}
        for r in restoration["full_context_runs"]:
            assert lookup[r["first"]]["signed_pcm_sha256"]==r["signed_sample_sha256"]
        result.update(iq_sha256=study["iq_sha256"],projection_sha256=digest(native),code=digest(Path(__file__)))
        staged=HERE/"music-reference.pending"
        staged.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        os.replace(staged,HERE/"music-reference.json")
