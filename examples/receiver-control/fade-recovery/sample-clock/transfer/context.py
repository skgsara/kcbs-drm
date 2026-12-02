"""Verify the previously published nominal centered IQ and strongest Daegu union."""
from pathlib import Path

from survey import HERE, TRANSFER, FIELD, digest, read, write


def main():
    inputs=read(HERE/"inputs.json")["sources"]
    clock=read(HERE/"results.json")
    name,=clock["qualified_early_guard_ppm"]
    original=inputs[name]
    source=Path(name).stem
    prior=read(TRANSFER/"results.json")["files"][source]
    replay=read(TRANSFER/"runtime-replay.json")["files"][source]
    work=FIELD/"fade-recovery/narrow-lines/transfer"/source
    center=digest(work/"centered.wav")
    assert original["sha256"]==prior["survey"]["sha256"]==replay["iq_sha256"]
    assert center==prior["survey"]["centered_sha256"]==replay["centered_sha256"]
    actual={}
    previous=prior["verified"]["comprehensive"]["combined"]
    transport=work/"comprehensive-filter-union/transport"
    for file,pin in previous["hashes"].items():
        actual[file]=digest(transport/file)
        assert actual[file]==pin
    assert read(work/"verified.json")==prior["verified"]
    write(HERE/"context.json",dict(code=digest(Path(__file__)),rf_results=digest(HERE/"results.json"),
        historical_summary=digest(TRANSFER/"results.json"),centered_runtime_replay=digest(TRANSFER/"runtime-replay.json"),
        original=original["sha256"],centered=center,centered_translation_hz=prior["survey"]["subtracted_hz"],
        centered_clipped_components=prior["survey"]["centering_clipped_components"],nominal_union=previous,
        transport_path=str(transport.relative_to(FIELD)),checked_archive_hashes=actual))


if __name__=="__main__":
    main()
