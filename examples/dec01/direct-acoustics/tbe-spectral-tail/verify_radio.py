"""Check all final-octet CSV values and preserve prior columns on the broadcast archive."""
import argparse
from collections import Counter
import csv
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'
sys.path.insert(0,str(ROOT/'scripts'))
from received_acoustic_fields import export_acoustic_fields

COLS=('shb_fourth_spacing_index_low_bit','shb_fifth_spacing_index','shb_fifth_spacing_cycles_per_sample',
      'shb_mirror_offset_index','shb_mirror_offset_cycles_per_sample','shb_grid_index')
COORDS=('counter','phase','cycle','position')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def check(projection, earlier, target):
    with np.load(projection,allow_pickle=False) as archive:
        ticks, words, mask=(archive[n] for n in ('ticks','direct_octets','direct_octet_mask'))
    valid=mask[:,:,0] & mask[:,:,32] & np.isin(words[:,:,0]&0xfc,(0x50,0x58,0x98))
    count=int(valid.sum())
    row_index={int(t):i for i,t in enumerate(ticks)}
    prefix_count=0
    added=0
    first_shb_evidence=0
    old_rows=0
    highest_count=0
    by_mode=Counter()
    by_grid=Counter()
    observed_values=set()
    with earlier.open(newline='') as f, target.open(newline='') as g:
        old=csv.DictReader(f)
        new=csv.DictReader(g)
        if new.fieldnames!=[*old.fieldnames,*COLS,"shb_tenth_quantized_lsf_cycles_per_sample"]:
            raise ValueError('old columns changed or new fields reordered')
        original=next(old,None)
        for entry in new:
            coord=tuple(int(entry[c]) for c in COORDS)
            row=row_index[3*coord[0]+coord[1]]
            slot=4*coord[2]+coord[3]-1
            if original is not None and coord==tuple(int(original[c]) for c in COORDS):
                if any(entry[key]!=original[key] for key in old.fieldnames):
                    raise ValueError('prior CSV values changed')
                original=next(old,None)
                old_rows+=1
            else:
                added+=1
                if any(entry[key] for key in old.fieldnames[6:]):
                    raise ValueError('additional row has other acoustic values')
            eligible = mask[row,slot,0] and (int(words[row,slot,0]) & 0xfc) in (0x50,0x58,0x98)
            fixed = eligible and mask[row,slot,30] and (int(words[row,slot,30]) & 1)
            field = entry['shb_tenth_quantized_lsf_cycles_per_sample']
            if bool(fixed)!=bool(field):
                raise ValueError('wrong post-spacing LSF coverage')
            highest_count+=int(bool(field))
            if not valid[row,slot]:
                if any(entry[key] for key in COLS):
                    raise ValueError('reported an unsupported field')
                continue
            byte=int(words[row,slot,32])
            gathered=(int(entry[COLS[0]])<<7)|(int(entry[COLS[1]])<<4)|(int(entry[COLS[3]])<<2)|int(entry[COLS[5]])
            if gathered!=byte:
                raise ValueError('transmitted octet differs')
            if all(not entry[k] for k in ('shb_first_prototype_lsf_index','shb_shape_index','shb_frame_gain_index')):
                first_shb_evidence+=1
            prefix_count+=1
            observed_values.add(byte)
            by_mode[entry['branch']]+=1
            by_grid[entry[COLS[5]]]+=1
        if original is not None or count!=prefix_count:
            raise ValueError('incomplete archived output')
    return dict(projection_sha256=digest(projection),previous_csv_sha256=digest(earlier),current_csv_sha256=digest(target),
                prior_rows_identical=old_rows,added_tail_only_rows=added,observed_mode_slots=int(mask[:,:,0].sum()),
                slots_with_tail=count,exact_tenth_lsf_slots=highest_count,first_shb_evidence_slots=first_shb_evidence,distinct_final_octets=len(observed_values),by_mode=by_mode,grid_indices=by_grid)


def run(out):
    rows={}
    for name in ('3205-waveform','6140-waveform'):
        for view in ('transport','diversity/transport'):
            base=FIELD/'receiver'/name/view
            with TemporaryDirectory() as directory:
                target=Path(directory)/'acoustic-fields.csv'
                export_acoustic_fields(base/'direct-slots.npz',target)
                rows[name+'/'+view]=check(base/'direct-slots.npz',base/'acoustic-fields.csv',target)
    radio=FIELD/'tbe-spectral-tail/radio-final'
    old=FIELD/'simulcast-validation/receiver-waveform'
    # Both receivers independently demodulate this same broadcast IQ.
    a=radio/'transport/direct-slots.npz'
    if digest(a)!=digest(old/'transport/direct-slots.npz'):
        raise ValueError('received projection changed')
    rows['raw_6140']=check(a,old/'transport/acoustic-fields.csv',radio/'transport/acoustic-fields.csv')
    wav=radio/'estimated-speech/estimate-001.wav'
    expected='b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'
    if digest(wav)!=expected or digest(old/'estimated-speech/estimate-001.wav')!=expected:
        raise ValueError('released signed waveform changed')
    report=json.loads((radio/'report.json').read_bytes())
    result=dict(protocol_sha256=digest(HERE/'protocol.md'),script_sha256=digest(Path(__file__)),
                raw_iq_sha256=digest(FIELD/'simulcast-validation/6140-12k.cf32'),raw_wave_sha256=expected,
                raw_pairs=report['consumed_sample_pairs'],sources=rows)
    with out.open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('new_output',type=Path)
    run(p.parse_args().new_output)
