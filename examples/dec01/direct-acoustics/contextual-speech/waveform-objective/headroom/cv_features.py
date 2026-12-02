"""Extract the original Korean model states from the eight sealed receiver PCM streams."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
SPEC = spec_from_file_location('context_encoder', HERE.parent.parent / 'features.py')
encoder = module_from_spec(SPEC)
SPEC.loader.exec_module(encoder)
WORK = encoder.OUT / 'waveform-objective/headroom'
REGISTRY = encoder.FIELD / 'broadband-korean/donor-waveforms/registry.json'
REGISTRY_SHA = '075c83cad3fbe82930c6234be6b831e1fba434817e2d1304cea9368fa054ad73'
GRAPH_SHA = 'b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63'


def main():
    encoder.ctc.checked(encoder.GRAPH, GRAPH_SHA)
    rows = encoder.ctc.read(encoder.ctc.checked(REGISTRY, REGISTRY_SHA))['speakers']
    if len(rows) != 8:
        raise ValueError('Expected eight registered speakers')
    features = WORK / 'features'
    features.mkdir(parents=True, exist_ok=True)
    session = encoder.session()
    projection = np.random.default_rng(2026120279).normal(0, 1/16, (1024, 256)).astype('f4')
    output = {}
    for name, row in rows.items():
        wav = encoder.ctc.checked(encoder.ROOT / row['waveform'], row['waveform_sha256'])
        rate, pcm = wavfile.read(wav, mmap=True)
        assert rate == 32000 and pcm.dtype == np.int16 and len(pcm) == row['programme_samples']
        state = encoder.projected_features(session, pcm, projection)
        path = features / (name + '.npy')
        with path.open('xb') as out:
            np.save(out, state, allow_pickle=False)
        output[name] = dict(path=str(path.relative_to(encoder.ROOT)), features_sha256=encoder.ctc.digest(path),
                            waves=row['waveform'], wav_sha256=row['waveform_sha256'], states=len(state), samples=len(pcm))
        print(name, state.shape, flush=True)
    encoder.ctc.save(WORK / 'cv-features.json', dict(input_sha256=REGISTRY_SHA, graph_sha256=GRAPH_SHA, sources=output))


if __name__ == '__main__':
    main()
