"""Pair adaptive and forced-encoder results on the same 24 source intervals."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[4]/'work/dec02-spectrum/korean-readback/bandwidth-control'
ORIGINAL_SEAL = '5ec487bea2c0cbea52978615e5a422ab416ceab6b94d15da78098d5585444248'
ORIGINAL_LEXICAL = '111ac42f9aea30ef65cb1d741c5205760915437ca1ed225266fb69553a088a22'
ORIGINAL_ACOUSTICS = 'e4da22f8f3e32ce48535650e1c6d71dc7f750d5337e6ddaa6d6ec66c48265249'
PROTOCOL = '062605c0c63db33846a28c621e4a19bd3afbf1d5f98159a8014eb553af1a11db'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'input differs: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def acoustic_rows(report, condition, items):
    out = []
    for row, item in zip(report['utterances'], items, strict=True):
        if any(row[k] != item[k] for k in ('filename','start_sample','end_sample')):
            raise ValueError('acoustic cohort or clock differs')
        values = row[condition]
        compact = {f'{arm}_vs_{ref}':values['arms'][arm]['estoi_vs_'+ref]
                   for arm in ('baseline','waveform') for ref in ('stock','clean')}
        compact['clean_vs_stock'] = values['clean_vs_stock_estoi']
        out.append(compact)
    return out


def summarize(work, receipts):
    checked(HERE/'protocol.md',PROTOCOL)
    lexical_files = (checked(HERE.parent/'lexical.json',ORIGINAL_LEXICAL),receipts/'lexical.json')
    originals = read(checked(HERE.parent/'acoustics.json',ORIGINAL_ACOUSTICS))['utterances']
    results, seals, acoust = {}, {}, {}
    original = work.parent
    for name,folder,lex in zip(('adaptive','forced'),(original,work),lexical_files):
        path = folder/'frozen.json'
        if name=='adaptive':
            checked(path,ORIGINAL_SEAL)
        seals[name] = s = read(path)
        if name=='forced' and s['protocol_sha256']!=PROTOCOL:
            raise ValueError('wrong treatment provenance')
        results[name] = read(lex)
        if results[name]['waveform_seal_sha256']!=digest(path):
            raise ValueError('lexical scores do not refer to this WAV seal')
    if seals['adaptive']['utterances']!=seals['forced']['utterances'] or seals['adaptive']['files']['clean']['sha256']!=seals['forced']['files']['clean']['sha256']:
        raise ValueError('utterance, clock or clean source differs')
    audio_file = receipts/'audio.json'
    report = read(audio_file)
    if report['prior_seal_sha256']!=ORIGINAL_SEAL or report['new_seal_sha256']!=digest(work/'frozen.json'):
        raise ValueError('acoustic scorer used different waves')
    for name,condition in [('adaptive','native'),('forced','forced')]:
        acoust[name] = acoustic_rows(report,condition,seals[name]['utterances'])
    for values,old in zip(acoust['adaptive'],originals,strict=True):
        for arm in ('waveform','baseline','clean'):
            np.testing.assert_allclose(values[f'{arm}_vs_stock'],old['arms'][arm]['estoi'],rtol=0,atol=1e-12)
    n = len(acoust['adaptive'])
    if n != 24:
        raise ValueError('incomplete paired sample')
    # One common draw of utterance indices for all paired statistics.
    draws = np.random.default_rng(2026120224).integers(0,n,(10000,n))
    effect, summary = {}, {}
    for key in acoust['adaptive'][0]:
        old,new = (np.array([i[key] for i in acoust[a]]) for a in ('adaptive','forced'))
        delta = new-old
        effect[key] = dict(median_paired_change=float(np.median(delta)),improved=int((delta>0).sum()),
                           percentile_95=np.percentile(np.median(delta[draws],axis=1),[2.5,97.5]).tolist())
        summary[key] = {a:dict(median=float(np.median(x)),minimum=float(x.min()),maximum=float(x.max()),
                               at_or_above_060=int((x>=.60).sum())) for a,x in [('adaptive',old),('forced',new)]}
    evidence = {}
    for arm in results['adaptive']['aggregate']:
        by = {}
        for variant in ('adaptive','forced'):
            by[variant] = rows = [x['arms'][arm]['matched'] for x in results[variant]['utterances']]
            if any(a['reference_words_sha256']!=b['reference_words_sha256'] for a,b in
                   zip(results['adaptive']['utterances'],results[variant]['utterances'],strict=True)):
                raise ValueError('scored transcripts do not pair')
        den = np.array([r['reference_words'] for r in by['adaptive']])
        delta = np.array([b['exact_ordered_words']-a['exact_ordered_words'] for a,b in zip(by['adaptive'],by['forced'],strict=True)])
        dist = delta[draws].sum(axis=1)/den[draws].sum(axis=1)
        evidence[arm] = {a:{k:{z:t[k][z] for z in ('exact_ordered_words','reference_words','three_or_more','edits',
                        'reference_characters','character_error_rate','maximum_contiguous_syllables','utterances_with_exact_word')}
                        for k in ('matched','rotated')} for a,t in ((v,results[v]['aggregate'][arm]) for v in by)}
        evidence[arm].update(ordered_word_recall_change=float(delta.sum()/den.sum()),percentile_95=np.percentile(dist,[2.5,97.5]).tolist())
    return dict(protocol_sha256=PROTOCOL,source_sha256=digest(Path(__file__)),original_seal_sha256=ORIGINAL_SEAL,
                new_seal_sha256=digest(work/'frozen.json'),acoustics_sha256=digest(audio_file),lexical_sha256=[digest(p) for p in lexical_files],
                estimated_duration_s=seals['forced']['samples']/32000,source_duration_s=sum(
                    (r['end_sample']-r['start_sample'])/32000 for r in seals['forced']['utterances']),
                resampling=dict(unit='paired utterance',draws=len(draws),seed=2026120224),
                primary_reference='respective complete stock decoder',common_reference='identical source clean.wav',
                estoi=summary,paired_estoi=effect,lexical=evidence,
                utterances=[dict(index=i,start_sample=u['start_sample'],end_sample=u['end_sample'],
                                 adaptive=acoust['adaptive'][i],forced=acoust['forced'][i])
                            for i,u in enumerate(seals['forced']['utterances'])])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--output',type=Path,default=HERE/'result.json')
    p.add_argument('--receipts',type=Path,default=HERE,help='directory containing forced-arm audio.json and lexical.json')
    args = p.parse_args()
    report = summarize(args.work,args.receipts)
    with args.output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')
