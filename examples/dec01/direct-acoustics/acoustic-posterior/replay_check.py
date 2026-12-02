"""Test the normal research IQ command with teacher, reference and donor reads denied."""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'


def replay(iq, out):
    blocked=[FIELD/'acoustic-posterior'/name for name in ('donors','teacher','features')]
    blocked.extend([FIELD/'korean-ctc', FIELD/'kss-readback-labelled', FIELD/'korean-readback', FIELD/'speaker-diversity',
                    FIELD/'simulcast-validation/comparison',FIELD/'neural-vocoder/sealed.json',FIELD/'spectrum-trajectory/sealed.json'])
    iq=iq.resolve();out=out.resolve()
    opened=set()
    def audit(event,args):
        if event!='open' or not isinstance(args[0],(str,bytes,os.PathLike)):
            return
        path=Path(os.fsdecode(args[0])).absolute()
        if path.is_relative_to(out):
            return
        if any(path==b or path.is_relative_to(b) for b in blocked):
            raise PermissionError(f'An inference dependency crossed the validation boundary: {path}')
        if path.suffix.lower() in {'.wav','.flac','.pcm','.onnx','.192'}:
            if path!=iq:
                raise PermissionError(f'An additional recording or teacher was accessed: {path}')
            opened.add(str(path))
    sys.addaudithook(audit)
    sys.argv=[str(HERE/'receiver.py'),'iq',str(iq),str(out)]
    runpy.run_path(str(HERE/'receiver.py'),run_name='__main__')
    # IQ is also hashed by the Python receiver after successful external Dream processing.
    if opened!={str(iq)}:
        raise ValueError('The tested raw IQ was not accessed')
    with (out/'access.json').open('x') as f:
        json.dump(dict(allowed_input_iq=str(iq),other_recordings_opened_by_python=0,
                training_source_reads=0,teacher_reads=0,reference_reads=0),f,indent=2)
        f.write('\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq',type=Path);parser.add_argument('output',type=Path);a=parser.parse_args()
    replay(a.iq,a.output)
