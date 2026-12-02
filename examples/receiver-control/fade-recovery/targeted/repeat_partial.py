"""Also repeat a pass which gained CRC-checked packets within incomplete units."""
from windows import BASE, paths_for, study


def run():
    _, _, _, centered = paths_for("3205")
    folder = BASE / "3205"
    trial = study.read(folder / "results.json")["arms"]["centered"]
    gains = trial["counts"]["retention"]["gains"]
    if gains["packets"] != 2 or gains["units"] != 0:
        raise ValueError("Different partial-packet arm")
    destination = folder / "centered-packet-repeat"
    destination.mkdir(exist_ok=True)
    for trace in trial["traces"]:
        if trace["service_identified"]:
            repeat = destination / f"start-{trace['start']}"
            if not repeat.exists():
                repeat.mkdir()
                study.native_pass(centered, repeat, study.ROOT / "work/dream-clear-control/dream",
                                  "wiener", 1, window_start=trace["start"])
            study.confirmed(repeat)
            if (study.sha(repeat / "rf/msc.bin") != trace["msc"]
                    or study.sha(repeat / "rf/signalling.bits") != trace["fac"]):
                raise ValueError("Partial-packet pass did not reproduce both traces")


if __name__ == "__main__":
    run()
