"""Blind Korean ASR for three sealed direct-spectrum treatments and two pinned prior controls."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import multiprocessing
from pathlib import Path

import soundfile as sf

HERE = Path(__file__).resolve().parent
OLD_PATH = HERE.parents[1] / 'neural-vocoder/recognition/broadcast.py'
spec = importlib.util.spec_from_file_location('prior_vocos_broadcast', OLD_PATH)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
PROTOCOL = '0f9fcef2fb2f1914d66414a8829841b237c40dbd3b7fc5fec70149f4680f8bba'
ACOUSTIC = 'd7bb7bcb031c05679d7f5269a6c912eacbff55c4ef70eeacd01b2efbda6f03ff'
OLD_SCORER = 'eaa1582aa81aa8a951df57196711c8d2c29c402b1870a1c6bf1289c861d9d6d8'
OLD_DELIVERY = '52427896e52a201fc24e92c77e39af4b3505937cddef15d255d28a98f8f28ab6'
OLD_RESULT = '6297c7a00b8830ae5f40561b7e6077b73efada8dbf07dc71954a34bb4bbc2701'
NEW = ('static','candidate','shuffled')
ALL = ('released','prior',*NEW)
OLD_WORK = prior.WORK / 'neural-vocoder/recognition'
WORK = prior.WORK / 'vocoder-spectrum'
READ = prior.readback


def inputs(seal):
    READ.check(HERE/'protocol.md', PROTOCOL)
    READ.check(HERE.parent/'protocol.md', ACOUSTIC)
    READ.check(OLD_PATH, OLD_SCORER)
    manifest = READ.read(seal)
    if manifest['protocol_sha256'] != ACOUSTIC or manifest['baseline_seal_sha256'] != OLD_DELIVERY:
        raise ValueError('different acoustic experiment or baseline')
    before = prior.load_pinned(OLD_WORK.parent/'sealed.json', OLD_DELIVERY)['sources']['nov28']['files']
    current = manifest['sources']['nov28']['files']
    if current['prior']['sha256'] != before['vocos']['sha256']:
        raise ValueError('previously frozen Vocos waveform differs')
    files = {name:current[name] for name in ('prior', *NEW)}
    files['released'] = before['source']
    jobs = {}
    for name in ALL:
        row = files[name]
        path = READ.check(READ.ROOT/row['path'], row['sha256'])
        info = sf.info(path)
        if (info.frames, info.samplerate, info.channels, info.subtype, row['samples']) != (
                prior.SAMPLES, prior.RATE, 1, 'PCM_16', prior.SAMPLES):
            raise ValueError('different complete broadcast PCM clock')
        jobs[name] = (name, path, row['sha256'])
    return jobs


def recognize_one(job):
    # Import this wrapper in a fresh interpreter for each arm. The previous experiment
    # used the same two passages in the same order and reset Kaldi on the second.
    return prior.listen(job)


def freeze(seal, output):
    jobs = inputs(seal)
    prior.model_check(READ.MODEL)
    former = prior.load_pinned(OLD_WORK/'broadcast-tokens.json', prior.ORIGINAL_DRM_SEAL)
    if (former['protocol_sha256'] != prior.PROTOCOL or former['delivery_sha256'] != OLD_DELIVERY
            or former['model_sha256'] != prior.ZIP_SHA or former['recognizer_sha256'] != READ.RECOGNIZER):
        raise ValueError('different recognizer or old token provenance')
    arms = {}
    for name, old_name in (('released','source'),('prior','vocos')):
        item = former['arms'][old_name]
        if item['wav_sha256'] != jobs[name][2]:
            raise ValueError('cannot reuse ASR from a different WAV')
        arms[name] = item
    with ProcessPoolExecutor(max_workers=3, max_tasks_per_child=1, mp_context=multiprocessing.get_context('spawn')) as pool:
        arms.update(dict(pool.map(recognize_one,(jobs[name] for name in NEW))))
    READ.save(output,dict(protocol_sha256=PROTOCOL, delivery_sha256=prior.digest(seal),
         code_sha256=prior.digest(Path(__file__)), prior_code_sha256=OLD_SCORER, model_sha256=prior.ZIP_SHA,
         prior_tokens_sha256=prior.ORIGINAL_DRM_SEAL, reused_arms={'released':'source','prior':'vocos'}, arms=arms))


def score(seal, token_file, kss_tokens):
    jobs = inputs(seal)
    doc = READ.read(token_file)
    kss = READ.read(kss_tokens)
    if (doc['protocol_sha256'] != PROTOCOL or kss['protocol_sha256'] != PROTOCOL
            or doc['delivery_sha256'] != prior.digest(seal) or kss['delivery_sha256'] != doc['delivery_sha256']
            or doc['code_sha256'] != prior.digest(Path(__file__)) or doc['model_sha256'] != prior.ZIP_SHA
            or set(doc['arms']) != set(ALL)):
        raise ValueError('different or incomplete hypothesis seals')
    for name, item in doc['arms'].items():
        if item['wav_sha256'] != jobs[name][2] or set(item['passages']) != {'57','95'}:
            raise ValueError('missing or different broadcast passage')
        for row in item['passages'].values():
            if row['token_count'] != len(row['tokens']) or READ.hashed_json(row['tokens']) != row['timed_tokens_sha256']:
                raise ValueError('recognition token seal differs')

    reference, _, timing = prior.reference_controls()
    from score import distance, hangul
    historic = prior.load_pinned(OLD_PATH.parent/'broadcast-result.json', OLD_RESULT)
    results = {}
    for name, record in doc['arms'].items():
        results[name] = dict(wav_sha256=record['wav_sha256'], passages={})
        for start, other in zip(prior.STARTS, reversed(prior.STARTS), strict=True):
            key = str(start)
            row = record['passages'][key]
            words = prior.ordered_words(row['tokens'], hangul)
            shift = prior.ordered_words(row['tokens'], hangul, half_shift=True)
            measures = dict(correct=READ.compare(reference[key], words, distance),
                    swapped_am=READ.compare(reference[str(other)], words, distance),
                    half_shifted_drm=READ.compare(reference[key], shift, distance),
                    timed_tokens_sha256=row['timed_tokens_sha256'], hangul_sha256=prior.text_digest(words),
                    half_shifted_hangul_sha256=prior.text_digest(shift), am_hangul_sha256=prior.text_digest(reference[key]))
            results[name]['passages'][key] = measures
    for name, old_name in (('released','source'),('prior','vocos')):
        if results[name] != historic['arms'][old_name]:
            raise ValueError('prior reference comparison did not reproduce exactly')
    gates = {}
    for start in prior.STARTS:
        key = str(start)
        trial = results['candidate']['passages'][key]
        gates[key] = {n:prior.better(trial['correct'], results[n]['passages'][key]['correct'])
                      for n in ('released','prior','static','shuffled')}
        for control in ('swapped_am','half_shifted_drm'):
            gates[key][control] = prior.better(trial['correct'],trial[control])
    return dict(protocol_sha256=PROTOCOL, acoustic_protocol_sha256=ACOUSTIC, code_sha256=doc['code_sha256'],
                delivery_sha256=doc['delivery_sha256'], asr_model_sha256=prior.ZIP_SHA, asr_version='0.3.45',
                asr_code_sha256=READ.RECOGNIZER, token_seal_sha256=prior.digest(token_file),
                kss_token_seal_sha256=prior.digest(kss_tokens), old_sealed_broadcast_tokens_sha256=prior.ORIGINAL_DRM_SEAL,
                old_scores_sha256=OLD_RESULT, matched_old_scores=True, old_timing_sha256=prior.TIMING,
                am_wav_sha256=timing['am_sha256'], am_minus_drm_seconds=-5.26-326/12800,
                broadcast_iq_sha256=timing['programme_iq_sha256'], drm_intervals_seconds=[[s,s+19] for s in prior.STARTS],
                arms=results, strict_matched_improvement_by_passage=gates,
                corroborated_new_recognizer_agreement=all(all(v.values()) for v in gates.values()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seal',type=Path,default=WORK/'sealed.json')
    sub = p.add_subparsers(dest='action',required=True)
    sub.add_parser('recognize').add_argument('output',type=Path)
    scoring = sub.add_parser('score')
    scoring.add_argument('tokens',type=Path)
    scoring.add_argument('kss_tokens',type=Path)
    scoring.add_argument('output',type=Path)
    a = p.parse_args()
    if a.action == 'recognize':
        freeze(a.seal,a.output)
    else:
        READ.save(a.output,score(a.seal,a.tokens,a.kss_tokens))
