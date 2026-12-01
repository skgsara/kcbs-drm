"""Verify that adding adaptive filter and midpoint LSF fields preserves the prior CSV."""
import csv
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from received_acoustic_fields import export_acoustic_fields

PREVIOUS_EXPORTER = 'b449e4f:scripts/received_acoustic_fields.py'


def rows(path):
    with path.open() as stream:
        reader = csv.DictReader(stream)
        keyed = {}
        for row in reader:
            key = tuple(row[k] for k in ('counter','phase','cycle','position'))
            assert key not in keyed
            keyed[key] = row
        return reader.fieldnames, keyed


def check():
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        prior = directory/'previous.py'
        prior.write_bytes(subprocess.check_output(['git','show',PREVIOUS_EXPORTER],cwd=ROOT))
        spec = importlib.util.spec_from_file_location('previous_exporter',prior)
        previous = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(previous)
        result = dict(previous_exporter=PREVIOUS_EXPORTER, previous_exporter_sha256=sha256(prior.read_bytes()).hexdigest(),
                      current_exporter_sha256=sha256((ROOT/'scripts/received_acoustic_fields.py').read_bytes()).hexdigest())
        for band in (3205,6140):
            source = ROOT/f'work/dec01-iq/spectrum-{band}/diversity/transport/direct-slots.npz'
            old_csv, new_csv = (directory/f'{band}-{tag}.csv' for tag in ('old','new'))
            old_report = previous.export_acoustic_fields(source,old_csv)
            new_report = export_acoustic_fields(source,new_csv)
            old_columns, old = rows(old_csv)
            new_columns, new = rows(new_csv)
            assert new_columns[:len(old_columns)] == old_columns
            assert old.keys() <= new.keys()
            for key, row in old.items():
                assert row == {column:new[key][column] for column in old_columns}
            for key in new.keys() - old.keys():
                assert not any(new[key][c] for c in old_columns[6:])
            assert all(old_report['by_field'][c] == new_report['by_field'][c] for c in old_report['by_field'])
            assert old_report['by_branch'] == new_report['by_branch']
            result[str(band)] = dict(projection_sha256=sha256(source.read_bytes()).hexdigest(),
                previous_columns=len(old_columns), appended_columns=len(new_columns)-len(old_columns),
                rows_verbatim_in_previous_columns=len(old), added_rows=len(new)-len(old),
                subframes_with_direct_adaptive_excitation_filter=new_report['subframes_with_direct_adaptive_excitation_filter'],
                slots_with_direct_midpoint_lsf=new_report['slots_with_direct_midpoint_lsf'])
    return result


if __name__ == '__main__':
    Path(sys.argv[1]).write_text(json.dumps(check(),indent=2)+'\n')
