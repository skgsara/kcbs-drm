"""Check both listening WAVs against the native clock of each original attached IQ."""
import argparse
import json
from pathlib import Path

from verify import HERE, check_reception, digest, load


def run(directory):
    earlier = HERE.parent/'estimated-speech/waveform-replays.json'
    data = load(earlier)
    result = {}
    for station in ('3205','6140'):
        published = data[station]
        folder = directory/('original-'+station)
        record = check_reception(folder,published['source_sha256'],published['sample_pairs'],published['direct_slots'])
        if (record['projection_sha256']!=published['projection_sha256']
                or record['speech']['silence_samples']!=published['silence_samples']
                or record['contiguous_ranges']!=published['files'][0]['supported_runs']):
            raise ValueError('Different native projection or listening timeline')
        report = load(folder/'report.json')
        record['full_report_sha256'] = digest(folder/'report.json')
        record['radio_report_sha256'] = digest(folder/'radio/report.json')
        record['model_hashes'] = {name:{k:v for k,v in report[name].items() if k.endswith('_sha256')}
                                  for name in ('speech','music')}
        result[station] = record
    return dict(ordinary_reception_comparator=digest(earlier),single_iq_receptions=result)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    a.output.write_text(json.dumps(run(a.root),indent=2,allow_nan=False)+'\n')
