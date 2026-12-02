"""Apply the enrolled Korean readback recognizer and scorer to a new sealed transmission."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import lexical

PROTOCOL = '062605c0c63db33846a28c621e4a19bd3afbf1d5f98159a8014eb553af1a11db'
ALGORITHM = 'd8e723b790d28398f3dc04a0cb5db782a8d38099650323f553b343b7c97a5eaf'
WORK = lexical.ROOT / 'work/dec02-spectrum/korean-readback/bandwidth-control'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('recognize', 'score'))
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--tokens', type=Path)
    p.add_argument('--output', type=Path, default=HERE/'lexical.json')
    args = p.parse_args()
    work = args.work.resolve()
    tokens = args.tokens or work/'lexical-tokens.json'
    lexical.check(Path(lexical.__file__), ALGORITHM)
    lexical.check(HERE/'protocol.md', PROTOCOL)
    # Bind the pinned, unchanged implementation to this arm's protocol. Its
    # separately pinned recognition and Hangul-scoring modules stay identical.
    lexical.HERE = HERE
    lexical.PROTOCOL = PROTOCOL
    if args.action == 'recognize':
        lexical.freeze(work, tokens, 4)
    else:
        if not tokens.exists():
            p.error('all four full-track token sequences must be sealed first')
        # The scorer opens this metadata only after verifying every token hash.
        metadata = work/'dev.tsv'
        if not metadata.exists():
            metadata.symlink_to('../dev.tsv')
        lexical.score(work, tokens, args.output)


if __name__ == '__main__':
    main()
