"""Invoke the locally built EVS codec DLL in its own process.

Usage: python scripts/evs_dll_cli.py CODEC_DLL [CODEC_ARGUMENT ...]

The script loads CODEC_DLL with ctypes and calls its exported function
evs_main(int argc, char **argv). The argv array holds CODEC_DLL as given, then each
CODEC_ARGUMENT, then a NULL pointer. Each entry is encoded with os.fsencode. argc counts
CODEC_DLL and the codec arguments.

Inputs:
CODEC_DLL is the path of the built codec library. The script loads it by its absolute path.
CODEC_ARGUMENT values are passed unchanged to the codec's own command line.
The script has no argparse parser and no --help.

Outputs:
The script writes no file and prints nothing itself. The codec reads and writes the files that
its arguments name and prints its own messages. The exit status is the return value of evs_main.

Used by:
No record under docs/ or examples/ cites this script.
"""
import ctypes
import os
import sys


def main(args):
    codec = ctypes.CDLL(os.path.abspath(args[0]))
    codec.evs_main.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_char_p)]
    encoded = [os.fsencode(arg) for arg in args]
    argv = (ctypes.c_char_p * (len(encoded) + 1))(*encoded, None)
    return codec.evs_main(len(encoded), argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
