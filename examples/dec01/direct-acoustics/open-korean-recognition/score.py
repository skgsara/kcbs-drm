"""Compare continuous offline Korean ASR with the manual word tier at fixed 30-second intervals."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'korean-word-rf'))
import prepare_words as word_study


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def hangul(text):
    return ''.join(re.findall('[가-힣]', unicodedata.normalize('NFC', text)))


def distance(a, b):
    # Standard Levenshtein distance with one row of working memory.
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j-1] + (x != y)))
        previous = row
    return previous[-1]


def annotations(grid):
    tiers = [t for t in re.split(r'item \[\d+\]:', grid.decode('utf-16'))
             if 'name = "pWord.ortho."' in t and re.search(r'text = "[가-힣]+"', t)]
    if len(tiers) != 1:
        raise ValueError('expected one manual Hangul word tier')
    pattern = r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^\"]*)"'
    words = re.findall(pattern, tiers[0])
    if len(words) != int(re.search(r'intervals: size = (\d+)', tiers[0])[1]):
        raise ValueError('could not parse all word intervals')
    references = [''] * 8
    exclude = []
    for begin, end, token in words:
        lo, hi = float(begin), float(end)
        if lo >= 240:
            break
        if token.startswith('<') and token.endswith('>') and token != '<SIL>':
            exclude.append((lo, min(hi, 240)))
        center = (lo + hi) / 2
        if center < 240 and not token.startswith('<'):
            references[int(center // 30)] += hangul(token)
    return references, exclude


def measure(tokens, references, exclude, shift):
    bins = [[] for _ in references]
    for begin, end, token in tokens:
        center = ((begin + end) / 2 + shift) % 240
        if not any(lo <= center < hi for lo, hi in exclude):
            bins[int(center // 30)].append((center, hangul(token)))
    hypotheses = [''.join(token for _, token in sorted(words)) for words in bins]
    errors = [distance(ref, hyp) for ref, hyp in zip(references, hypotheses, strict=True)]
    return dict(reference_characters=sum(map(len, references)), recognized_characters=sum(map(len, hypotheses)),
                edits=sum(errors), edits_by_bin=errors)


def run(path):
    data = json.loads(path.read_bytes())
    if data['recognizer_sha256'] != digest(HERE / 'recognize.py') or data['protocol_sha256'] != digest(HERE / 'protocol.md'):
        raise ValueError('recognition or protocol differs')
    labels = word_study.stock.load_labels(word_study.CORPUS)
    rows = {}
    for person, info in data['speakers'].items():
        label, = [v for k,v in labels.items() if k[:3] == person]
        ref, exclude = annotations(label)
        arms = {k:measure(v['tokens'], ref, exclude, 0) for k,v in info['arms'].items()}
        arms['calibrated_shifted_120s'] = measure(info['arms']['calibrated']['tokens'], ref, exclude, 120)
        rows[person] = dict(arms=arms, excluded_seconds=sum(hi-lo for lo, hi in exclude),
                            reference_by_bin=[len(s) for s in ref], input_iq_sha256=info['input_iq_sha256'],
                            reference_tier_sha256=sha256(label).hexdigest(),
                            audio_sha256={k:v['wave_sha256'] for k,v in info['arms'].items()})
    total = {}
    for key in next(iter(rows.values()))['arms']:
        pooled = {k:sum(v['arms'][key][k] for v in rows.values()) for k in ['reference_characters','recognized_characters','edits']}
        total[key] = dict(**pooled, character_error_rate=pooled['edits'] / pooled['reference_characters'])
    b = data['broadcast']
    air = {}
    for first, other in [('57', '95'), ('95', '57')]:
        hyp = ''.join(hangul(w) for _,_,w in b['drm'][first])
        ref = ''.join(hangul(w) for _,_,w in b['am'][first])
        mismatch = ''.join(hangul(w) for _,_,w in b['am'][other])
        air[first] = dict(drm_chars=len(hyp), am_chars=len(ref), edits_vs_am=distance(ref, hyp),
                          other_interval_am_chars=len(mismatch), edits_vs_other_am=distance(mismatch, hyp),
                          drm_hypothesis_sha256=sha256(hyp.encode()).hexdigest(), am_hypothesis_sha256=sha256(ref.encode()).hexdigest())
    return dict(protocol_sha256=data['protocol_sha256'], asr_model_sha256=data['asr_model_sha256'],
                recognition_sha256=data['recognizer_sha256'], scoring_sha256=digest(Path(__file__)), asr_version='0.3.45',
                speakers=rows, aggregate=total, broadcast=air, delivered_drm_sha256=b['delivered_drm_sha256'], am_sha256=b['am_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recognition', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = run(args.recognition)
    with args.output.open('x') as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + '\n')
