"""Keep the listening process and its Python children away from evaluation sources."""
import os
import sys

denied = tuple(os.path.realpath(p) for p in os.environ['KCBS_REFERENCE_DENY'].split(os.pathsep))


def check(event, args):
    if event == 'open' and isinstance(args[0], (str, bytes)):
        path = os.path.realpath(os.fsdecode(args[0]))
        if path in denied or any(path.startswith(base + os.sep) for base in denied):
            raise PermissionError('Offline reference excluded from the receiver')


sys.addaudithook(check)
