"""Score the sealed IQ-only words and signed PCM on the prescribed archive clock."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import pystoi
import soundfile as sf
from pystoi import stoi

from clean_words import (HERE, IQ_SEAL, PIN, ARCHIVE_START, DURATION, NATIVE_START, OTHER_HOUR,
                         RATE, archive, check, previous)
from lexical import READERS, eligible, stats

SHIFTS = (-10,-5,5,10)


def reference(row):
    pools = {}
    for method in READERS:
        records = []
        for word in row["tokens"][method]:
            start,end,raw = word[:3]
            text = stats.clean(raw)
            if start>=.25 and end<=DURATION-.25 and start<=end and len(text)>=2 and (method!="vosk" or word[3]>=.70):
                records.append((text, (start+end)/2))
        pools[method]=records
    return pools


def indexed(rows, name, shifts=None):
    shifts = shifts or {}
    return {name+m:stats.index([(w,(t+shifts.get(m,0))%DURATION) for w,t in rows[m]],0,DURATION,0)
            for m in READERS}


def corroborate(*sources):
    items = {k:v for source in sources for k,v in source.items()}
    return stats.match(items,[list(items)])


def comparisons(pools, native, offset=0):
    a = indexed(pools,"archive_")
    b = indexed(native,"iq_",dict.fromkeys(READERS,offset))
    same = {m: corroborate({m:a["archive_"+m]},{"iq":b["iq_"+m]}) for m in READERS}
    return dict(four_readers=corroborate(a,b),same_reader=same)


def lexical_scores(hyp):
    raw,_,signed = eligible("iq")
    assert hyp["signed_iq_word_seal"]==IQ_SEAL and signed["models"]==hyp["models"]
    native = {m:[(w,t-NATIVE_START) for w,t in raw[m] if NATIVE_START<=t<NATIVE_START+DURATION] for m in READERS}
    matched,other = [reference(hyp["arms"][key]) for key in ("matched","other_hour")]
    ref = corroborate(indexed(matched,"archive_"))
    false = {str(s):corroborate(indexed(matched,"archive_",{"vosk":s})) for s in SHIFTS}
    evidence = {w for w,t in ref}
    positive = (len(evidence)>=2 and all(len(evidence)>len({w for w,t in records}) for records in false.values())
                and all(any(begin<=t<begin+8 for w,t in ref) for begin in (0,8)))
    aligned = comparisons(matched,native)
    controls = {str(s):comparisons(matched,native,s) for s in SHIFTS}
    controls["other_hour"] = comparisons(other,native)
    false_words = {w for comparison in controls.values() for w,t in comparison["four_readers"]}
    accepted = sorted({w for w,t in aligned["four_readers"]}-false_words)
    return dict(clock_of_reported_words="seconds after article 60",eligible_iq=native,
                eligible_archive=matched,eligible_other_hour=other,archive_two_readers=ref,
                other_hour_two_readers=corroborate(indexed(other,"archive_")),archive_false_clocks=false,
                archive_speech_yardstick_pass=positive,iq_to_archive=aligned,iq_to_archive_controls=controls,
                verified_distinct_iq_words=accepted)


def metric_report(iq, path, hyp, words):
    wave,rate=sf.read(path,dtype="int16")
    assert rate==RATE
    native=np.zeros(len(wave)//640,dtype=bool)
    for first, length in iq["received_ranges"]:
        native[first:first+length]=True
    contexts={}
    for off in (0,*SHIFTS,OTHER_HOUR):
        contexts[off]=archive(ARCHIVE_START+off,DURATION)
        if off in (0,OTHER_HOUR):
            arm = "matched" if off==0 else "other_hour"
            assert sha256(contexts[off].tobytes()).hexdigest()==hyp["arms"][arm]["float64_mono_32k"]
    results = []
    for relative in (0,8):
        first = round((NATIVE_START+relative)*50)
        supported = native[first:first+400]
        query = wave[first*640:(first+400)*640]
        assert len(query)==RATE*8 and not np.any(query.reshape(400,640)[~supported])
        scores={}
        for offset,record in contexts.items():
            clip = record[relative*RATE:(relative+8)*RATE]
            # pystoi adds machine-epsilon dither during row and column normalization.
            np.random.seed(20261202+relative//8)
            scores[str(offset)] = float(stoi(clip,query.astype(float)/32768,RATE,extended=True))
        wrong = max(sc for key,sc in scores.items() if key!="0")
        coverage = int(np.count_nonzero(supported))
        results.append(dict(article_s=[60+relative,68+relative],native_first_word_offset=first,
                            native_s=[NATIVE_START+relative,NATIVE_START+relative+8],
                            archive_s=[ARCHIVE_START+relative,ARCHIVE_START+relative+8],
                            received_slots=coverage,total_slots=400,received_samples=coverage*640,
                            total_samples=len(query),signed_block_pcm_sha256=sha256(query.astype("<i2").tobytes()).hexdigest(),
                            extended_stoi_by_reference_displacement_s=scores,maximum_control=wrong,
                            exceeds_all_controls=scores["0"]>wrong,validated_speech_quality=bool(
                                words["archive_speech_yardstick_pass"] and coverage>=360 and scores["0"]>wrong)))
    return results


def main():
    iq,path = check()
    hp = HERE/"clean-hypotheses.json"
    hyp = previous.read(hp)
    assert hyp["code"]==previous.digest(HERE/"clean_words.py") and hyp["protocol"]==PIN
    words=lexical_scores(hyp)
    metrics=metric_report(iq,path,hyp,words)
    previous.save(HERE/"results.json",dict(code=previous.digest(Path(__file__)),protocol=PIN,
                  clean_reference_readers=previous.digest(hp),native_iq_seal=IQ_SEAL,source_wav=iq["source"],
                  pystoi_version=pystoi.__version__,block_dither_seeds=[20261202,20261203],lexical=words,quality=metrics))


if __name__=="__main__":
    main()
