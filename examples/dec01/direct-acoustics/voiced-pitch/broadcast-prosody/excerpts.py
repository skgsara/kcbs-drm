"""Copy unmodified signed excerpts from the frozen IQ-only waveforms."""
from pathlib import Path

import numpy as np
import soundfile as sf

from forecast import HERE, WORK, checked, read, save, sha


def main():
    extended = read(WORK/"extended-seal.json")
    spoken = read(WORK/"voiced-seal.json")["files"]["nov28"]["arms"]["received"]
    selected = read(WORK/"mix-seal.json")["files"]["nov28"]["arms"]["received"]
    outputs = []
    for name, file, pin in (("pitch", "extended.wav", extended["tone"]),
                            ("voiced-speech", "nov28-voiced-received.wav", spoken["sha256"]),
                            ("harmonic-speech", "nov28-selected-received.wav", selected["sha256"])):
        with sf.SoundFile(checked(WORK/file,pin)) as stream:
            if stream.samplerate!=32000 or stream.channels!=1 or stream.subtype!="PCM_16":
                raise ValueError("Expected signed mono 32 kHz audio")
            for a,b in ((57,76), (95,114)):
                stream.seek(32000*a)
                samples=stream.read(32000*(b-a),dtype="int16")
                path=HERE/f"nov28-{a}-{b}-{name}.flac"
                sf.write(path,samples,32000,subtype="PCM_16")
                audio, fs=sf.read(path,dtype="int16")
                np.testing.assert_array_equal(audio,samples)
                if fs!=32000 or len(audio)!=(b-a)*32000:
                    raise ValueError("Unmatched excerpt length")
                outputs.append(dict(file=path.name, sha256=sha(path), source_sha256=pin,native_seconds=[a,b]))
    save(HERE/"excerpts.json",outputs)


if __name__=="__main__":
    main()
