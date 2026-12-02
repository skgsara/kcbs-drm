"""Prepare stock mixed-word encodes, keeping held studio bass labels behind the forecast seal."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import study as s


def run(targets):
    rows = s.inventory()
    if targets:
        s.read(s.HERE/"forecasts.json")
        rows = [r for r in rows if r["part"]=="test"]
    path = s.WORK/("studio-held-targets" if targets else "studio-inputs")
    path.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        out = list(pool.map(partial(s.prepare_record,targets=targets),rows))
    report = dict(protocol=s.PROTO,archive=s.digest(s.ARCHIVE),encoder=s.ENC,pipeline=s.digest(s.HERE/"study.py"),sources=out)
    if targets:
        report["forecasts"] = s.digest(s.HERE/"forecasts.json")
    s.save(s.HERE/("held-studio-labels.json" if targets else "studio.json"),report)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--targets",action="store_true")
    run(p.parse_args().targets)
