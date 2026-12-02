"""Replay the normal graph-free CLI on one original IQ at a time and retain verified evidence."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify import HERE, PRIOR, REG, ROOT, SCRATCH, audit, digest, read


def main(name):
    assert digest(HERE/'protocol.md')==REG
    manifest=read(HERE.parents[1]/'runtime-files.json')
    for path,expected in manifest.items():
        assert digest(ROOT/path)==expected
    native=read(PRIOR/f'original-{name}'/'radio/report.json')
    iq=Path(native['source'])
    assert digest(iq)==read(HERE.parent/'excerpts.json')[name]['source_iq_sha256']
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',KCBS_DREAM=native['dream'],
             PYTHONPATH=str(HERE/'no_graph'))
    # These probes run in the same startup environment as the normal listener and RF subprocesses.
    probes="""for command in ("import onnx", "import onnxruntime", "open('blocked.onnx','rb')"):
    try:
        exec(command)
    except RuntimeError as problem:
        assert 'Bundled audit denied' in str(problem)
    else:
        raise ValueError(command)
"""
    subprocess.run([sys.executable,'-B','-c',probes],cwd=ROOT,env=env,check=True)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=SCRATCH) as scratch:
        out=Path(scratch)/'delivery'
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts/listen_kcbs_iq.py'),str(iq),str(out),
                        '--recover-narrow-lines','--bundled-pitch','--stable-music'],cwd=ROOT,env=env,check=True)
        audit(name,out)
    subprocess.run([sys.executable,'-B',str(HERE/'rerender.py'),name],cwd=ROOT,env=env,check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=('3205','6140'))
    main(p.parse_args().name)
