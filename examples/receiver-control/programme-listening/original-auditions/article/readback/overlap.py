"""Count support on the signed IQ and on the clock's independently nominated local passage."""
from pathlib import Path

from lexical import HERE, READERS, crossread, previous, readback_inventory, reference_agreement


def main():
    sources, _, seals = readback_inventory()
    iq = sources["iq"]
    clock = previous.read(HERE / "clock.json")
    native = previous.read(previous.checked(HERE / clock["source"], clock["sha256"]))
    relation = clock["article_clocks"]["article-2"]
    assert relation["qualified"] and relation["ref_seconds_per_iq_second"] == 1
    lag = -relation["ref_at_iq_zero"]
    local_start, = native["files"]["receiver"]["adjacent_clip_starts"]
    assert local_start == 38
    reference = {reader: [(word, time+lag) for word, time in records]
                 for reader, records in sources["article-2"].items()}
    full = relation["iq_overlap"]
    middle = sum(full)/2
    ranges = [(a/50, (a+n)/50) for a, n in seals["iq"]["received_ranges"]]
    panels = {}
    for name, begin, end in (("full", *full), ("first_half", full[0], middle),
                             ("second_half", middle, full[1]), ("local", local_start+lag, local_start+24+lag)):
        coverage = sum(max(0., min(end, hi)-max(begin, lo)) for lo, hi in ranges)
        panels[name] = dict(iq_seconds=[begin, end], supported_iq_seconds=round(coverage, 2),
                            eligible={source: {reader: sum(begin <= t < end for _, t in words[reader])
                                               for reader in READERS}
                                      for source, words in (("iq", iq), ("article", reference))},
                            iq_reader_agreement=reference_agreement(iq, begin, end))
        if name == "local":
            panels[name]["reference_agreement"] = reference_agreement(reference, begin, end)
            panels[name]["crossread"] = crossread(iq, reference, begin, end)
    previous.save(HERE / "overlap.json", dict(clock=clock["sha256"], code=previous.digest(Path(__file__)),
                  primary=previous.digest(HERE / "results.json"),
                  complete_iq_reader_agreement=reference_agreement(iq, 0, seals["iq"]["signed_seconds"]),
                  panels=panels))


if __name__ == "__main__":
    main()
