"""Apply the preregistered two-corpus word and acoustic criteria to sealed oracle scores."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARTS = ('coarse12','fine12','coarse24','fine24','low','mid','high')
PROTOCOL = '59d263c92cbe1f6b8d97c38cb67ebcf582357bda4aebb93263639bfb03357665'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def summarize(folder):
    if digest(HERE/'protocol.md')!=PROTOCOL:
        raise ValueError('different registered targets')
    sound = load(folder/'acoustic.json')
    data,gates = {},{}
    source_hashes = {'acoustic':digest(folder/'acoustic.json')}
    for cohort,total_words in [('kss',181),('fleurs',345)]:
        path = folder/('result-'+cohort+'.json')
        source_hashes[cohort] = digest(path)
        recognized = load(path)
        if (sound['protocol_sha256']!=PROTOCOL or recognized['protocol_sha256']!=PROTOCOL
                or recognized['delivery_sha256']!=sound['seal_sha256']):
            raise ValueError('recognition or acoustic inputs are different')
        observed = recognized['arms']
        acoust = sound['sources'][cohort]
        compact = {}
        for arm,row in observed.items():
            true,*wrong = row['rotations']
            if true['shift']!=0 or true['reference_words']!=total_words or len(wrong)!=(31 if cohort=='kss' else 23):
                raise ValueError('incomplete transcript comparisons')
            r = dict(exact_words=true['exact_ordered_words'],reference_words=total_words,syllable_edits=true['edits'],
               reference_syllables=true['reference_characters'],recall=true['exact_ordered_words']/total_words,
               cer=true['character_error_rate'],reaches_three_syllables=true['three_or_more'],
               wrong_max_words=max(i['exact_ordered_words'] for i in wrong),wrong_min_edits=min(i['edits'] for i in wrong))
            if arm in acoust['arms']:
                audio = acoust['arms'][arm]
                r.update(median_estoi=audio['median_estoi_vs_stock'],n_060=audio['reached_060_vs_stock'],
                         median_estoi_vs_clean=audio['median_estoi_vs_clean'],median_rms_db_vs_stock=audio['median_rms_db_vs_stock'])
            compact[arm] = r
        base,upper = (compact[a]['exact_words'] for a in ('predicted','full'))
        outcomes = {}
        for arm in (*PARTS,'full'):
            row,shuffle = compact[arm],compact[arm+'_shuffle']
            acoustic_change = acoust['paired_estoi_differences'][arm]['predicted']['stock']
            criteria = dict(gained_five_percent=(row['exact_words']-base)/total_words>=.05,
                      correct_better_than_shuffled=row['exact_words']>shuffle['exact_words'] and row['syllable_edits']<shuffle['syllable_edits'],
                      beats_all_wrong_transcripts=row['exact_words']>row['wrong_max_words'] and row['syllable_edits']<row['wrong_min_edits'],
                      median_paired_estoi_gain_002=acoustic_change['median']>=.02)
            outcomes[arm] = dict(criteria=criteria,passed=all(criteria.values()),
                absolute_word_gain=row['exact_words']-base,word_recall_gain=(row['exact_words']-base)/total_words,
                fraction_of_fixed_phase_word_gain=(row['exact_words']-base)/(upper-base) if upper>base else None,
                paired_estoi_change=acoustic_change)
        gates[cohort] = outcomes
        data[cohort] = compact
    replicated = [a for a in PARTS if all(gates[c][a]['passed'] for c in data)]
    return dict(protocol_sha256=PROTOCOL,source_sha256=source_hashes,playback_seal_sha256=sound['seal_sha256'],
                replicated_component_targets=replicated,arms=data,within_cohort_component_results=gates)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scores',type=Path,default=HERE);p.add_argument('--output',type=Path,default=HERE/'result.json')
    a = p.parse_args()
    result = summarize(a.scores)
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
