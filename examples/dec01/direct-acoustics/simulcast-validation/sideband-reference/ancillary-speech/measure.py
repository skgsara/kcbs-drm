"""Count automatic timed lexical agreement on three further November 28 DRM/AM intervals."""
from hashlib import file_digest,sha256
from itertools import product
import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

import numpy as np
from scipy.io import wavfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
AC=HERE.parents[2]
PARENT=HERE.parent
BASE=ROOT/'work/dec02-spectrum/simulcast-validation'
OUT=BASE/'sideband-reference/ancillary-speech'
PROTO='80e2b31d2865ad19167916770b7d99a2b04c1289c58ddb7afd73f2802b5ee82a'
TIMING='1992d10a72be3bf953c4ecbbf9614bee8eced7d8dbdd9a8e6d16e9b5df056f03'
RF='faf283bffc390ca6887381387c9bf78f42d0bd8b73ed7cc2a4ed558b8b0ad46d'
WAV='b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4'
FROZEN='2ddf965b43aaa1eaa454e5e50a7c1bc1e44e455cfc589978f2c8492d2ef7907d'
WINDOWS=((38,51,114),(54,57,152),(76,95,171))
OFFSET=-5.26-326/12800
ARMS=('ordered','rotated','wrong')
sys.path.insert(0,str(AC/'open-korean-recognition'))


def digest(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def checked(path,pin):
    if digest(path)!=pin:raise ValueError(f'Changed file: {path}')
    return path


def read(path):return json.loads(path.read_bytes())


def save(path,obj):
    with path.open('x') as f:
        json.dump(obj,f,indent=2,allow_nan=False)
        f.write('\n')


def word_hash(x):return sha256(x.encode('utf8')).hexdigest()


def common():
    checked(HERE/'protocol.md',PROTO)
    prior=read(checked(PARENT/'results.json',TIMING))
    known={tuple(r['drm_seconds']):r for r in prior['windows']}
    if not prior['required_control_gate'] or not all(known[a,b]['timing_pass'] for a,b,_ in WINDOWS):
        raise ValueError('Source timing does not qualify')
    if prior['am_minus_drm_seconds']!=OFFSET:
        raise ValueError('Source timing mismatch')
    return prior


def freeze(stream):
    # A separate process for each side starts the recognizer from its public initialization.
    import recognize
    checked(AC/'open-korean-recognition/recognize.py','f03e2a8166953c25ba274ce6481a762cfa33007ec1c70a68888f0f9f21697d68')
    prior=common()
    m=ROOT/'work/dec02-spectrum/open-speech/vosk-model-small-ko-0.22'
    recognize.SetLogLevel(-1)
    recognize.model_check(m)
    model=recognize.Model(str(m))
    if stream=='drm':
        r=BASE/'receiver-waveform/estimated-speech'
        published=read(r/'report.json')['files'][0]
        if published['received_ranges']!=[[0,14840]] or published['silence_samples'] or published['first_slot']!=0:
            raise ValueError('DRM did not receive the contiguous 14,840 words')
        rate,pcm=wavfile.read(checked(r/published['file'],WAV))
        if rate!=32000 or len(pcm)!=14840*640:raise ValueError('DRM frame mismatch')
        raw=pcm.astype(float)/32768.
        starts=[(a,b,'matched',a) for a,b,_ in WINDOWS]
    else:
        drm=read(OUT/'vosk-drm.json')
        if drm['protocol_sha256']!=PROTO or drm['mode']!='drm':raise ValueError('Missing prior DRM freeze')
        meta=read(checked(PARENT/'rf.json',RF))
        if meta['reference_sha256']!=FROZEN or prior['frozen_reference_sha256']!=FROZEN:
            raise ValueError('reference identity differs')
        raw=np.load(checked(BASE/'sideband-reference/reference.npy',FROZEN),allow_pickle=False)
        rate=12000
        starts=[(a,b,key,o) for a,b,n in WINDOWS for key,o in [('matched',a),('wrong',n)]]
    outcomes={}
    for a,b,key,o in starts:
        duration=b-a
        if stream=='am':
            # Sample the independent 12 kHz AM on its native clock with the fixed fractional shift.
            loc=(o+OFFSET)*rate+np.arange(duration*rate)
            sound=np.interp(loc,np.arange(len(raw)),raw)
        else:sound=raw[a*rate:b*rate]
        if len(sound)!=duration*rate:raise ValueError('incomplete passage')
        hyp=recognize.recognize(model,sound,rate)
        records=[]
        for begin,end,s in hyp:
            z=unicodedata.normalize('NFC',s)
            if not re.fullmatch('[가-힣]+',z):continue
            mid=(begin+end)/2
            if not 0<=mid<duration:raise ValueError('word midpoint outside passage')
            records.append(dict(begin=begin,end=end,mid=mid,sha256=word_hash(z),syllables=len(z),
                                characters=[word_hash(c) for c in z]))
        outcomes.setdefault(str(a),{})[key]=dict(tokens=records,prediction_sha256=sha256(
            json.dumps(hyp,ensure_ascii=False,separators=(',',':')).encode()).hexdigest(),
            pcm_f64le_sha256=sha256(sound.astype('<f8').tobytes()).hexdigest(),
            source_clock_seconds=o+(OFFSET if stream=='am' else 0),duration=duration)
    save(OUT/('vosk-'+stream+'.json'),dict(protocol_sha256=PROTO,mode=stream,
         input_sha256=FROZEN if stream=='am' else WAV,model_zip_sha256=recognize.ZIP_SHA,
         drm_seal_sha256=digest(OUT/'vosk-drm.json') if stream=='am' else None,passages=outcomes))


def timed(streams,minimum=1):
    # Longest non-reusing, order-preserving sequence of identical tokens across all streams.
    candidates=[]
    for i,t in enumerate(streams[0]):
        if t['syllables']<minimum:continue
        inds=[[i]]+[[j for j,u in enumerate(other) if u['sha256']==t['sha256']
                      and abs(t['mid']-u['mid'])<=.5] for other in streams[1:]]
        for indices in product(*inds):
            mid=[s[j]['mid'] for s,j in zip(streams,indices)]
            if max(mid)-min(mid)<=.5:candidates.append((indices,t['sha256']))
    candidates.sort()
    best=[]
    for indices,word in candidates:
        choices=[chain for prior,chain in best if all(a<b for a,b in zip(prior,indices))]
        chain=max(choices,key=len,default=())+(word,)
        best.append((indices,chain))
    return max([chain for _,chain in best],key=len,default=())


def rotate(s,duration):
    return sorted([dict(t,mid=(t['mid']+duration/2)%duration) for t in s],key=lambda t:t['mid'])


def compare(drm,am):
    d=[t['sha256'] for t in drm];a=[t['sha256'] for t in am]
    def lcs(a,b):
        row=[0]*(len(b)+1)
        for x in a:
            nxt=[0]
            for j,y in enumerate(b):
                nxt.append(row[j]+1 if x==y else max(nxt[-1],row[j+1]))
            row=nxt
        return row[-1]
    left=[c for t in drm for c in t['characters']];right=[c for t in am for c in t['characters']]
    edits=list(range(len(right)+1));common=[0]*(len(right)+1);longest=0
    for i,c in enumerate(left):
        row=[i+1];matches=[0]
        for j,k in enumerate(right):
            row.append(min(edits[j+1]+1,row[-1]+1,edits[j]+(c!=k)))
            matches.append(common[j]+1 if c==k else 0)
        longest=max(longest,max(matches));edits=row;common=matches
    many=timed([drm,am],2);all_words=timed([drm,am])
    return dict(drm_words=len(d),am_words=len(a),am_syllables=len(right),drm_syllables=len(left),
                exact_ordered_words=lcs(d,a),character_edits=edits[-1],maximum_consecutive_syllables=longest,
                timed_all_words=len(all_words),timed_two_or_more_syllables=len(many),
                timed_two_or_more_distinct=len(set(many)))


def score():
    common();waves={};rows={};eligible_types=set();eligible_passages=0
    sources={}
    for engine in ('vosk','ctc'):
        waves[engine]={}
        for part in ('drm','am'):
            p=OUT/(engine+'-'+part+'.json');j=read(p);waves[engine][part]=j['passages']
            sources[p.name]=digest(p)
            if j['protocol_sha256']!=PROTO:raise ValueError('Different word census registration')
    if read(OUT/'vosk-am.json')['drm_seal_sha256']!=sources['vosk-drm.json']:
        raise ValueError('Vosk DRM hypotheses changed after AM inference')
    ctc=read(OUT/'ctc-result.json')
    if ctc['drm_seal_sha256']!=sources['ctc-drm.json'] or ctc['am_seal_sha256']!=sources['ctc-am.json']:
        raise ValueError('CTC recognition records differ from independent scoring')
    for a,b,_ in WINDOWS:
        v,c=waves['vosk'],waves['ctc']
        def streams(engine,key):
            d=engine['drm'][str(a)]['matched']['tokens']
            r=engine['am'][str(a)]['wrong' if key=='wrong' else 'matched']['tokens']
            return [rotate(d,b-a) if key=='rotated' else d,r]
        measured={key:compare(*streams(v,key)) for key in ARMS}
        def passes(group):
            return (group['ordered']['timed_two_or_more_syllables']>=1 and
                    all(group['ordered'][m]>group[n][m] for m in ('timed_all_words','timed_two_or_more_syllables')
                        for n in ('rotated','wrong')))
        ccounts={key:dict(timed_all_words=len(timed(streams(c,key))),
                          timed_two_or_more_syllables=len(timed(streams(c,key),2))) for key in ARMS}
        four={key:timed(streams(v,key)+streams(c,key),2) for key in ARMS}
        adequate=passes(measured) and passes(ccounts) and all(len(four['ordered'])>len(four[k]) for k in ('wrong','rotated'))
        if adequate:eligible_types.update(four['ordered']);eligible_passages+=1
        rows[str(a)]=dict(seconds=[a,b],vosk=measured,ctc_timed=ccounts,vosk_gate=passes(measured),
                          ctc_gate=passes(ccounts),four_way_counts={k:len(w) for k,w in four.items()},
                          four_way_distinct={k:len(set(w)) for k,w in four.items()},both_pass_and_four_way=adequate)
    save(OUT/'results.json',dict(protocol_sha256=PROTO,measurement_code_sha256=digest(Path(__file__)),
         earlier_timing_sha256=TIMING,model_and_signal_seals=sources,am_minus_drm_seconds=OFFSET,
         windows=rows,distinct_qualifying_types=len(eligible_types),qualifying_passages=eligible_passages,
         passes=len(eligible_types)>=2 and eligible_passages>=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('drm','am','score'));p.add_argument('--out',type=Path,default=OUT)
    a=p.parse_args();OUT=a.out;OUT.mkdir(exist_ok=True,parents=True)
    if a.action=='score':score()
    else:freeze(a.action)
