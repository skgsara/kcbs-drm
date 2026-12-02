"""Measure the unchanged reference receiver with the same two acoustic models."""
from pathlib import Path

from recognize import HERE, REG, WINDOWS, WORK, models, strong, raw
from read_continuous import DRM

PIN = 'fc07383825ae37ccf3e46734fc80cd36d2882fdd74ee035f4a0e34809b152270'


def run():
    raw.checked(HERE/'baseline-protocol.md',PIN)
    raw.checked(HERE/'protocol.md',REG)
    x = strong.waveform(DRM,strong.SOURCE)
    recognize, signatures = models()
    items = {a:recognize(x[a*32000:b*32000]) for a,b in WINDOWS}
    strong.save(WORK/'baseline-hypotheses.json',dict(protocol=PIN,code=raw.digest(Path(__file__)),
                    models=signatures,source=strong.SOURCE,panels=items))


if __name__ == '__main__':
    run()
