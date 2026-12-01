"""Decode complete native groups of the file-only EF0201 test service."""

from itertools import groupby
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from build_evs_gcc_independent import linux_command
from drm_row_alignment import parse_msc
from native_text_records import scan_tail_run
from render_measured_evs import write_wave

# These are the same service check and cataloguer used by the frozen IQ control.
CONTROL = Path(__file__).resolve().parents[1] / "examples/receiver-control"
sys.path.insert(0, str(CONTROL))
from discover import discover, inspect_row
from receive import fixture_service


def received_text(rows, groups):
    """Scan the 16-byte tails of one contiguous, CRC-checked clear run."""
    tails = bytearray()
    for group in groups:
        for phase in range(3):
            index = group["phase0_row"] + phase
            _, unit = inspect_row(index, rows[index])
            if unit is None or sha256(unit).hexdigest() != group["du_sha256"][phase]:
                raise ValueError(f"MSC row {index} differs from the CRC-verified group catalog")
            tails.extend(unit[698:714])
    first = groups[0]
    return scan_tail_run(bytes(tails), run=first["run"], first_native_row=first["phase0_row"],
                         first_counter=first["counter"])


def decode_clear_service(msc: Path, signals: dict, decoder: Path, out: Path) -> dict:
    """Render one WAV per contiguous run, resetting EVS state at each discontinuity.

    signals must come from inspect_drm_signalling.inspect_file on the signalling
    trace obtained with msc. Catalog paths and WAV paths are relative to out.
    """
    fixture_service(signals)
    decoder = Path(decoder).resolve(strict=True)
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    groups_dir = out / "groups"
    catalog = discover(msc, groups_dir)
    rows = parse_msc(Path(msc).read_bytes())
    runs = []
    records = []
    for run, items in groupby(catalog["groups"], key=lambda item: item["run"]):
        groups = list(items)
        if groups[0]["kind"] != "declared_clear":
            continue
        records.extend(received_text(rows, groups))
        words = 60 * len(groups)
        wave_path = out / f"run-{run:04d}.wav"
        with TemporaryDirectory(dir=out) as temp:
            stream = Path(temp) / "input.192"
            raw = Path(temp) / "output.pcm"
            with stream.open("wb") as dest:
                for group in groups:
                    with (groups_dir / group["g192"]).open("rb") as source:
                        shutil.copyfileobj(source, dest)
            with (out / f"run-{run:04d}.log").open("wb") as log:
                subprocess.run(linux_command(decoder, "-q", "-no_delay_cmp", "16", stream, raw),
                               stdout=log, stderr=subprocess.STDOUT, check=True)
            pcm = raw.read_bytes()
            if len(pcm) != 2 * 320 * words:
                raise ValueError(f"decoded PCM length differs from the received word count in run {run}")
            write_wave(wave_path, pcm)
        runs.append(dict(run=run, first_native_row=groups[0]["phase0_row"],
                         first_counter=groups[0]["counter"], last_counter=groups[-1]["counter"],
                         groups=len(groups), supplied_words=words, pcm_samples=len(pcm) // 2,
                         wav=wave_path.name))
    records_file = out / "records.json"
    records_file.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dict(service_id="EF0201", sample_rate_hz=16000, records_file=records_file.name,
                text_records=len(records),
                catalog="groups/catalog.json", groups=catalog["declared_clear_groups"],
                guard_groups=catalog["guard_groups"], mixed_guard_groups=catalog["mixed_guard_groups"],
                supplied_words=catalog["supplied_words"], pcm_samples=sum(r["pcm_samples"] for r in runs),
                runs=runs)
