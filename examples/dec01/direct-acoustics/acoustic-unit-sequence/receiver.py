"""Apply the donor acoustic-state model to complete projections or a fresh KCBS IQ file."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

# The historical emission carrier imports a different module named 'model'.
unit_spec = spec_from_file_location('received_speech_unit_model', Path(__file__).with_name('model.py'))
h = module_from_spec(unit_spec)
unit_spec.loader.exec_module(h)

# Load the already checked contiguous-word reader and released signed PCM writer.
prior = h.AC / 'spectrum-trajectory'
sys.path.insert(0, str(prior))
spec = spec_from_file_location('sealed_trajectory_receiver', prior/'predict.py')
release = module_from_spec(spec)
spec.loader.exec_module(release)
ARMS = ('source', 'candidate', 'independent', 'waveform', 'shuffled', 'prior', 'fixed')


def load_model():
    h.check(h.HERE/'protocol.md', h.PROTOCOL)
    fit = h.read(h.WORK/'fit.json')
    if fit['protocol_sha256'] != h.PROTOCOL or fit['model_code_sha256'] != h.digest(Path(h.__file__)):
        raise ValueError('Acoustic model differs from donor fit')
    with np.load(h.check(h.WORK/'units.npz', fit['weights_sha256']), allow_pickle=False) as values:
        return {k: values[k] for k in values.files}, fit


def render(projection, out, m):
    coords, words = release.load_words(projection)
    pcm, source_clip, profile = release.shipped_pcm(words)
    coeff = h.analyze(pcm)
    out.mkdir(parents=True, exist_ok=False)
    files = {}
    def save(arm, x, clipped):
        wav = out/(arm+'.wav')
        wavfile.write(wav, 32000, x)
        files[arm] = dict(path=str(wav.relative_to(h.ROOT)) if wav.is_relative_to(h.ROOT) else str(wav),
                         sha256=h.digest(wav), samples=len(x), clipped=clipped,
                         rail_samples=int(np.count_nonzero((x == -32768) | (x == 32767))))
    save('source', pcm, None)
    posteriors = {}
    for arm, prob in h.infer(words, coeff, m, h.SPECTRAL_ARMS):
        correction = prob @ m['unit_residual']
        samples, clipped = h.synthesize(pcm, correction, float(m['dose']))
        save(arm, samples, clipped)
        if arm in ('candidate', 'independent', 'waveform'):
            posteriors[arm] = prob.astype('f4')
        if arm == 'candidate':
            if float(m['dose']) != 1.:
                samples, clipped = h.synthesize(pcm, correction, 1.)
            save('fixed', samples, clipped)
    posterior_file = out/'posterior.npz'
    with posterior_file.open('xb') as handle:
        np.savez_compressed(handle, **posteriors)
    return dict(words=len(words), first=int(coords[0]), last=int(coords[-1]), projection_sha256=h.digest(projection),
                shipped_profile_sha256=profile, shipped_preclip=source_clip,
                posterior_path=str(posterior_file.relative_to(h.ROOT)) if posterior_file.is_relative_to(h.ROOT) else str(posterior_file),
                posterior_sha256=h.digest(posterior_file), files=files)


def broadcast_projection(iq, out, dream):
    from receive_drm_iq import assemble, kcbs_identity, native_pass, offline_dream, save_packet_projection
    native = out/'native'
    native.mkdir(parents=True, exist_ok=False)
    executable = offline_dream(dream)
    _, report = native_pass(iq, native, executable, 'wiener', 1)
    if not kcbs_identity(report['services']):
        raise ValueError('KCBS A00002 was not identified')
    report.update(assemble([native/'rf/msc.bin'], native))
    projection = native/'transport/direct-slots.npz'
    save_packet_projection(native/'transport/packets.npz', projection)
    report.update(iq_sha256=h.digest(iq), dream_sha256=h.digest(executable))
    return projection, report


def forecast():
    m, fit = load_model()
    previous = h.read(h.check(h.FIELD/'spectrum-trajectory/sealed.json', h.BASE))['sources']
    records, sources = {}, {}
    for name, old in previous.items():
        if name == 'nov28':
            p, radio = broadcast_projection(h.FIELD/'simulcast-validation/6140-iq.wav', h.WORK/'receive',
                                           h.ROOT/'work/dream-clear-control/dream')
        elif name == 'kss':
            p = h.FIELD/'kss-readback-labelled/programme-slots.npz'
        elif name == 'fleurs':
            p = h.FIELD/'korean-readback/bandwidth-control/a/programme-slots.npz'
        else:
            p = h.FIELD/'speaker-diversity/holdouts'/name/'projected.npz'
        row = render(h.check(p, old['projection_sha256']), h.WORK/'out'/name, m)
        if row['files']['source']['sha256'] != old['shipped_wav_sha256'] or row['words'] != old['words']:
            raise ValueError(f'Released signed audio changed for {name}')
        sources[name] = row.pop('files')
        records[name] = row
        print('Sealed', name, flush=True)
    h.write(h.WORK/'forecasts.json', dict(protocol_sha256=h.PROTOCOL, renderer_sha256=h.digest(Path(__file__)),
            fit_sha256=h.digest(h.WORK/'fit.json'), weights_sha256=fit['weights_sha256'], prior_forecasts_sha256=h.BASE,
            sources=sources, receiver=records, nov28_demodulation=radio))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('forecast')
    radio = actions.add_parser('iq')
    radio.add_argument('iq', type=Path)
    radio.add_argument('output', type=Path)
    radio.add_argument('--dream', type=Path, default=h.ROOT/'work/dream-clear-control/dream')
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        if args.action == 'forecast':
            forecast()
        else:
            model, fit = load_model()
            directory = args.output.resolve()
            p, reception = broadcast_projection(args.iq.resolve(), directory, args.dream)
            row = render(p, directory/'output', model)
            h.write(directory/'report.json', dict(protocol_sha256=h.PROTOCOL, model_sha256=fit['weights_sha256'],
                    reception=reception, estimates=row))
