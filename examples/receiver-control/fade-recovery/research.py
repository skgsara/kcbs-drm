"""Summarize all three registered processing arms and two-source selection criterion."""
from run import HERE,WORK,PINS,read,save,sha


def numerical(r):
    return {k:r[k] for k in ("packets","units","groups","direct_bits","all_direct_words","longest_run","wire_witnesses","hashes")}


def main():
    cases={}
    for name in PINS:
        first=read(WORK/"first"/name/"result.json")
        repeat=read(WORK/"repeat"/name/"result.json")
        both=read(WORK/"repeat"/name/"both.json")
        constant=read(WORK/("first" if name=="edogawa" else "confirmation")/name/"result.json")["arms"]["constant"]
        if constant!=repeat["arms"]["constant"] or first["arms"]["tracked"]!=repeat["arms"]["tracked"]:
            raise ValueError("independent original replays differ")
        chosen={}
        for method,item in (("constant",constant),("locally_tracked",first["arms"]["tracked"]),
                            ("impulse_limited",first["arms"]["limited"])):
            chosen[method]=dict(transform=item["front_end"])
            if "combined" in item:
                chosen[method].update(result=numerical(item["combined"]),iq_sha256=item["iq_sha256"],native=item["native"])
        cases[name]=dict(source=first["source"],original_sha256=first["iq_sha256"],source_rate=first["source_rate"],
                         original_frames=first["source_frames"],pilots=first["survey"],baseline=numerical(first["baseline"]),
                         arms=chosen,both_rotations=numerical(both),
                         locally_tracked_extra_complete_units_over_constant=both["units"]-constant["combined"]["units"])
    save(HERE/"research.json",dict(protocol_sha256=sha(HERE/"protocol.md"),selection_sha256=sha(HERE/"rotation-controls.md"),
                                   sources=cases,original_repeat_traces_and_processed_IQ_identical=True))


if __name__=="__main__":
    main()
