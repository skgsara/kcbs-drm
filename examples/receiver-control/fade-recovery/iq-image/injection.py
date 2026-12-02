"""Measure the sensitivity of the frozen detector in the two actual RF noise backgrounds."""
from survey import HERE, evaluate, inventory, observations, raw, save, sha


def main():
    inputs = {}
    for name, path, pin in inventory():
        if not name.startswith("original-"):
            continue
        assert sha(path) == pin
        case = {}
        for coefficient in (.04 + .03j, .16 + .12j):
            rate, _, batches = raw(path)
            mixed = ((index, signal + coefficient * signal.conj()) for index, signal in batches)
            fit = evaluate(*observations(rate, mixed))
            case[str(abs(coefficient))] = dict(planted_real=coefficient.real, planted_imag=coefficient.imag,
                                               measurement=fit)
        inputs[name] = dict(iq_sha256=pin, injections=case)
    save(HERE / "injections.json", dict(verifier_sha256=sha(HERE / "injection.py"), inputs=inputs))


if __name__ == "__main__":
    main()
