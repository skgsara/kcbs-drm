"""Predict the complete member speech waveform from the two independently certified native units."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from replay import CLOCK, FIELD, HERE, ROOT, digest


def read(path):
    return json.loads(path.read_bytes())


def projection(folder, study, restoration):
    sys.path.insert(0, str(ROOT / "scripts"))
    from project_evs_group import save_packet_projection
    original = FIELD / "narrow-runtime/member/radio/diversity/transport/packets.npz"
    assert digest(original) == study["baseline"]["hashes"]["packets.npz"]
    source = CLOCK / "wide" / restoration["group_body_file"]
    assert digest(source) == restoration["group_body_sha256"]
    group = np.frombuffer(source.read_bytes(), np.uint8).reshape(3, 4, 179)
    counter = restoration["group_counter"]
    with np.load(original, allow_pickle=False) as old:
        ticks = np.union1d(old["ticks"], study["new_units"]).astype(np.int64)
        packets = np.zeros((len(ticks), 4, 179), np.uint8)
        valid = np.zeros((len(ticks), 4), bool)
        old_rows = np.searchsorted(ticks,old["ticks"])
        packets[old_rows] = old["packets"]
        valid[old_rows] = old["packet_ok"]
    for entry in study["new_packets"]:
        phase = entry["tick"] - 3*counter
        row, ordinal = int(np.searchsorted(ticks, entry["tick"])), entry["ordinal"]
        payload = group[phase, ordinal]
        assert 0 <= phase < 3 and not valid[row, ordinal]
        assert sha256(payload).hexdigest() == entry["payload_sha256"]
        packets[row, ordinal] = payload
        valid[row, ordinal] = True
    destination = folder / "packets.npz"
    np.savez_compressed(destination, ticks=ticks, packets=packets, packet_ok=valid)
    assert digest(destination) == study["combined"]["hashes"]["packets.npz"]
    output = folder / "direct-slots.npz"
    save_packet_projection(destination, output)
    assert digest(output) == study["combined"]["hashes"]["direct-slots.npz"]
    return output


def acoustic(folder, native, study):
    src = HERE.parent / "march/audio_reference.py"
    spec = spec_from_file_location("member_dense_projection_reference", src)
    independent = module_from_spec(spec)
    spec.loader.exec_module(independent)
    sys.path[:0] = [str(independent.STATION), str(independent.PROSODY)]
    import freeze_station as station
    from estimate import observation
    from voiced import frequencies_from_words

    carrier = folder / "released"
    subprocess.run([sys.executable, "-B", str(ROOT / "scripts/estimate_kcbs_speech.py"), str(native), str(carrier),
                    "--waveform-speech"], check=True)
    row, = read(carrier / "report.json")["files"]
    with np.load(native, allow_pickle=False) as z:
        complete = z["direct_octet_mask"].sum(2)==22
        h, s = np.nonzero(complete)
        times = 20*z["ticks"][h]+s
    first=int(times[0])
    count=int(times[-1]-first+1)
    assert row["timeline_slots"]==count and len(times)==study["combined"]["all_direct_words"]
    assert first==row["first_native_tick"]*20+row["first_slot"]
    w,m,t=observation(native, first, count)
    words=folder/"word-fields.npz"
    np.savez(words,words=w,observed=m,coords=t)
    phase, hz=frequencies_from_words(words)
    assert phase==first
    present=np.isin(t,times)
    hz[~present]=np.nan
    base=carrier/row["file"]
    rate,pcm=wavfile.read(base,mmap=True)
    assert rate==32000 and pcm.shape==(count*640,) and not pcm.reshape(-1,640)[~present].any()
    harmonic=folder/"harmonic.wav"
    n,harmonic_pcm=independent.reconstruct_harmonic(pcm,hz,first,harmonic)
    print("Independent harmonic carrier",n,digest(harmonic),flush=True)
    x,active,pitched,_,wave=station.design(harmonic,native,first)
    weights=station.weights()["received"]
    corrections=np.concatenate([station.predict(x[j:j+1024], weights) for j in range(0,len(x),1024)])
    del x
    gains=station.schedule(corrections,active,pitched,.5,1.)
    samples,health=station.waveform(wave,gains,active)
    assert samples.dtype==np.int16 and len(samples)==count*640
    assert not samples.reshape(-1,640)[~present].any() and health["rails"]==0 and health["filled_silent_words"]==0
    new=np.asarray(study["new_22octet_words"])-first
    restored=samples.reshape(-1,640)[new]
    output=folder/"station.wav"
    wavfile.write(output,32000,samples)
    return dict(base_wav_sha256=digest(base), harmonic_wav_sha256=digest(harmonic),
                harmonic_signed_pcm_sha256=harmonic_pcm,eligible_harmonic_words=n,
                station_wav_sha256=digest(output), station_signed_pcm_sha256=independent.signed_hash(samples),
                samples=len(samples),received_words=len(times),first_native_word=first,remaining_silent_samples=int((~present).sum())*640,
                restored_nonzero_samples=int(np.count_nonzero(restored)),restored_signed_pcm_sha256=independent.signed_hash(restored),
                health=health, dense_harmonic_implementation=digest(src),
                research_sources={str(path.relative_to(ROOT)):digest(path) for path in independent.RESEARCH if path!=independent.ANCHOR/"anchor.py"})


if __name__=="__main__":
    scratch=Path(sys.argv[1])
    scratch.mkdir(exist_ok=True, parents=True)
    study=read(CLOCK/"wide/native.json")
    restoration=read(CLOCK/"wide/restoration.json")
    with TemporaryDirectory(dir=scratch) as temp:
        folder=Path(temp)
        native=projection(folder,study,restoration)
        print("Independent native projection",digest(native),flush=True)
        result=acoustic(folder,native,study)
        result.update(iq_sha256=study["iq_sha256"],packet_archive_sha256=digest(folder/"packets.npz"),
                      projection_sha256=digest(native),code=digest(Path(__file__)),native_study=digest(CLOCK/"wide/native.json"))
        temp_result=HERE/"speech-reference.pending"
        temp_result.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        os.replace(temp_result,HERE/"speech-reference.json")
