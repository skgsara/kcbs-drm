"""Compare absolute template-bin maps against complete stock signed spectra and output."""
from pathlib import Path
import json
import subprocess

import numpy as np

from common import DATA, HERE, ROOT, SOURCE, WORK, save, sha, source_bins

def measure(stream, known_pcm, label):
    place=WORK/label
    place.mkdir(exist_ok=True)
    (place/"fold.bin").unlink(missing_ok=True)
    observed=place/"observed.pcm"
    with (place/"trace.log").open("w") as log:
        subprocess.run([WORK/"observer","-q","-no_delay_cmp","32",stream,observed], cwd=place,
                       stdout=log,stderr=subprocess.STDOUT,check=True)
    assert sha(observed)==sha(known_pcm)
    raw=np.fromfile(stream,"<u2").reshape(-1,266)
    words=np.packbits(raw[:,2:]==0x81,axis=1)
    frames=np.flatnonzero(words[:,0]==0xf9)
    tops=[]
    offsets=set()
    counts=np.zeros((3,2),np.int64)
    groups={}
    final_mirror=np.zeros(3,np.int64)
    nonzero_balanced=0
    with (place/"fold.bin").open("rb") as source:
        for frame in frames:
            index,low,high,l0,l1=map(int,np.fromfile(source,"<i4",5))
            assert index==frame and high==312 and (l0,l1)==((words[frame,32]>>3)&1,(words[frame,32]>>2)&1)
            core=np.fromfile(source,"<f4",low)
            template,tagged,final=np.fromfile(source,"<f4",3*high).reshape(3,high)
            flags,starts,ends=np.fromfile(source,"<i2",12).reshape(3,4)
            assert starts[0]==low and ends[-1]==low+high-1
            ix=source_bins(l0,l1)
            np.testing.assert_array_equal(template,core[ix])
            np.testing.assert_array_equal(tagged,np.where(ix%2,-ix-1,ix+1))
            np.testing.assert_array_equal(template[:156],template[156:][::-1])
            energy=template.astype(float)**2
            for left,right in ((energy[:56],energy[256:]),(energy[56:156],energy[156:256])):
                assert left.sum()==right[::-1].sum()
            nonzero_balanced+=int(energy.sum()>0)
            wrong=source_bins(1-l0,1-l1)
            gs=groups.setdefault(str((l0,l1)),dict(words=0,distinct_core_indices=len(set(ix))))
            gs["words"]+=1
            for n,p in enumerate((core[ix],core[wrong])):
                active=(final!=0)&(p!=0)
                counts[n]+=[np.count_nonzero(active & (np.signbit(final)==np.signbit(p))),np.count_nonzero(active)]
            ok=(final[:156]!=0)&(final[156:][::-1]!=0)
            final_mirror+=np.array([np.sum(ok & (np.signbit(final[:156])==np.signbit(final[156:][::-1]))),ok.sum(),len(ok)])
            counts[2]+=[np.count_nonzero(template),np.count_nonzero(final)]
            tops.append(flags)
            offsets.add((low,high,*map(int,starts),*map(int,ends)))
        assert not source.read()
    assert len(offsets)==1
    geom=next(iter(offsets))
    return dict(word_count=len(frames), bins_per_word=312,stock_pcm=sha(known_pcm),observer_pcm=sha(observed),
                stream=sha(stream), group_counts=groups, pre_gain_source_equalities=312*len(frames), unique_tag_equalities=312*len(frames),
                within_word_exact_mirror_pairs=156*len(frames),nonzero_templates_with_equal_energy_halves=nonzero_balanced,
                low_bins=geom[0], high_bins=geom[1],
                band_start=geom[2:6],band_end=geom[6:], coded_override_flag_count=np.array(tops).sum(0).tolist(),
                final_nonzero_sign_matches=counts[0].tolist(),opposite_lag_final_nonzero_sign_matches=counts[1].tolist(),
                final_signed_mirror_agreement=final_mirror.tolist(), nonzero_template_and_final=counts[2].tolist())

def main():
    natural=measure(DATA/"stock/authored.192", DATA/"stock/stock.s16", "natural")
    grid=measure(DATA/"grid/visible-grid.192", DATA/"grid/stock.s16","grid")
    save(HERE/"stock.json",dict(code=sha(Path(__file__)),protocol=sha(HERE/"protocol.md"),calc=sha(HERE/"common.py"),
         build=json.loads((WORK/"build.json").read_bytes()),natural=natural,visible_grid=grid))

if __name__=="__main__":
    main()
