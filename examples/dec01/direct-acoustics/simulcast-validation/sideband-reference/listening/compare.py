"""Replay the independent AM sidebands, time the two recognizers and export listening pairs."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy.io import wavfile
from scipy.signal import hilbert
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[2]
ROOT = ACOUSTICS.parents[2]
FIELD = ROOT / 'work/dec02-spectrum'
RADIO = FIELD / 'simulcast-validation'
WINDOWS = ((57, 76), (95, 114), (6, 12))
REFERENCE_PIN = '2ddf965b43aaa1eaa454e5e50a7c1bc1e44e455cfc589978f2c8492d2ef7907d'
SOURCE_PIN = 'b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'


def module(name, path):
    spec = spec_from_file_location(name, path)
    obj = module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


am = module('am_demod', HERE.parent / 'receive_am.py')
quality = module('pcm_quality', HERE.parents[1] / 'extended/check_pcm.py')
ctc = module('korean_ctc', ACOUSTICS / 'korean-ctc/recognize.py')
vosk = module('vosk_recognizer', ACOUSTICS / 'open-korean-recognition/recognize.py')


def sidebands():
    src = ctc.checked(RADIO / '6100-12k.cf32', am.IQ)
    iq = np.fromfile(src, '<c8')
    base = iq * np.exp((2j*np.pi*54/am.FS)*np.arange(len(iq)))
    carrier = am.filt(base, 12, 'lowpass')
    audio = am.filt(base*np.conj(carrier)/np.maximum(abs(carrier), 1e-30), (70, 5200), 'bandpass')
    imag = hilbert(audio.imag).imag
    upper, lower = audio.real-imag, audio.real+imag
    # Use the published IQ-only guard-band weights and verify the complete reference before scoring.
    weights = ctc.read(RADIO / 'sideband-reference/rf.json')['upper_weight_by_am_second']
    smooth = np.interp(np.arange(len(iq)), am.FS*(np.arange(len(weights))+.5), weights)
    weighted = am.filt(smooth*upper+(1-smooth)*lower, (100, 3400), 'bandpass')
    serialized = BytesIO()
    np.save(serialized, weighted.astype('<f8'), allow_pickle=False)
    if sha256(serialized.getvalue()).hexdigest() != REFERENCE_PIN:
        raise ValueError('weighted reference differs from independent receiver')
    return {'upper': am.filt(upper, (100, 3400), 'bandpass'),
            'lower': am.filt(lower, (100, 3400), 'bandpass'), 'weighted': weighted}


def aligned(samples, start, length):
    positions = start*12000 - 63120 - 326*15/16 + np.arange(length)*(3/8)
    lo, hi = int(np.floor(positions[0])), int(np.ceil(positions[-1]))+1
    return np.interp(positions, np.arange(lo, hi), samples[lo:hi])


def words(rows):
    return [(word, (lo+hi)/2) for lo, hi, word in rows if word and word.isalpha() and '[UNK]' not in word]


def common(*streams):
    """One-to-one same-word matches anchored to the first stream, including their full time span."""
    available = [set(range(len(seq))) for seq in streams[1:]]
    result = []
    for word, time in streams[0]:
        cells = []
        for seq, free in zip(streams[1:], available):
            candidates = [i for i in free if seq[i][0] == word and abs(seq[i][1]-time) <= 1]
            if not candidates:
                break
            cells.append(min(candidates, key=lambda i: (abs(seq[i][1]-time), i)))
        if len(cells) != len(available):
            continue
        times = [time] + [seq[i][1] for seq,i in zip(streams[1:],cells)]
        if max(times)-min(times) <= 1:
            for i, free in zip(cells, available):
                free.remove(i)
            result.append((word, float(np.mean(times))))
    return result


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    branches = sidebands()
    source = ctc.checked(RADIO / 'receiver-waveform/estimated-speech/estimate-001.wav', SOURCE_PIN)
    rate, full = wavfile.read(source)
    if rate != 32000 or full.dtype != np.int16 or full.shape != (9_497_600,):
        raise ValueError('unexpected receiver waveform')
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(ctc.checked(ctc.WORK/'model.onnx', ctc.MODEL)), opts, providers=['CPUExecutionProvider'])
    vocab = {i:s for s,i in ctc.read(ctc.checked(ctc.WORK/'vocab.json', ctc.VOCAB)).items()}
    model_dir = FIELD/'open-speech/vosk-model-small-ko-0.22'
    vosk.model_check(model_dir)
    vosk.SetLogLevel(-1)
    decoder = vosk.Model(str(model_dir))
    rows, all_words = {}, {}
    for start, end in WINDOWS:
        duration = end-start
        segment = full[start*rate:end*rate]
        drift = {k: aligned(v, start, len(segment)) for k,v in branches.items()}
        raw = {'drm': segment.astype(float)/32768, **drift}
        transcripts = {}
        for key in ('drm','upper','lower'):
            transcripts[key] = [words(ctc.recognize(session, vocab, raw[key], rate)['words']),
                                words(vosk.recognize(decoder, raw[key], rate))]
        ref_streams = transcripts['upper'] + transcripts['lower']
        all_words[start] = (ref_streams, transcripts['drm'])
        score = {key:quality.waveform_quality(segment, v, start*50, 0, -326) for key,v in branches.items()}
        side = {a+'_given_'+b:quality.waveform_quality(raw[a], branches[b], start*50, 0, -326)
                for a,b in [('upper','lower'),('lower','upper')]}
        gain = min(np.sqrt(np.mean(raw['drm']**2)/np.mean(raw['weighted']**2)), .95/np.max(abs(raw['weighted'])))
        right = np.rint(32768*gain*raw['weighted']).astype('<i2')
        mono, stereo = out/f'6140-only-{start}-{end}.wav', out/f'6140-left-6100-right-{start}-{end}.wav'
        wavfile.write(mono, rate, segment)
        wavfile.write(stereo, rate, np.column_stack((segment,right)))
        if not (np.array_equal(wavfile.read(stereo)[1][:,0],segment) and np.array_equal(wavfile.read(mono)[1],segment)):
            raise ValueError('listening export changed the receiver waveform')
        rows[start] = dict(duration_seconds=duration, drm_against_reference=score, between_sidebands=side,
                           reference_four_way_words=len(common(*ref_streams)),
                           transcript_lengths={k:list(map(len,v)) for k,v in transcripts.items()},
                           right_listening_gain=gain, mono_sha256=ctc.digest(mono),stereo_sha256=ctc.digest(stereo))
    for start, end in WINDOWS:
        refs, drm = all_words[start]
        duration = end-start
        other = 95 if start == 57 else 57
        other_drm = [[(word,t) for word,t in stream if t < duration] for stream in all_words[other][1]]
        rotated = [[(word,(t+duration/2)%duration) for word,t in stream] for stream in drm]
        for kind, tested in [('matched',drm),('exchanged',other_drm),('half_rotation',rotated)]:
            hits = common(*refs,*tested)
            rows[start][kind] = {'occurrences':len(hits),'distinct':len({w for w,t in hits})}
    data = dict(protocol_sha256=ctc.digest(HERE/'protocol.md'), script_sha256=ctc.digest(Path(__file__)),
                drm_wave_sha256=SOURCE_PIN, am_iq_sha256=am.IQ, reconstructed_weighted_npy_sha256=REFERENCE_PIN,
                vosk_model_sha256=vosk.ZIP_SHA, ctc_model_sha256=ctc.MODEL, ctc_vocab_sha256=ctc.VOCAB,
                clock_am_minus_drm_seconds=am.DELTA, passages=rows)
    ctc.save(out/'result.json',data)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('new_output_directory',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().new_output_directory)
