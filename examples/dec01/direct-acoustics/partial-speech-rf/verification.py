"""After two EF0201 RF passes, compare native packet payloads and direct slots with the authored source."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import transmit as tx
from clear_service_audio import fixture_service


def array_hash(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def measured(side, rx):
    signal = json.loads((rx / "signalling.json").read_text())
    fixture_service(signal)
    projection = rx / "direct-slots.npz"
    report = json.loads((rx / "report.json").read_text())
    manifest = json.loads((rx / "rf/manifest.json").read_text())
    with np.load(projection, allow_pickle=False) as slots:
        ticks = slots["ticks"]
        # The file-only transmitter reserves two counter namespaces for acquisition and draining.
        keep = ~np.isin((ticks // 3) >> 16, [0x0f80, 0x0f81])
        payload_ticks = ticks[keep]
        if not len(payload_ticks) or not np.all(np.diff(payload_ticks) == 1):
            raise ValueError("no continuous native data interval after excluding guard namespaces")
        if payload_ticks[0] % 3 != 0 or len(payload_ticks) % 3:
            raise ValueError("native speech interval does not align with complete counters")
        words, mask = slots["direct_octets"][keep], slots["direct_octet_mask"][keep]
        if not np.array_equal(mask, np.broadcast_to(tx.DIRECT_COLUMNS, words.shape)) or np.any(words[~mask]):
            raise ValueError("unexpected missing or additional native direct octets")
        if not slots["packet_ok"][keep].all():
            raise ValueError("incomplete packet evidence for speech slots")
        direct = words[:, :, tx.DIRECT_COLUMNS].reshape(-1, 22)

    packet_path = rx / "transport/packets.npz"
    with np.load(packet_path, allow_pickle=False) as packet_data:
        if not np.array_equal(packet_data["ticks"], ticks) or not packet_data["packet_ok"][keep].all():
            raise ValueError("packet evidence coordinates differ from direct projection")
        acquired = packet_data["packets"][keep]
    units = acquired.reshape(-1, 716)
    if np.any((units[:, 1] >> 4) != payload_ticks % 3):
        raise ValueError("received phase differs from counter/phase placement")
    if any(tx.crc(unit[:-2]) != int.from_bytes(unit[-2:], "big") for unit in units):
        raise ValueError("received speech unit checksum failed")
    # This section opens transmitter files only after reading the completed RF-side artifacts.
    sender = json.loads((side / "sender.json").read_text())
    iq = side / "challenge.wav"
    if tx.digest(iq) != sender["iq_sha256"] or not Path(manifest["source"]).samefile(iq):
        raise ValueError("incorrect IQ source")
    if (manifest["start_sample"] != 0 or manifest["source_frames"] != sender["iq_pairs"]
            or manifest["sample_count"] != sender["iq_pairs"] or manifest["dream_input_frames_48k"] != sender["iq_pairs"]
            or manifest["returncode"] != 0):
        raise ValueError("native receiver did not confirm entire IQ timeline")
    rows_file = side / "rows.bin"
    if tx.digest(rows_file) != sender["submitted_packets_sha256"]:
        raise ValueError("submitted data differ from sender manifest")
    packets = np.fromfile(rows_file, np.uint8).reshape(-1, 4, 182)
    if not np.all(packets[:, :, 0] == tx.PACKET_HEADERS):
        raise ValueError("invalid submitted packet headers")
    if any(tx.crc(p[:-2]) != int.from_bytes(p[-2:], "big") for p in packets.reshape(-1,182)):
        raise ValueError("submitted packet checksum failed")
    if not np.array_equal(acquired, packets[:, :, 1:-2]):
        raise ValueError("recovered physical packet payloads differ from submitted bytes")
    filler = units[:, tx.WORD_OFFSETS[:, ~tx.DIRECT_COLUMNS]].reshape(-1, 11)
    if array_hash(filler) != sender["filler_sha256"] or array_hash(direct) != sender["source_direct_sha256"]:
        raise ValueError("acquired filler or direct projection differs from sender")
    if payload_ticks[0] // 3 != sender["first_counter"] or payload_ticks[-1] // 3 != sender["last_counter"]:
        raise ValueError("native interval differs from sender ledger")
    details = dict(filler_seed=sender["filler_seed"], iq_sha256=sender["iq_sha256"], iq_pairs=sender["iq_pairs"],
                   iq_rate_hz=sender["iq_rate_hz"], modulator_sha256=sender["modulator_sha256"],
                   submitted_packets_sha256=sender["submitted_packets_sha256"], native_msc_sha256=tx.digest(rx / "rf/msc.bin"),
                   service_ids=sorted({s["service_id"] for s in report["rf"]["services"]}),
                   native_rows=report["rf"]["native_rows"], native_crc_valid_packets=report["rf"]["crc_valid_packets"],
                   total_assigned_units=report["transport"]["crc_valid_assigned_units"],
                   total_complete_counters=report["transport"]["unique_complete_counters"],
                   speech_crc_valid_units=len(payload_ticks), speech_crc_valid_packets=len(acquired)*4,
                   received_filler_sha256=array_hash(filler), received_direct_sha256=array_hash(direct),
                   full_projection_sha256=tx.digest(projection), received_packet_snapshot_sha256=tx.digest(packet_path))
    return payload_ticks, direct, filler, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("radio", type=Path, help="directory holding independent a/ and b/ transmitters")
    parser.add_argument("output", type=Path, help="fresh JSON verification receipt")
    parser.add_argument("--rx-a", type=Path, help="first independent native receiver directory, default a/rx")
    parser.add_argument("--rx-b", type=Path, help="second independent native receiver directory, default b/rx")
    parser.add_argument("--encoder-stream", type=Path, default=tx.HYUN)
    args = parser.parse_args()
    views = [measured(args.radio / side, rx or args.radio / side / "rx")
             for side, rx in (("a", args.rx_a), ("b", args.rx_b))]
    expected = tx.visible_words(args.encoder_stream)
    for _, direct, _, _ in views:
        if not np.array_equal(direct, expected):
            raise ValueError("received projection differs from the published 60-second prefix")
    (ticks, _, filler_a, a), (other_ticks, _, filler_b, b) = views
    if not np.array_equal(ticks, other_ticks) or a["iq_sha256"] == b["iq_sha256"]:
        raise ValueError("paired transmissions have different timelines or identical IQ")
    for side, filler, data in (("a", filler_a, a), ("b", filler_b, b)):
        rng = np.random.default_rng(tx.SEEDS[side])
        if data["filler_seed"] != tx.SEEDS[side] or not np.array_equal(filler,rng.integers(256,size=filler.shape,dtype=np.uint8)):
            raise ValueError("received filler differs from the independently seeded stream")
    if a["full_projection_sha256"] != b["full_projection_sha256"]:
        raise ValueError("native common-octet projection differs between filler realizations")
    result = dict(source="librivox-ko-hyun-01", source_stream_sha256=tx.HYUN_SHA, seconds=len(expected)/50,
                  frames_per_side=len(expected), first_received_counter=int(ticks[0]//3), last_received_counter=int(ticks[-1]//3),
                  first_received_tick=int(ticks[0]), last_received_tick=int(ticks[-1]), source_word_range=[0, len(expected)],
                  confirmed_source_octets_per_side=int(expected.size), confirmed_source_bits_per_side=int(expected.size)*8,
                  missing_or_different_octets_per_side=0, all_projected_archives_identical=True,
                  filler_octets_per_side=int(filler_a.size), differing_filler_octets=int(np.count_nonzero(filler_a != filler_b)),
                  views=dict(a=a,b=b), transmitter_script_sha256=tx.digest(tx.__file__),
                  native_receiver_script_sha256=tx.digest(tx.HERE.parent/"vowel-rf/receive.py"),
                  verifier_script_sha256=tx.digest(__file__))
    with args.output.open("x") as output:
        output.write(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
