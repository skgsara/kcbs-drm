"""Export both prespecified IQ-only tone excerpts and preserve their full RF silence."""
import numpy as np
import soundfile as sf

import study as s


def main():
    seal = s.read(s.HERE/"forecasts.json")
    paths = {}
    for name,start,stop in (("duet",20,66),("solo",0,110)):
        pin = seal["forecasts"][name]
        with np.load(s.checked(s.WORK/"forecasts"/pin["file"],pin["sha256"])) as z:
            heard = z["new_pcm"][start*32000:stop*32000]
            support = z["received"][50*start:50*stop]
            assert len(heard)==(stop-start)*32000 and not heard.reshape(-1,640)[~support].any()
        path = s.HERE/f"{name}-bass-{start}-{stop}s.flac"
        sf.write(path,heard,32000,subtype="PCM_16")
        decoded,rate = sf.read(path,dtype="int16")
        assert rate==32000
        np.testing.assert_array_equal(decoded,heard)
        paths[name] = dict(file=path.name,seconds=[start,stop],native_first=pin["first"]+50*start,
             sha256=s.digest(path),signed_pcm=s.raw(heard),samples=len(heard),received_words=int(support.sum()),silent_words=int((~support).sum()))
    s.save(s.HERE/"excerpts.json",dict(forecasts=s.digest(s.HERE/"forecasts.json"),files=paths))


if __name__=="__main__":
    main()
