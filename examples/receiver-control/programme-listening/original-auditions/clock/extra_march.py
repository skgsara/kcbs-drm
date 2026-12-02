"""Bound nominal transmitter epoch from three UTC-labelled original March IQ WAVs."""
from datetime import UTC, datetime, timedelta
from hashlib import file_digest
import json
from pathlib import Path
import struct
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
FIELD = ROOT / "work/dec02-spectrum"
TRAIN = ROOT / "examples/nov27/validation/position-four-tail/training-receipt.json"
CAPTURES = {"194943": FIELD/"counter-clock-march/194943", "195114": FIELD/"counter-clock-march/195114",
            "195342": FIELD/"march-signon/listen/radio"}


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def main():
    receipt = json.loads(TRAIN.read_text())
    files = receipt["archived_sources"]
    rows, lower, upper = {}, [], []
    for name, directory in CAPTURES.items():
        info = files["march-"+name]
        source = ROOT / "recordings" / info["file"]
        assert digest(source) == info["sha256"]
        fmt = source.read_bytes()
        assert fmt[:4] == b"RIFF" and fmt[8:16] == b"WAVEfmt " and fmt[36:40] == b"data"
        data_end = 44 + struct.unpack_from("<I",fmt,40)[0]
        assert not any(fmt[data_end:])
        with wave.open(str(source)) as wav:
            duration = wav.getnframes()/wav.getframerate()
            assert (wav.getnframes(), wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (
                info["sample_pairs"],12000,2,2)
        inventory = json.loads((directory/"report.json").read_text())
        assert inventory["consumed_sample_pairs"] == info["sample_pairs"] and Path(inventory["source"]).name == source.name
        direct = directory/"transport/direct-slots.npz"
        with np.load(direct) as z:
            ticks, ok = z["ticks"], z["packet_ok"]
            assert np.all(np.diff(ticks)>0) and ok[[0,-1]].all()
        start = datetime.strptime("20260316"+name,"%Y%m%d%H%M%S").replace(tzinfo=UTC)
        first, last = int(ticks[0]), int(ticks[-1])
        early = start - timedelta(seconds=.4*first+.4)
        late = start + timedelta(seconds=1+duration-.4*last)
        lower.append(early)
        upper.append(late)
        rows[name] = dict(iq=str(source.relative_to(ROOT)),sha256=info["sha256"],sample_pairs=info["sample_pairs"],
                          hz=12000,duration_seconds=duration,nominal_utc=start.isoformat(),utc_source="UTC filename",
                          metadata_chunks=["fmt ","data"],projection=str(direct.relative_to(ROOT)),projection_sha256=digest(direct),
                          distinct_ticks=len(ticks),first_tick=first,last_tick=last,first_counter_phase=divmod(first,3),
                          last_counter_phase=divmod(last,3),all_endpoint_packets_crc_valid=True,
                          nominal_epoch_bounds_utc=[early.isoformat(),late.isoformat()])
    assert max(lower)<=min(upper)
    (HERE/"extra-march.json").write_text(json.dumps(dict(study="March 16 original receiver IQ",
        note="Nominal 0.4 s/tick, filename UTC at whole-second precision, 0.4 s partial-frame guard. Absolute receiver wall-clock accuracy unknown.",
        inputs=rows, receipt_sha256=digest(TRAIN), common_epoch_bounds_utc=[max(lower).isoformat(),min(upper).isoformat()]),
        indent=2)+"\n")


if __name__=="__main__":
    main()
