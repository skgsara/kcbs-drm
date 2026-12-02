"""Calculate complete raw day-wide Hamming profiles in bounded FFT blocks."""
import argparse
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft

from queries import AC, HERE, OLD, OUT, PROTOCOL, fp, raw, read, save
from score import hamming

PREVIOUS = AC/"music-donor-spectrum/artist-diversity/half-hop"
BACK = "2e76dc047ed971bdb0a5b6e25fefef5ca4b1bb68c0f3524654d569ca72180b9a"
SHA1 = "a21b03968841e09ff0b9260b2c47acc975ab8e51"
ARCHIVE = OUT.parent/"kcbs2.2026-11-15.04_15_01.complete.m4a"
BLOCK = 8192


def profiles(reference,queries):
    maximum = max(map(len,queries.values()))
    fft_size = next_fast_len(BLOCK+2*maximum-2)
    qfft = {k:rfft(fp.signed_bits(q)[::-1].T,fft_size,axis=1) for k,q in queries.items()}
    outputs = {k:np.empty(len(reference)-len(q)+1,dtype=np.uint16) for k,q in queries.items()}
    for lo in range(0,max(map(len,outputs.values())),BLOCK):
        part = reference[lo:lo+BLOCK+maximum-1]
        shared = rfft(fp.signed_bits(part).T,fft_size,axis=1)
        for k,q in queries.items():
            count = min(BLOCK,len(outputs[k])-lo)
            if count <= 0:
                continue
            corr = irfft(np.sum(shared*qfft[k],axis=0),fft_size)[len(q)-1:len(q)-1+count]
            rounded = np.rint((32*len(q)-corr)/2)
            if np.max(np.abs((32*len(q)-corr)/2-rounded)) >= .25:
                raise ValueError("FFT integer Hamming distance is ambiguous")
            outputs[k][lo:lo+count] = rounded
    return outputs


def control():
    qseal = read(HERE/"queries.json")
    fp.checked(HERE/"queries.npz",qseal["arrays"])
    prior = read(fp.checked(PREVIOUS/"fingerprint-results.json",BACK))["panels"]
    q_info = read(PREVIOUS/"fingerprint-queries.json")
    old = read(OLD/"solo/catalogue.json")
    with np.load(fp.checked(fp.OUT/"solo/catalogue.npz",old["fingerprints"])) as z:
        refs = dict(z)
    group = ("nov19-duet","primary","first-half","second-half")
    with np.load(fp.checked(fp.FIELD/"music-artist-diversity/half-hop/fingerprints/queries.npz",q_info["arrays"])) as z:
        qs = {k:z[k] for k in group}
    results = {k:[] for k in group}
    for name,ref in refs.items():
        use = {k:q for k,q in qs.items() if len(q)<=len(ref)}
        if not use:
            continue
        scans = profiles(ref,use)
        for k, q in use.items():
            d = scans[k]
            np.testing.assert_array_equal(d,hamming(q,ref))
            i = int(d.argmin())
            results[k].append((int(d[i]),name,i,len(d)))
    step = qseal["clock"]["step_seconds"]
    receipt = {}
    for k, found in results.items():
        d,name,ix,_ = min(found)
        ref = prior[k]["iq"]["best"]
        assert d == ref["differing_bits"] and name == ref["track"] and abs(ix*step-prior[k]["target_seconds"])<=.5
        receipt[k] = dict(best_track=name,seconds=ix*step,differing_bits=d,bits=len(qs[k])*32,
                          bit_error=d/(len(qs[k])*32),integer_placements_checked=sum(row[3] for row in found))
    save(HERE/"control.json",dict(protocol=PROTOCOL,query_seal=fp.digest(HERE/"queries.json"),registered_prior=BACK,
                                 clock=qseal["clock"],code=fp.digest(Path(__file__)),controls=receipt))


def scan():
    tested=read(HERE/"control.json")
    fp.checked(Path(__file__),tested["code"])
    qseal=read(fp.checked(HERE/"queries.json",tested["query_seal"]))
    assert qseal["protocol"] == PROTOCOL and qseal["clock"] == fp.clock()
    if ARCHIVE.stat().st_size != 654799392 or fp.digest(ARCHIVE,"sha1")!=SHA1:
        raise ValueError("Full original media size or catalogue SHA-1 differs")
    OUT.mkdir(exist_ok=True)
    ref=fp.fingerprint(path=ARCHIVE)
    step=fp.clock()["step_seconds"]
    if abs(len(ref)*step-81754.24)>4:
        raise ValueError("Unexpected fingerprint duration")
    np.save(OUT/"daily-codes.npy",ref,allow_pickle=False)
    with np.load(fp.checked(HERE/"queries.npz",qseal["arrays"])) as z:
        curves=profiles(ref,dict(z))
    np.savez(OUT/"profiles.npz",**curves)
    save(HERE/"profile-seal.json",dict(protocol=PROTOCOL,query_seal=tested["query_seal"],control=fp.digest(HERE/"control.json"),
             archive_sha1=SHA1,archive_sha256=fp.digest(ARCHIVE),duration_seconds=81754.24,codes=len(ref),frames=raw(ref),
             daily_codes=fp.digest(OUT/"daily-codes.npy"),profiles=fp.digest(OUT/"profiles.npz"),code=fp.digest(Path(__file__))))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("control","scan"))
    args=p.parse_args()
    fp.checked(HERE/"protocol.md",PROTOCOL)
    (control if args.stage=="control" else scan)()
