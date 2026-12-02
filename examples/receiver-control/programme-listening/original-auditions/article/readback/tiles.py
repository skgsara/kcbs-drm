"""Count reference-side word agreement in the prewritten eight-second waveform-quality tiles."""
from pathlib import Path

from lexical import HERE, READERS, SHIFTS, kept, previous, readback_inventory, stats

TILE_PROTOCOL = "f92d42ac283d93cd1643fe2ea7f2502640181c22ba13713d8521150c7814e467"


def main():
    previous.checked(HERE / "tiles.md", TILE_PROTOCOL)
    words, _, seal = readback_inventory()
    score = previous.read(HERE / "results.json")
    clock = score["sources"]["article-2"]["registered_clock"]
    assert clock["qualified"] and score["clock_qualified_sources"] == 1
    start, stop = (t+clock["ref_at_iq_zero"] for t in clock["iq_overlap"])
    assert round(start, 8) == 2 and round(stop, 8) == 78
    start, stop = 2, 78
    ref = words["article-2"]
    data = {}
    for second in range(2, 67, 8):
        counts = {}
        for shift in SHIFTS:
            streams = {"ctc": kept(ref["ctc"], start, stop),
                       "vosk": kept(ref["vosk"], start, stop, shift)}
            tile = {reader: {word: [t for t in times if second <= t < second+8]
                             for word, times in streams[reader].items()} for reader in READERS}
            counts[shift] = stats.summary(stats.match(tile, [READERS]))
        actual = counts[0]
        best_shift = max(counts[s]["events"] for s in SHIFTS[1:])
        data[second] = dict(native_start=second-clock["ref_at_iq_zero"], matched=actual,
                            shifted_counts={s: counts[s]["events"] for s in SHIFTS[1:]},
                            max_shifted=best_shift,
                            corroborated=actual["spellings"] >= 2 and actual["events"] > best_shift)
    previous.save(HERE / "tiles.json", dict(protocol=TILE_PROTOCOL, code=previous.digest(Path(__file__)),
                  readback=previous.digest(HERE / "results.json"), receiver_mp3=seal["article-2"]["source"],
                  rows=data))


if __name__ == "__main__":
    main()
