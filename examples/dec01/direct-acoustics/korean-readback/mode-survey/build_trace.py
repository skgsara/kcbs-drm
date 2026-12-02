"""Verify public stock EVS sources and add one read-only post-decode diagnostic."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SRC = ROOT / 'work/ref/evs/src/c-code'
WORK = ROOT / 'work/dec02-spectrum/korean-readback/mode-survey'
ARCHIVE = WORK.parent / 'bandwidth-control/ts_126443v190000p0.zip'
OFFICIAL = 'f3e0928f917fe67a620a37578757b0db00e0ca216481a96a99ea8ff5e3b8271b'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(folder, archive):
    if digest(archive) != OFFICIAL:
        raise ValueError('ETSI archive checksum mismatch')
    files = sorted((SRC/'lib_com').glob('*.c')) + sorted((SRC/'lib_dec').glob('*.c'))
    with ZipFile(archive) as outer, ZipFile(BytesIO(outer.read(outer.namelist()[0]))) as inner:
        members = {name[name.index('c-code/'):]:name for name in inner.namelist() if 'c-code/' in name}
        mapping = {}
        for sub in ('lib_com', 'lib_dec', 'lib_enc'):
            for file in sorted((SRC/sub).glob('*')):
                if file.suffix not in ('.c','.h'):
                    continue
                original = inner.read(members['c-code/'+str(file.relative_to(SRC))]).replace(b'\r\n',b'\n')
                if original != file.read_bytes().replace(b'\r\n',b'\n'):
                    raise ValueError(f'Stock source differs: {file.name}')
                mapping[str(file.relative_to(SRC))] = sha256(original).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    main = SRC/'lib_dec/decoder.c'
    anchor = "            /* convert 'float' output data to 'short' */"
    original = main.read_text()
    if original.count(anchor) != 1:
        raise ValueError('Ambiguous post-decode instrumentation point')
    trace = '            fprintf(stderr,"BWTRACE %d %d %d %d %d %d\\n",(int)st->bwidth,(int)st->core,(int)st->bfi,(int)st->rf_flag,(int)st->codec_mode,(int)st->total_brate);\n'
    replacement = folder/'decoder.c'
    replacement.write_text(original.replace(anchor,trace+anchor))
    binary = folder/'EVS_dec_trace'
    args = ['gcc','-O0','-std=gnu99','-fno-strict-aliasing',
            *['-I'+str(SRC/sub) for sub in ('lib_com','lib_dec','lib_enc')],
            *[replacement if file==main else file for file in files],'-lm','-o',binary]
    subprocess.run(args, check=True)
    report = dict(etsi_archive_sha256=OFFICIAL,verified_source_files=len(mapping),
                  normalized_source_map_sha256=sha256(json.dumps(mapping,sort_keys=True).encode()).hexdigest(),
                  decoder_units=len(files),stock_decoder_main_sha256=digest(main),
                  traced_main_sha256=digest(replacement), traced_binary_sha256=digest(binary))
    (folder/'build.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,default=WORK)
    parser.add_argument('--archive',type=Path,default=ARCHIVE)
    a=parser.parse_args()
    build(a.work,a.archive)
