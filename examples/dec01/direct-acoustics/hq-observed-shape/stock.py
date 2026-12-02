"""Recreate two authored controls, verify ranked gains and perturb the F9 gains."""
import argparse
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess

import numpy as np

from build_observer import ROOT, TOOL
from radio import sha
from ranked import GAIN, ranks_from_words


def module(name, filename):
    spec = spec_from_file_location(name, ROOT/filename)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def execute(command, log):
    with log.open("w") as out:
        subprocess.run(command, stdout=out, stderr=subprocess.STDOUT, check=True)


def prepared(work, family):
    folder = work/family
    folder.mkdir(exist_ok=True)
    if family == "tonal":
        controls = module("shape_tones", "examples/nov28/hq-neighbors/stock/proof.py")
        _, raw = controls.tonal_input(ROOT)
        source = folder/"input.pcm"
        source.write_bytes(raw)
        opts = ["-q","-no_delay_cmp","-max_band","SWB","13200","32",source]
        execute([TOOL/"EVS_cod",*opts,folder/"authored.192"],folder/"stock-enc.log")
    else:
        controls = module("shape_ensemble", "examples/dec01/direct-acoustics/hq-observed/check.py")
        controls.generate(folder,TOOL/"EVS_cod")
        source = folder/"authored.pcm"
        opts = ["-q","-max_band","SWB","13200","32",source]
    execute([work/"build/stock-enc",*opts,folder/"seen.192"],folder/"enc.log")
    assert sha(folder/"authored.192") == sha(folder/"seen.192")
    for name, binary in [("stock", TOOL/"EVS_dec"), ("seen", work/"build/stock-dec")]:
        execute([binary,"-q","-no_delay_cmp","32",folder/"authored.192",folder/(name+".pcm")],
                folder/("dec.log" if name=="seen" else "stock-dec.log"))
    assert sha(folder/"stock.pcm") == sha(folder/"seen.pcm")
    return folder, source


def traces(path, key):
    result = {}
    for line in path.read_text().splitlines():
        p = line.split()
        if p[:1] == [key]:
            frame,bands,k,band,lo,hi = map(int,p[1:7])
            rank = bands-1-k
            row = dict(rank=rank, sort_index=k, band=band, lo=lo, hi=hi)
            if key=="E":
                row.update(index=int(p[7]), table=tuple(map(float.fromhex,p[8:10])),
                           energy=float.fromhex(p[10]), cross=float.fromhex(p[11]))
            else:
                row.update(bit=int(p[7]), index=int(p[8]), gain=float.fromhex(p[9]),
                           energy=float.fromhex(p[10]), positive=int(p[11]), negative=int(p[12]))
            assert rank not in result.setdefault(frame,{})
            result[frame][rank] = row
        elif key=="D" and p[:1]==["A"]:
            frame,k = map(int,p[1:3])
            row = next(reversed(result[frame].values()))
            assert row['sort_index'] == k
            row['after'] = float.fromhex(p[3])
    return result


def check(folder,source):
    words16 = np.fromfile(folder/"seen.192", "<u2").reshape(-1,266)
    assert np.all(words16[:,0]==0x6b21) and np.all(words16[:,1]==264)
    bits = words16[:,2:]==0x81
    assert np.all(bits | (words16[:,2:]==0x7f))
    words = np.packbits(bits,axis=1)
    enc = traces(folder/"enc.log","E")
    dec = traces(folder/"dec.log","D")
    modes = Counter()
    starts = Counter()
    cases = Counter()
    max_error = 0.
    min_positive_margin = {}
    known = np.zeros(33,bool)
    known[[0,32]]=True
    rng = np.random.default_rng(2026120411)
    for i in np.flatnonzero(np.isin(words[:,0],[248,249])):
        word = words[i]
        mode = f"{word[0]:02x}"
        pred = ranks_from_words(word,known)
        poisoned = rng.integers(0,256,33,dtype=np.uint8)
        poisoned[known] = word[known]
        assert ranks_from_words(poisoned,known) == pred
        for missing in (0,32):
            partial = known.copy()
            partial[missing] = False
            assert ranks_from_words(word,partial) is None
        modes[mode]+=1
        assert set(enc[i])==set(dec[i])==set(range(4))
        nr_positive = 0
        for rank in range(4):
            e,d = enc[i][rank], dec[i][rank]
            assert (e['band'],e['lo'],e['hi']) == (d['band'],d['lo'],d['hi'])
            table = e['table']
            shape = next(q for q,t in GAIN.items() if t==table)
            bit = d['bit']
            suffix = 263-rank-bit
            if mode=="f9":
                assert shape=="long" and suffix==4
            elif shape=="short":
                assert suffix==0
            else:
                assert 0<=suffix<=6
            if rank==3: starts[f"{mode}/{shape}/bit{bit}"]+=1
            actual = d['index']
            assert actual==e['index']==bits[i,bit] and d['gain']==table[actual]
            individual=pred['selectors'][rank]
            assert individual in (-1,actual)
            gmin,gmax=pred['gains'][rank]
            assert gmin<=d['gain']<=gmax
            cases['exact_selector_claims']+=int(individual>=0)
            cases['exact_gain_claims']+=int(gmin==gmax)
            assert e['energy']==d['energy']
            if e['energy']>0 and e['cross']>0:
                ratio=float(np.float32(e['cross'])/np.float32(e['energy']))
                midpoint=sum(table)/2
                assert actual==int(ratio>midpoint)
                if actual:
                    min_positive_margin[shape]=min(min_positive_margin.get(shape,float('inf')),ratio-midpoint)
            else:
                assert actual==0
            if actual:
                assert d['positive']+d['negative'] > 0
                cases['positive_band_with_both_coefficient_signs']+=int(d['positive']>0 and d['negative']>0)
            nr_positive+=actual
            target_energy=d['energy']*d['gain']**2
            if target_energy:
                max_error=max(max_error,abs(d['after']/target_energy-1))
            else:
                assert d['after']==0
        lo,hi=pred['positive_count']
        assert lo<=nr_positive<=hi
        cases['observed_positive_band_instances']+=nr_positive
        cases['guaranteed_positive_band_instances']+=lo
        cases['counts_strictly_narrowed']+=int(lo>0 or hi<4)
        cases['lower_endpoint_attained']+=int(nr_positive==lo)
        cases['upper_endpoint_attained']+=int(nr_positive==hi)
    assert max_error < 1e-5
    return dict(total_authored_words=len(words),eligible_words=modes,geometry=starts,checks=cases,
                min_positive_margin_above_midpoint=min_positive_margin,
                max_relative_postgain_energy_error=max_error,source_pcm_sha256=sha(source),
                stock_and_observer_g192_sha256=sha(folder/"seen.192"),
                stock_and_observer_pcm_sha256=sha(folder/"seen.pcm")), words16,dec


def perturb(folder,binary,raw,original):
    # This is an explicitly authored stock-only intervention. The receiver does not use it.
    changed=raw.copy()
    is_f9=np.packbits(raw[:,2:10]==129,axis=1)[:,0]==0xf9
    old=raw[is_f9,258:262]
    changed[is_f9,258:262]=np.where(old==129,127,129)
    assert np.count_nonzero(changed!=raw)==4*is_f9.sum()
    stream=folder/"flipped.192"
    changed.tofile(stream)
    for decoder,name in ((binary,'probe'),(TOOL/'EVS_dec','stock')):
        execute([decoder,"-q","-no_delay_cmp","32",stream,folder/(name+"-flipped.pcm")],folder/(name+"-flipped.log"))
    assert sha(folder/"stock-flipped.pcm")==sha(folder/"probe-flipped.pcm")
    other=traces(folder/"probe-flipped.log",'D')
    unchanged_energies=0
    nonzero=0
    max_relative=0.
    for i in np.flatnonzero(is_f9):
        for rank in range(4):
            a,b=original[i][rank],other[i][rank]
            assert a['index']==1-b['index']
            assert (a['lo'],a['hi'],a['bit']) == (b['lo'],b['hi'],b['bit'])
            unchanged_energies+=a['energy']==b['energy']
            if a['energy']==b['energy'] and a['after']>0:
                nonzero+=1
                max_relative=max(max_relative,abs((b['after']/a['after'])/(b['gain']/a['gain'])**2-1))
    assert unchanged_energies==4*int(is_f9.sum()) and max_relative<1e-5
    x=np.fromfile(folder/'seen.pcm','<i2').astype(float)
    y=np.fromfile(folder/'probe-flipped.pcm','<i2').astype(float)
    return dict(f9_words=int(is_f9.sum()),flipped_selectors=4*int(is_f9.sum()),
                flipped_g192_sha256=sha(stream),flipped_stock_and_observed_pcm_sha256=sha(folder/'probe-flipped.pcm'),
                identical_prefine_band_energies=int(unchanged_energies),
                nonzero_bands_with_measured_squared_gain_ratio=nonzero,max_relative_energy_ratio_error=max_relative,
                changed_pcm_samples=int(np.count_nonzero(x!=y)),total_samples=len(x),rms_pcm_delta_counts=float(np.sqrt(np.mean((y-x)**2))))


def main(work,receipt):
    if receipt.exists():
        raise FileExistsError(receipt)
    results={}
    for family in ('tonal','mixed'):
        folder,pcm=prepared(work,family)
        results[family],raw,dec=check(folder,pcm)
        if family=='tonal':
            results['intervention']=perturb(folder,work/'build/stock-dec',raw,dec)
    with receipt.open("x") as out:
        json.dump(results,out,indent=2)
        out.write("\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("working_directory",type=Path)
    p.add_argument("new_receipt",type=Path)
    a=p.parse_args()
    main(a.working_directory.resolve(),a.new_receipt)
