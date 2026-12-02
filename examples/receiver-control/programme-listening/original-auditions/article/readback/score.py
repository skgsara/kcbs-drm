"""Score the sealed article and IQ words on the independent fixed RF clock."""
import argparse
from pathlib import Path

from lexical import HERE, crossread, previous, readback_inventory, reference_agreement

ARTICLE = {
    "article-1": ("stream.mp3", "0ffa880723b59caa49154f4c604416c481501ce89eb544b6d0d896a5f9f9dca4"),
    "article-2": ("receiver.mp3", "95c1bb39e60dfef082b43e578e30f340e561e4a2cd0ecee098b73b2db56523a9"),
}

LEXICAL = "6007d6db343399088b0beba1b0479f43282063385c5668515e840e9850b5a847"


def reference_on_iq_clock(words, ref_intercept, ref_seconds_per_iq_second):
    return {reader: [(word, (time-ref_intercept)/ref_seconds_per_iq_second)
                     for word, time in records]
            for reader, records in words.items()}


def measure(clock_path):
    previous.checked(HERE / "lexical.py", LEXICAL)
    words, counts, seals = readback_inventory()
    clock = previous.read(clock_path)
    prior = previous.checked(HERE / clock["source"], clock["sha256"])
    assert prior.is_file() and set(clock["article_clocks"]) == set(ARTICLE)
    source_clocks = previous.read(prior)["files"]
    results = {}
    for key, (name, pin) in ARTICLE.items():
        assert seals[key]["source"] == pin
        row = clock["article_clocks"][key]
        original = source_clocks[Path(name).stem]
        assert pin == original["sha256"] and row["qualified"] == original["global_result"]["passed"]
        ref = words[key]
        duration = seals[key]["signed_seconds"]
        result = dict(source=name, source_sha256=pin, signed_seconds=duration,
                      reference_only_full=reference_agreement(ref, 0, duration),
                      registered_clock=row, matched_passages=0)
        if row["qualified"]:
            begin, end = row["iq_overlap"]
            slope, intercept = row["ref_seconds_per_iq_second"], row["ref_at_iq_zero"]
            lag = original["global_result"]["discovery"]["iq_minus_article_words"]
            assert slope == 1 and intercept == -lag/50 and [round(begin+intercept, 8), round(end+intercept, 8)] == [2, 78]
            assert slope > 0 and 0 <= begin < end <= seals["iq"]["signed_seconds"]
            assert -.001 <= begin*slope+intercept < end*slope+intercept <= duration+.001
            aligned = reference_on_iq_clock(ref, intercept, slope)
            middle = (begin+end)/2
            result["overlap"] = {}
            for panel, lo, hi in (("full", begin, end), ("first_half", begin, middle),
                                  ("second_half", middle, end)):
                result["overlap"][panel] = dict(
                    iq_seconds=[lo, hi], readback=crossread(words["iq"], aligned, lo, hi),
                    reference_only=reference_agreement(aligned, lo, hi))
            full = result["overlap"]["full"]
            result["matched_passages"] = int(full["readback"]["qualified"] and full["reference_only"]["qualified"])
        results[key] = result
    return dict(protocol=seals["iq"]["protocol"], lexical_sha256=LEXICAL, code=previous.digest(Path(__file__)),
                independent_clock=previous.digest(prior), clock_mapping=previous.digest(clock_path),
                seals={role: previous.digest(HERE / f"{role}.json") for role in seals},
                eligible_word_counts=counts, sources=results,
                clock_qualified_sources=sum(row["registered_clock"]["qualified"] for row in results.values()),
                programme_corroborated=any(row["matched_passages"] for row in results.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clock_mapping", type=Path)
    args = parser.parse_args()
    previous.save(HERE / "results.json", measure(args.clock_mapping))
