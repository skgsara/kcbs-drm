"""Deny checkout reads and external signals in each Python process in the sealed stage."""
import os
import sys

stage=os.environ['KCBS_STAGE']
checkout=os.environ['KCBS_EXCLUDED_CHECKOUT']
graph=os.environ['KCBS_GRAPH']
audio=('.cf32','.cs8','.wav','.flac','.mp3','.ogg','.m4a','.mp4','.192','.g192','.pcm','.aac')


def audit(event,args):
    if event!='open' or not isinstance(args[0],(str,bytes)):
        return
    path=os.path.realpath(os.fsdecode(args[0]))
    outside=path!=stage and not path.startswith(stage+os.sep)
    if path==checkout or path.startswith(checkout+os.sep) or (path.lower().endswith('.onnx') and path!=graph) or (outside and path.lower().endswith(audio)):
        raise PermissionError('Single-IQ stage rejected this input')


sys.addaudithook(audit)
if sys.argv and sys.argv[0].endswith('.py'):
    with open(os.environ['KCBS_ENTRIES'],'a') as f:
        f.write(os.path.basename(sys.argv[0])+'\n')
