"""Re-read literal text from the delivered packet ledger and its own native MSC wires."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "scripts"))
from direct_kcbs_text import scan_assembled_text
from inspect_drm_signalling import inspect_file


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def capture_certificates(stage, backup):
    """Save cryptographically linked inputs before a historical staged path disappears."""
    for sub in ("transport", "diversity/transport"):
        folder = stage / "radio" / sub
        certificate = folder / "assembled-text.json"
        if not certificate.is_file():
            continue
        old = json.loads(certificate.read_bytes())
        origin = folder / "provenance.json"
        if old["provenance_sha256"] != digest(origin) or old["packets_sha256"] != digest(folder / "packets.npz"):
            raise ValueError("Staging certificate disagrees with its original ledger")
        output = backup / sub
        output.mkdir(parents=True, exist_ok=True)
        for path in (origin, certificate):
            target = output / path.name
            if target.is_file():
                if digest(path) != digest(target):
                    raise ValueError("Previously archived staging file differs")
            else:
                target.write_bytes(path.read_bytes())


def verify_paths(previous, live, root):
    """The sole permitted ledger change is the replacement of a single working directory."""
    origins = json.loads(previous.read_bytes())
    now = json.loads(live.read_bytes())
    if origins.keys() != now.keys():
        raise ValueError("Moving the delivery changed native packet identities")
    path_map = {}
    for key, pairs in origins.items():
        for (old_name, old_index), (new_name, new_index) in zip(pairs, now[key], strict=True):
            if old_index != new_index:
                raise ValueError("Moving the delivery changed a native MSC row")
            if old_name not in path_map:
                old = Path(old_name)
                stage, = [p for p in old.parents if p.name == "delivery" and
                          p.parent.name.startswith(".programme-listening-") and p.parent.parent == root.parent]
                path_map[old_name] = str(root / old.relative_to(stage))
            if path_map[old_name] != new_name:
                raise ValueError("Moving the delivery changed a contributing native MSC file")


def certify(root, sub, backup):
    folder = root / "radio" / sub
    ledger = folder / "provenance.json"
    packet_file = folder / "packets.npz"
    certificate = folder / "assembled-text.json"
    current = json.loads(certificate.read_bytes())
    original = current
    snapshot = backup / sub
    if (snapshot / "assembled-text.json").is_file():
        original = json.loads((snapshot / "assembled-text.json").read_bytes())
        if original["provenance_sha256"] != digest(snapshot / "provenance.json"):
            raise ValueError("Archived text certificate has an unverified staging ledger")
        verify_paths(snapshot / "provenance.json", ledger, root)
    sources = sorted({Path(path) for pairs in json.loads(ledger.read_bytes()).values() for path, index in pairs})
    services = {}
    for source in sources:
        if not source.is_relative_to(root / "radio") or source.name != "msc.bin" or not source.is_file():
            raise ValueError("Missing delivered native MSC evidence")
        services[source] = inspect_file(source.with_name("signalling.bits"))["fac_services"]
    rebuilt = scan_assembled_text(folder, services)
    if original["packets_sha256"] != digest(packet_file) or rebuilt["packets_sha256"] != original["packets_sha256"]:
        raise ValueError("Rebuilt text referenced a different packet archive")
    if rebuilt != dict(original, provenance_sha256=digest(ledger)):
        raise ValueError("Independent text readback changed the programme records or their timing")
    if current != rebuilt:
        if current != original or not (snapshot / "assembled-text.json").is_file():
            raise ValueError("A different certificate would be overwritten")
        with NamedTemporaryFile("w", encoding="utf8", dir=folder, delete=False) as out:
            json.dump(rebuilt, out, ensure_ascii=False, indent=2)
            out.write("\n")
        Path(out.name).replace(certificate)
    raw = (snapshot / "assembled-text.json") if (snapshot / "assembled-text.json").is_file() else certificate
    return dict(transport=sub, coherent_native_msc_files=len(sources), complete_units_checked=rebuilt["blocks_checked"],
                text_records=len(rebuilt["records"]), packets_sha256=rebuilt["packets_sha256"],
                initial_certificate_sha256=digest(raw), original_ledger_sha256=original["provenance_sha256"],
                delivered_ledger_sha256=digest(ledger), certificate_sha256=digest(certificate),
                only_ledger_digest_changed=original!=rebuilt)
