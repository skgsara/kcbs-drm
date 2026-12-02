"""Probe both Python and libc opens under the same guard and working directory as the CLI."""
import ctypes
import os
from pathlib import Path

libc=ctypes.CDLL(None,use_errno=True)
libc.fopen.argtypes=[ctypes.c_char_p,ctypes.c_char_p]
libc.fopen.restype=ctypes.c_void_p
libc.fclose.argtypes=[ctypes.c_void_p]

for variable in ('KCBS_PROBE_IQ','KCBS_PROBE_AM','KCBS_PROBE_ARCHIVE','KCBS_PROBE_EXTERNAL','KCBS_PROBE_GRAPH'):
    path=os.environ[variable]
    try:
        open(path,'rb')
    except PermissionError:
        pass
    else:
        raise RuntimeError('Python read outside authorized inputs')
    fp=libc.fopen(os.fsencode(path),b'rb')
    if fp or ctypes.get_errno()!=13:
        raise RuntimeError(f'Unexpected native open result on {variable}: {ctypes.get_errno()}')
for path in (os.environ['KCBS_GRAPH'],str(Path(os.environ['KCBS_STAGE'])/'input.cf32')):
    with open(path,'rb') as f:
        assert f.read(1)
    fp=libc.fopen(os.fsencode(path),b'rb')
    assert fp
    libc.fclose(fp)
