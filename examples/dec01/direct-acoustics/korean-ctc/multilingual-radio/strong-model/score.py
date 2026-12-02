"""Quantify count and timing agreement on the completed unprompted Whisper hypotheses."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
import json
from pathlib import Path
import re

from scipy.io import wavfile
import readback as study

base = study.base

def module(name, path):
    spec = spec_from_file_location(name, path)
    obj = module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def common(first, *others):
    """Match a reference occurrence once per stream within one shared 1 s span."""
    used = [set() for _ in others]
    matches = []
    for word, t in first:
        options = [[i for i,(v,u) in enumerate(seq) if i not in taken and v == word and abs(t-u) <= 1]
                   for seq, taken in zip(others, used)]
        best = None
        for choices in product(*options):
            times = [t, *(seq[i][1] for seq,i in zip(others, choices))]
            if max(times) - min(times) <= 1:
                key = (sum(abs(u-t) for u in times), choices)
                if best is None or key < best:
                    best = key
        if best is None:
            continue
        for taken, i in zip(used, best[1]):
            taken.add(i)
        matches.append((word, t))
    return matches

def count(matches):
    return dict(occurrences=len(matches), distinct_multisyllabic=len({w for w,t in matches if len(w)>=2}),
                multisyllabic_occurrences=sum(len(w)>=2 for w,_ in matches))

def read_raw(file):
    return json.loads(file.read_bytes().decode('utf8','surrogateescape'),strict=False)

def clean_seconds(tokens, seconds):
    return [(w,t) for w,t in tokens if 0<=t<seconds]

def korean_am(out, inputs):
    import onnxruntime as ort
    ac = study.HERE.parents[2]
    ctc = module('independent_am_ctc', ac/'korean-ctc/recognize.py')
    vosk = module('independent_am_vosk', ac/'open-korean-recognition/recognize.py')
    modeldir = base.FIELD/'open-speech/vosk-model-small-ko-0.22'
    vosk.model_check(modeldir)
    vosk.SetLogLevel(-1)
    recognizer = vosk.Model(str(modeldir))
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    sess = ort.InferenceSession(str(base.checked(ctc.WORK/'model.onnx',ctc.MODEL)),options,providers=['CPUExecutionProvider'])
    vocab = {i:k for k,i in study.read(base.checked(ctc.WORK/'vocab.json',ctc.VOCAB)).items()}
    refs = {}
    for a,b in study.WINDOWS:
        key = f'am-{a}'
        rate, pcm = wavfile.read(base.checked(out/(key+'.wav'), inputs['files'][key]['wav_sha256']))
        if rate != 16000 or len(pcm) != (b-a)*rate:
            raise ValueError('AM preparation changed')
        x = pcm.astype(float)/32768
        refs[a] = {}
        for model, rows in [('ctc',ctc.recognize(sess,vocab,x,rate)['words']),('vosk',vosk.recognize(recognizer,x,rate))]:
            words = [(w,(start+end)/2) for start,end,w in rows if re.fullmatch('[가-힣]+',w)]
            refs[a][model] = clean_seconds(words,b-a)
    return refs,dict(korean_ctc=ctc.MODEL,vosk=vosk.ZIP_SHA)

def run(out):
    base.checked(study.HERE/'protocol.md',study.PROTO)
    sealpath = out/'hypotheses.json'
    seal = study.read(sealpath)
    inputs = study.read(base.checked(out/'inputs.json',seal['inputs_sha256']))
    labels = {f'{prefix}-{a}' for a,b in study.WINDOWS for prefix in ('am','drm')}
    labels.update(f'drm-{a}-reverse' for a,b in study.WINDOWS)
    labels.update(('control-stock','control-drm'))
    if set(seal['files']) != labels or inputs['protocol_sha256']!=study.PROTO or seal['protocol_sha256']!=study.PROTO or seal['model_sha256']!=study.MODEL:
        raise ValueError('missing model or complete hypothesis panel')
    verified = {}
    for k, trials in seal['files'].items():
        if set(trials)!=set(study.MODES):
            raise ValueError('incomplete language controls')
        verified[k] = {lang:base.checked(out/r['file'],r['sha256']) for lang,r in trials.items()}
    streams, details, ctrl = {}, {}, {}
    for name, results in verified.items():
        period = inputs['files'][name]['seconds']
        streams[name],details[name]={},{}
        for lang,path in results.items():
            r = seal['files'][name][lang]
            raw = read_raw(path)
            items = base.timed_words(raw)
            streams[name][lang] = clean_seconds(items, period)
            details[name][lang] = dict(timed_hangul_words=len(streams[name][lang]),outside_native_span=len(items)-len(streams[name][lang]),
                                       language=r['language'],language_probability=r.get('probability'))
            if name.startswith('control-'):
                text=' '.join(j['text'] for j in raw['transcription'])
                ctrl.setdefault(name,{})[lang] = dict(literal_percent=any(w=='퍼센트가' for w,t in streams[name][lang]),
                    alphabetic_percent_stem=any('퍼센트' in w for w,t in streams[name][lang]),
                    numeric_eighty_percent=bool(re.search(r'80\s*[%％]',text)))
    korean, models = korean_am(out, inputs)
    previous = study.read(base.checked(base.WORK/'readback/result.json', '0b289ea78f082ffbbeded48171fa61de6c911244a25ccd2a0b4630e00d352fbe'))
    records = {}
    for a,b in study.WINDOWS:
        seconds=b-a
        k,drm = f'am-{a}', f'drm-{a}'
        basefile = base.WORK/'readback'/(k+'.json')
        raw_oldwords = base.timed_words(read_raw(basefile))
        oldwords = clean_seconds(raw_oldwords,seconds)
        if len(raw_oldwords) != previous['recordings'][k]['timed_word_count']:
            raise ValueError('base archived timed reference count changed')
        ref = streams[k]
        earlier = dict(base=oldwords,**korean[a])
        agreement = {}
        for kind, refwords in earlier.items():
            rotated = [(w,(t+seconds/2)%seconds) for w,t in refwords]
            agreement[kind] = dict(reference_word_count=len(refwords), same_time=count(common(ref['ko'],refwords)),
                                   half_duration_rotated=count(common(ref['ko'],rotated)))
        statuses = {}
        for lang in study.MODES:
            words = streams[drm][lang]
            wrong = streams['drm-95' if a==57 else 'drm-57'][lang]
            controls = dict(matched=words, reversed=streams[f'drm-{a}-reverse'][lang],
                            exchanged=clean_seconds(wrong,seconds),half_rotated=[(w,(t+seconds/2)%seconds) for w,t in words])
            counts = {other:count(common(ref[lang],hyp)) for other,hyp in controls.items()}
            true = counts['matched']['distinct_multisyllabic']
            statuses[lang] = dict(counts=counts,beats_wrong=all(true>val['distinct_multisyllabic'] for j,val in counts.items() if j!='matched'))
        # One alternative AM recognizer suffices, but both positions still have to be contemporaneous.
        anchors = common(ref['ko'],streams[drm]['ko'],ref['auto'],streams[drm]['auto'],[*korean[a]['ctc'],*korean[a]['vosk']])
        temporal = all(row['beats_wrong'] for row in statuses.values())
        supported = sorted({w for w,t in anchors if len(w)>=2}) if temporal else []
        records[a] = dict(seconds=seconds,am_earlier_agreement=agreement, previous_am_tokens_sha256=base.digest(basefile),
                          am_strong_forced_and_auto_time_agreement=count(common(ref['ko'],ref['auto'])),
                          archived_base_am_language=previous['recordings'][k]['unprompted_language'],
                          archived_base_am_language_probability=previous['recordings'][k]['language_probability'],
                          archived_base_drm_language=previous['recordings'][drm]['unprompted_language'],
                          archived_base_same_time=previous['matched_words'][str(a)]['matched']['occurrences'],
                          conditions=statuses, joint_timed_candidates=count(anchors),supported_words=supported,
                          passes=len(supported)>=2)
    return dict(protocol_sha256=study.PROTO, hypotheses_sha256=base.digest(sealpath), scorer_sha256=base.digest(Path(__file__)),
                model_sha256=study.MODEL, corroboration_models=models, inputs_sha256=seal['inputs_sha256'], recordings=details,
                independent_stock_and_receiver=ctrl, intervals=records, passes_both_primaries=all(records[x]['passes'] for x in (57,95)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,default=study.OUT)
    p.add_argument('--output',type=Path,default=study.HERE/'result.json')
    a=p.parse_args()
    study.save(a.output,run(a.directory))
