"""Check an independent repeat against the published transmitter receipt.

From the repository root, with the original Korean readback inputs and authored-IQ
transmitter/Dream installed, run in the project scientific Python environment:

    python -B examples/dec01/direct-acoustics/korean-readback/bandwidth-control/transmitter.py --fetch-archive
    python -B examples/dec01/direct-acoustics/korean-readback/bandwidth-control/transmitter.py --work work/dec02-spectrum/korean-readback/bandwidth-control/repeat --archive work/dec02-spectrum/korean-readback/bandwidth-control/ts_126443v190000p0.zip
    python -B examples/dec01/direct-acoustics/korean-readback/bandwidth-control/transmitter_audit.py
"""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
WORK = HERE.parents[4] / 'work/dec02-spectrum/korean-readback/bandwidth-control'
PUBLISHED = 'a0b7397a453c29adc8d5ea0f0f629822739f1db60d8de3de77bacf2ebdd84cda'
ENCODER_FILES = ('EVS_cod', 'c-code/lib_enc/bw_detect.c', 'speech.192', 'build-and-stream.json')
RF_FILES = (
    'rows.bin', 'challenge.wav', 'programme-slots.npz', 'native/direct-slots.npz',
    'native/transport/packets.npz', 'native/rf/msc.bin', 'native/signalling.json',
)


def digest(path):
    with path.open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def compare(first, other):
    published = HERE / 'transmitter.json'
    if digest(published) != PUBLISHED:
        raise ValueError('Published transmitter receipt changed')
    receipt = json.loads(published.read_bytes())
    paths = ['transmitter.json']
    paths.extend(f'{arm}/{name}' for arm in ('stock', 'forced') for name in ENCODER_FILES)
    paths.extend(f'{arm}/{name}' for arm in ('a', 'b') for name in RF_FILES)
    fingerprints = {path: digest(first / path) for path in paths}
    if fingerprints['transmitter.json'] != PUBLISHED:
        raise ValueError('First run differs from published receipt')
    for path, expected in fingerprints.items():
        if digest(other / path) != expected:
            raise ValueError(f'Separate build, generation or reception differed in {path}')
    for arm, row in receipt['variants'].items():
        if (
            row['complete_packets'] != 3132
            or row['source_words'] != 15660
            or row['confirmed_direct_octets'] != 344520
            or fingerprints[f'{arm}/programme-slots.npz'] != row['projection_sha256']
        ):
            raise ValueError(f'Incomplete RF verification for {arm}')
    return {
        'transmitter_sha256': PUBLISHED,
        'checked_files': len(paths),
        'independent_encoders_compiled': 4,
        'full_authored_transmissions_and_native_receptions': 4,
        'each_encoder_binary_identical_across_rebuilds': True,
        'each_g192_and_rf_file_identical_across_replays': True,
        'commitments_sha256': sha256(json.dumps(fingerprints, sort_keys=True).encode()).hexdigest(),
        'source_etsi_zip_sha256': receipt['source_etsi_zip_sha256'],
        'patch_sha256': receipt['applied_patch_sha256'],
        'audit_script_sha256': digest(Path(__file__)),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--first', type=Path, default=WORK)
    parser.add_argument('--other', type=Path, default=WORK / 'repeat')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = json.dumps(compare(args.first, args.other), indent=2) + '\n'
    if args.output:
        with args.output.open('x') as handle:
            handle.write(report)
    else:
        print(report, end='')
