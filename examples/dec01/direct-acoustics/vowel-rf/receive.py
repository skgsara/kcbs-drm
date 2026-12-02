"""Receive the authored EF0201 IQ and save only the common 22-octet projection."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from clear_service_audio import fixture_service
from project_evs_group import save_packet_projection
from receive_drm_iq import assemble, native_pass, offline_dream


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--dream", type=Path)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    signals, reception = native_pass(args.iq.resolve(strict=True), out, offline_dream(args.dream), "wiener", 1)
    fixture_service(signals)
    transport = assemble([out / "rf/msc.bin"], out)
    summary = save_packet_projection(out / "transport/packets.npz", out / "direct-slots.npz")
    (out / "report.json").write_text(json.dumps(dict(rf=reception, transport=transport, projection=summary),
                                                indent=2) + "\n")


if __name__ == "__main__":
    main()
