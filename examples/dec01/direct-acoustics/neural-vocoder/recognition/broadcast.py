"""Recognize frozen November 28 DRM playback and score it against the independent AM recognitions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from hashlib import sha256
import multiprocessing
from pathlib import Path
import sys

import soundfile as sf

HERE = Path(__file__).resolve().parent
STUDIES = HERE.parents[1]
sys.path.insert(0, str(STUDIES / 'korean-readback'))
import lexical as readback
from recognize import Model, SetLogLevel, ZIP_SHA, digest, model_check, recognize

ACOUSTIC = 'f407ebc3f8e12dde3564a99d723e0569b1a67eeed6213b5c94b8cde1d760854b'
PROTOCOL = '22004aa85963f1006d2f4c4b047593adb36fc8304bc2fd3eedcd69ec16f1e52b'
OLD_RESULT = 'b718eb7b2dbdc6b3d1115cb1a7175b31ad891936d6288c38496e38a3d115cf05'
OLD_TOKENS = 'dfe5fa90118180d795e838b320e10991a01e0fe4cbab83cb628b170fa57579b9'
OLD_TOKENS_REPLAY = '62974a9b4bbc36e2a555d1e2fb8f700d350a895022b925144794fd153d46fb12'
# Both prospective DRM recognition runs completed before the AM metadata reader was updated.
ORIGINAL_DRM_SEAL = 'a49a91f3410b0988e65f742cf0da008001a35a164714cad617575043c7d57255'
OLD_GAIN = 'a08d4021c132330c75e1c0c8803994dd340991698a05bacd050846f1b0ba7b94'
TIMING = 'f954de84c4cede4591eeed04c7fd9284b4e6f3e1c32df2d05c6d1819a3fdac3f'
WORDBASE = 'd8e723b790d28398f3dc04a0cb5db782a8d38099650323f553b343b7c97a5eaf'
STARTS = (57, 95)
ARMS = ('source', 'src', 'vocos')
RATE = 32000
SAMPLES = 14840 * 640
SECONDS = 19
WORK = readback.ROOT / 'work/dec02-spectrum'
OLD_STUDY = STUDIES / 'open-korean-recognition'
SEAL = WORK / 'neural-vocoder/sealed.json'


def load_pinned(path, pin):
    return readback.read(readback.check(path, pin))


def recordings(seal):
    readback.check(HERE / 'protocol.md', PROTOCOL)
    readback.check(HERE.parent / 'protocol.md', ACOUSTIC)
    readback.check(OLD_STUDY / 'recognize.py', readback.RECOGNIZER)
    readback.check(STUDIES / 'korean-readback/lexical.py', WORDBASE)
    manifest = readback.read(seal)
    if manifest['protocol_sha256'] != ACOUSTIC:
        raise ValueError('different acoustic protocol')
    wavs = manifest['sources']['nov28']['files']
    jobs = []
    for arm in ARMS:
        row = wavs[arm]
        path = readback.check(readback.ROOT / row['path'], row['sha256'])
        info = sf.info(path)
        if (row['samples'], info.frames, info.samplerate, info.channels, info.subtype) != (
                SAMPLES, SAMPLES, RATE, 1, 'PCM_16'):
            raise ValueError('unsealed sample count, rate, channels or PCM format')
        jobs.append((arm, path, row['sha256']))
    return jobs


def listen(job):
    arm, path, fingerprint = job
    readback.check(path, fingerprint)
    SetLogLevel(-1)
    model = Model(str(readback.MODEL))
    passages = {}
    for start in STARTS:
        wave, rate = sf.read(path, start=start * RATE, frames=SECONDS * RATE)
        if rate != RATE or len(wave) != SECONDS * RATE:
            raise ValueError('missing sealed passage')
        tokens = recognize(model, wave, rate)
        passages[str(start)] = dict(token_count=len(tokens), timed_tokens_sha256=readback.hashed_json(tokens), tokens=tokens)
    return arm, dict(wav_sha256=fingerprint, passages=passages)


def freeze(seal, output):
    jobs = recordings(seal)
    model_check(readback.MODEL)
    with ProcessPoolExecutor(max_workers=3, max_tasks_per_child=1, mp_context=multiprocessing.get_context('spawn')) as pool:
        records = dict(pool.map(listen, jobs))
    readback.save(output, dict(protocol_sha256=PROTOCOL, code_sha256=digest(Path(__file__)),
                               delivery_sha256=digest(seal), recognizer_sha256=readback.RECOGNIZER,
                               model_sha256=ZIP_SHA, arms=records))


def ordered_words(timed, normalize, half_shift=False):
    """Reorder only for the within-passage control; never split or discard a token."""
    sequence = []
    previous = Decimal(-1)
    for index, (start, end, token) in enumerate(timed):
        lo, hi = Decimal(str(start)), Decimal(str(end))
        middle = (lo + hi) / 2
        if not (lo.is_finite() and hi.is_finite() and 0 <= lo <= hi and previous <= middle < SECONDS):
            raise ValueError('invalid 19-second recognition clock')
        previous = middle
        word = normalize(token)
        if word:
            time = (middle + Decimal('9.5')) % SECONDS if half_shift else middle
            sequence.append((time, index, word))
    return [word for _, _, word in sorted(sequence)]


def text_digest(words):
    return sha256(''.join(words).encode('utf-8')).hexdigest()


def reference_controls():
    # This is the only function that accesses the independent AM hypotheses or AM waveform.
    historic = load_pinned(OLD_STUDY / 'result.json', OLD_RESULT)
    earlier = load_pinned(WORK / 'open-speech/timed-words.json', OLD_TOKENS)
    timing = load_pinned(STUDIES / 'simulcast-validation/pulse-envelope/receiver.json', TIMING)
    am = WORK / 'simulcast-validation/comparison/6100.wav'
    readback.check(am, timing['am_sha256'])
    replay = load_pinned(WORK / 'open-speech/timed-words-repeat.json', OLD_TOKENS_REPLAY)
    # The initial workflow called its source hash 'scorer_sha256'. The prior repeat
    # renamed that field and preserved every AM word and timestamp.
    if (earlier['asr_model_sha256'] != ZIP_SHA or replay['recognizer_sha256'] != readback.RECOGNIZER
            or earlier['broadcast'] != replay['broadcast']
            or earlier['broadcast']['am_sha256'] != timing['am_sha256'] or timing['delay_samples_at_12800hz'] != -326
            or sf.info(am).samplerate != 12000):
        raise ValueError('different ASR reference, timing or independent AM recording')
    from score import hangul
    reference = {}
    for start in STARTS:
        key = str(start)
        words = ordered_words(earlier['broadcast']['am'][key], hangul)
        row = historic['broadcast'][key]
        if len(''.join(words)) != row['am_chars'] or text_digest(words) != row['am_hypothesis_sha256']:
            raise ValueError('normalized AM reference differs from original recognition')
        reference[key] = words
    return reference, historic, timing


def better(candidate, comparator):
    return (candidate['edits'] < comparator['edits']
            and candidate['exact_ordered_words'] > comparator['exact_ordered_words'])


def evaluate(seal, tokens_path, kss_tokens_path):
    jobs = recordings(seal)
    tokens = readback.read(tokens_path)
    peer = readback.read(kss_tokens_path)
    if peer['protocol_sha256'] != PROTOCOL or peer['delivery_sha256'] != digest(seal) or tokens['protocol_sha256'] != PROTOCOL:
        raise ValueError('different study for broadcast or peer token seal')
    current_recognition = tokens['code_sha256'] == digest(Path(__file__))
    if not current_recognition and digest(tokens_path) != ORIGINAL_DRM_SEAL:
        raise ValueError('different recognition implementation or prospective token file')
    if (tokens['model_sha256'] != ZIP_SHA
            or tokens['recognizer_sha256'] != readback.RECOGNIZER or tokens['delivery_sha256'] != digest(seal)
            or set(tokens['arms']) != set(ARMS)):
        raise ValueError('unexpected broadcast token provenance')
    for arm, _, pin in jobs:
        value = tokens['arms'][arm]
        if value['wav_sha256'] != pin or set(value['passages']) != {str(x) for x in STARTS}:
            raise ValueError('missing broadcast input or passage')
        for row in value['passages'].values():
            if len(row['tokens']) != row['token_count'] or readback.hashed_json(row['tokens']) != row['timed_tokens_sha256']:
                raise ValueError('timed hypothesis does not match seal')

    readback.check(OLD_STUDY / 'score.py', readback.SCORER)
    from score import distance, hangul
    reference, historic, timing = reference_controls()
    rows = {}
    for arm in ARMS:
        source = tokens['arms'][arm]
        passages = {}
        for start, wrong in zip(STARTS, reversed(STARTS), strict=True):
            key = str(start)
            timed = source['passages'][key]['tokens']
            words = ordered_words(timed, hangul)
            rotated = ordered_words(timed, hangul, half_shift=True)
            passages[key] = dict(
                correct=readback.compare(reference[key], words, distance),
                swapped_am=readback.compare(reference[str(wrong)], words, distance),
                half_shifted_drm=readback.compare(reference[key], rotated, distance),
                timed_tokens_sha256=source['passages'][key]['timed_tokens_sha256'],
                hangul_sha256=text_digest(words), half_shifted_hangul_sha256=text_digest(rotated),
                am_hangul_sha256=text_digest(reference[key]),
            )
        rows[arm] = dict(wav_sha256=source['wav_sha256'], passages=passages)
    gates = {}
    for start in STARTS:
        key = str(start)
        trial = rows['vocos']['passages'][key]
        gates[key] = {name: better(trial['correct'], other) for name, other in (
            ('raw', rows['source']['passages'][key]['correct']),
            ('src', rows['src']['passages'][key]['correct']),
            ('swapped_am', trial['swapped_am']), ('half_shifted_drm', trial['half_shifted_drm']))}
    old_raw_identical = rows['source']['wav_sha256'] == historic['delivered_drm_sha256']
    if old_raw_identical:
        for key, row in rows['source']['passages'].items():
            expected = historic['broadcast'][key]
            if (row['hangul_sha256'] != expected['drm_hypothesis_sha256']
                    or row['correct']['edits'] != expected['edits_vs_am']
                    or row['swapped_am']['edits'] != expected['edits_vs_other_am']):
                raise ValueError('identical earlier raw waveform did not reproduce recognition')
    old_gain = load_pinned(OLD_STUDY / 'waveform-objective/broadcast.json', OLD_GAIN)['arms']['waveform']
    return dict(protocol_sha256=PROTOCOL, acoustic_protocol_sha256=ACOUSTIC, scorer_sha256=digest(Path(__file__)),
                acoustic_seal_sha256=digest(seal), token_seal_sha256=digest(tokens_path),
                kss_token_seal_sha256=digest(kss_tokens_path), asr_model_sha256=ZIP_SHA,
                asr_version='0.3.45', recognizer_sha256=readback.RECOGNIZER, word_scorer_sha256=WORDBASE,
                original_token_producer_sha256=tokens['code_sha256'], correct_am_token_source_sha256=OLD_TOKENS,
                am_token_replay_sha256=OLD_TOKENS_REPLAY, original_broadcast_result_sha256=OLD_RESULT,
                timing_receipt_sha256=TIMING, broadcast_iq_sha256=timing['programme_iq_sha256'],
                am_wav_sha256=timing['am_sha256'], am_minus_drm_seconds=-5.26 - 326 / 12800,
                drm_intervals_seconds=[[s, s + SECONDS] for s in STARTS], discordant_controls=['swapped AM passage', '9.5-second circular shift of DRM token midpoints'],
                prior_raw_wav_identical=old_raw_identical,
                prior_original_gain_waveform=dict(receipt_sha256=OLD_GAIN,
                    raw_wav_identical=(rows['source']['wav_sha256'] == old_gain['wav_sha256']), **old_gain),
                arms=rows, strict_matched_improvement_by_passage=gates,
                corroborated_new_recognizer_agreement=all(all(row.values()) for row in gates.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal', type=Path, default=SEAL)
    actions = parser.add_subparsers(dest='action', required=True)
    recognizer = actions.add_parser('recognize')
    recognizer.add_argument('output', type=Path)
    scorer = actions.add_parser('score')
    scorer.add_argument('tokens', type=Path)
    scorer.add_argument('kss_tokens', type=Path)
    scorer.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.action == 'recognize':
        freeze(args.seal, args.output)
    else:
        readback.save(args.output, evaluate(args.seal, args.tokens, args.kss_tokens))
