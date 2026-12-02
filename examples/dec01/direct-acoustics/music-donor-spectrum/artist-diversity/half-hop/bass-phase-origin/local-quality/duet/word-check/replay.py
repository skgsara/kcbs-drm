"""Re-run the two sealed readers and the scorer against their original JSON bytes."""
import json

import reference_words
import score
import seal_iq


def verify(path, data):
    encoded = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    assert encoded.encode() == path.read_bytes(), f"Replay differs at {path.name}"


if __name__ == "__main__":
    for stage in (seal_iq, reference_words, score):
        stage.save = verify
        stage.main()
