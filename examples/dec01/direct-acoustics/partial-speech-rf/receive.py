"""Receive and render an authored EF0201 IQ file with a frozen donor model."""
import argparse
from pathlib import Path
import subprocess
import sys


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--dream", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=False)
    native = [sys.executable,"-B",here.parent/"vowel-rf/receive.py",args.iq,args.output/"native"]
    if args.dream is not None:
        native += ["--dream", args.dream]
    subprocess.run(native,check=True)
    subprocess.run([sys.executable,"-B",here/"render.py",args.output/"native",args.model,args.output/"rendered"],check=True)
