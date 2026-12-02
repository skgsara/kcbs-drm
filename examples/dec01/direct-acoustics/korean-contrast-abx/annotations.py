"""Inventory strictly word-internal Seoul phoneme contrasts using only transcription labels."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FIELD=ROOT/'work/dec02-spectrum'
LABEL=ROOT/'work/dec01-iq/seoul-speech/label.tgz'
LABEL_SHA='63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b'
HOLD_SHA='e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
DONOR_SHA='e24dc5ea2fbfe14e04f633c686f216b4d5ccbe62462180376d06ac2da4b0c852'
PHONE_GROUPS={
    'vowel':'aa vv ee ii xx oo uu ya yv ye yo yu wa wv we wi xi',
    'nasal':'nn mm ng','lateral':'ll','stop':'k0 kk kh p0 pp ph t0 tt th',
    'affricate':'c0 cc ch','fricative':'s0 ss hh'}
MANNER={p:m for m,ps in PHONE_GROUPS.items() for p in ps.split()}
VOWELS=set(PHONE_GROUPS['vowel'].split())
HANGUL=re.compile('[가-힣]+')
INTERVAL=re.compile(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"')
RATE=32000


def digest(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def checked(path,pin):
    if digest(path)!=pin:raise ValueError(f'Provenance differs at {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


@dataclass(frozen=True)
class Token:
    speaker:str
    phone_index:int
    word_index:int
    word:str
    spoken:str
    left:str
    phone:str
    right:str
    trip_start:int
    start:int
    end:int
    trip_end:int
    word_start:int
    word_end:int
    source_seconds:tuple
    syllable_position:str
    spoken_syllable:str
    spoken_final_jamo:str
    neutralized_coda:str

    @property
    def key(self):
        return f'{self.speaker}.{self.phone_index}'

    @property
    def duration(self):
        return self.end-self.start

    @property
    def context(self):
        return self.left,self.right

    @property
    def frames(self):
        return self.end//640-(self.start+639)//640

    @property
    def trip_duration(self):
        return self.trip_end-self.trip_start


def metadata():
    hroot=FIELD/'speaker-diversity/holdouts'
    h=read(checked(hroot/'manifest.json',HOLD_SHA))
    registration=read(checked(hroot/'registration.json',h['registration_sha256']))
    if registration['source_seconds_half_open']!=[0,60]:raise ValueError('Held-out span differs')
    donors=FIELD/'acoustic-posterior/donors'
    d=read(checked(donors/'manifest.json',DONOR_SHA))
    sources={}
    for s in h['speakers']:
        m=read(checked(hroot/s/'manifest.json',h['receipts'][s]))
        sources[s]=(m['recording'],'heldout',60)
    for s in d['speakers']:
        row=d['blocks'][s+'/part-0']
        m=read(checked(donors/row['manifest'],row['sha256']))
        if m['source_seconds']!=[0,240] or s in sources:raise ValueError('Unexpected donor span/overlap')
        sources[s]=(m['recording'],'donor',240)
    if len(sources)!=24:raise ValueError('Different speaker panel')
    return sources


def textgrid(raw):
    tiers=defaultdict(list)
    clock=[]
    for part in re.split(r'item \[\d+\]:',raw.decode('utf-16'))[1:]:
        name=re.search(r'name = "([^"]+)"',part)[1]
        if name not in ('phoneme','pWord.prono.','pWord.ortho.'):continue
        records=INTERVAL.findall(part)
        if len(records)!=int(re.search(r'intervals: size = (\d+)',part)[1]):
            raise ValueError('Unsupported interval label')
        if name=='phoneme':clock=[(x,y) for x,y,_ in records]
        tiers[name].append([(round(float(x)*RATE),round(float(y)*RATE),z) for x,y,z in records])
    def hangul(name):
        options=[v for v in tiers[name] if any(HANGUL.fullmatch(x[2]) for x in v)]
        if len(options)!=1:raise ValueError(f'Ambiguous Hangul {name}')
        return options[0]
    if len(tiers['phoneme'])!=1:raise ValueError('Ambiguous phoneme tier')
    roman=[v for v in tiers['pWord.prono.'] if not any(HANGUL.fullmatch(x[2]) for x in v)]
    if len(roman)!=1:raise ValueError('Ambiguous romanized spoken tier')
    return tiers['phoneme'][0],hangul('pWord.prono.'),hangul('pWord.ortho.'),roman[0],clock


# Korean syllable-final Jamo in Unicode composition order. Neutralization is
# the conventional seven-way Korean syllable-final category, used descriptively.
FINALS=('',*'ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ')
CODAS={'ㄱ':'k0','ㄲ':'k0','ㅋ':'k0','ㄴ':'nn','ㄷ':'t0','ㅅ':'t0','ㅆ':'t0',
       'ㅈ':'t0','ㅊ':'t0','ㅌ':'t0','ㅎ':'t0','ㄹ':'ll','ㅁ':'mm','ㅂ':'p0','ㅍ':'p0','ㅇ':'ng'}


def positions(phones,spoken,roman,limit):
    # Infer syllable boundaries only when the literal romanized syllables expand
    # to exactly the complete observed phone sequence of this word.
    starts=[r[0] for r in spoken]; perword=defaultdict(list)
    for i,(a,b,p) in enumerate(phones):
        if b>limit:break
        wi=bisect_right(starts,a)-1
        if wi>=0 and b<=spoken[wi][1]:perword[wi].append((i,p))
    assigned={}
    for wi,observed in perword.items():
        wlo,whi,word=spoken[wi]
        if whi>limit or not HANGUL.fullmatch(word):continue
        parts=roman[wi][2].lower().split('-')
        if len(parts)!=len(word) or any(len(part)%2 for part in parts):continue
        symbols=[[part[j:j+2] for j in range(0,len(part),2)] for part in parts]
        if [p for _,p in observed]!=[p for row in symbols for p in row]:continue
        offset=0
        for syll,sym in zip(word,symbols):
            vs=[i for i,p in enumerate(sym) if p in VOWELS]
            if len(vs)==1:
                vowel=vs[0]; final=FINALS[(ord(syll)-0xac00)%28]; trailing=len(sym)-vowel-1
                if trailing==int(bool(final)):
                    for k in range(len(sym)):
                        pos='onset' if k<vowel else 'nucleus' if k==vowel else 'coda'
                        assigned[observed[offset+k][0]]=(pos,syll,final,CODAS.get(final,'') if pos=='coda' else '')
            offset+=len(sym)
    return assigned


def tokens(speaker,raw,seconds):
    phones,spoken,written,roman,clock=textgrid(raw)
    if [r[:2] for r in spoken]!=[r[:2] for r in written]:raise ValueError('Spoken/written word boundaries differ')
    if [r[:2] for r in spoken]!=[r[:2] for r in roman]:raise ValueError('Spoken tiers disagree')
    starts=[r[0] for r in written]
    limit=seconds*RATE
    roles=positions(phones,spoken,roman,limit)
    out=[]; supported=Counter(); events=Counter()
    for i,(start,end,mid) in enumerate(phones):
        if start>=limit:break
        if end>limit:continue
        if mid.startswith('<') or not mid:
            events[mid]+=1
            continue
        if mid not in MANNER:raise ValueError(f'Unknown labelled phone {mid!r}')
        supported[mid]+=1
        if i==0 or i+1>=len(phones):continue
        lo,left_end,left=phones[i-1]
        right_start,hi,right=phones[i+1]
        if (left not in MANNER or right not in MANNER or left_end!=start or right_start!=end
                or lo<0 or hi>limit):continue
        wi=bisect_right(starts,start)-1
        wlo,whi,word=written[wi]
        sp=spoken[wi][2]
        if lo<wlo or hi>whi or whi>limit or not HANGUL.fullmatch(word) or not HANGUL.fullmatch(sp):continue
        source_seconds=(clock[i-1][0],clock[i][0],clock[i][1],clock[i+1][1])
        role=roles.get(i,('unresolved','','',''))
        tok=Token(speaker,i,wi,word,sp,left,mid,right,lo,start,end,hi,wlo,whi,source_seconds,*role)
        if tok.frames>=2:out.append(tok)
    return out,dict(supported_phones=sum(supported.values()),phone_histogram=dict(sorted(supported.items())),
                    event_counts=dict(sorted(events.items())),internal_two_frame_tokens=len(out),
                    internal_vowels=sum(t.phone in VOWELS for t in out))


def caliper(x,a,b):
    # Ratio of longest to shortest, comparing all three central and all three triphone durations.
    short,long=sorted((x.duration,a.duration,b.duration))[::2]
    if 4*long>5*short:return False
    short,long=sorted((x.trip_duration,a.trip_duration,b.trip_duration))[::2]
    return 2*long<=3*short


def rank(x,a,b):
    # Prefer the closest duration match, then the closest triphone span; a fixed hash resolves exact ties.
    d=abs(max(x.duration,a.duration,b.duration)-min(x.duration,a.duration,b.duration))
    td=max(x.trip_duration,a.trip_duration,b.trip_duration)-min(x.trip_duration,a.trip_duration,b.trip_duration)
    return (d,td,sha256((x.key+'|'+a.key+'|'+b.key).encode()).digest())


def pool(xs,by_speaker,scope,lexical,coda_only=False):
    trials=[]; raw=Counter(); possible_x=Counter(); contrast_counts=Counter()
    for x in xs:
        if coda_only and (x.syllable_position!='coda' or x.neutralized_coda!=x.phone):continue
        best=None
        for speaker,bank in by_speaker.items():
            if scope=='same_heldout' and speaker!=x.speaker:continue
            if scope=='other_heldout' and speaker==x.speaker:continue
            pivots=bank.get(x.context,{})
            matching=pivots.get(x.phone,())
            for rival,others in pivots.items():
                if rival==x.phone or (rival in VOWELS)!=(x.phone in VOWELS):continue
                for a in matching:
                    if coda_only and (a.syllable_position!='coda' or a.neutralized_coda!=a.phone):continue
                    if a.speaker==x.speaker and a.word_index==x.word_index:continue
                    if 4*max(x.duration,a.duration)>5*min(x.duration,a.duration):continue
                    for b in others:
                        if coda_only and (b.syllable_position!='coda' or b.neutralized_coda!=b.phone):continue
                        if b.word_index==a.word_index or (b.speaker==x.speaker and b.word_index==x.word_index):continue
                        if lexical and (len({x.word,a.word,b.word})<3 or len({x.spoken,a.spoken,b.spoken})<3):continue
                        if not caliper(x,a,b):continue
                        raw[x.speaker]+=1
                        score=rank(x,a,b)
                        if best is None or score<best[0]:best=(score,a,b)
        if best is not None:
            a,b=best[1:]
            possible_x[x.speaker]+=1
            pair='/'.join(sorted((x.phone,b.phone)));contrast_counts[pair]+=1
            trials.append((x,a,b))
    summary=dict(triplets=sum(raw.values()),unique_x=len(trials),per_x_speaker=dict(sorted(possible_x.items())),
                 per_x_speaker_triplets=dict(sorted(raw.items())),selected_contrasts=dict(sorted(contrast_counts.items())),
                 vowel_x=sum(x.phone in VOWELS for x,_,_ in trials),
                 same_manner=sum(MANNER[x.phone]==MANNER[b.phone] for x,_,b in trials),
                 unique_x_words=len({x.word for x,_,_ in trials}),unique_exemplar_speakers=len({a.speaker for _,a,_ in trials}),
                 unique_exemplar_tokens=len({a for _,a,_ in trials}|{b for _,_,b in trials}),
                 x_position=dict(Counter(x.syllable_position for x,_,_ in trials)),
                 all_three_same_position=dict(Counter(x.syllable_position for x,a,b in trials if x.syllable_position==a.syllable_position==b.syllable_position)),
                 x_coda_triplets=dict(Counter(f'{x.spoken_final_jamo}/{x.neutralized_coda}/{x.phone}' for x,_,_ in trials if x.syllable_position=='coda')))
    return summary,trials


def index(ts):
    out=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for t in ts:out[t.speaker][t.context][t.phone].append(t)
    return out


def analyze(dest):
    sources=metadata()
    checked(LABEL,LABEL_SHA)
    with tarfile.open(LABEL) as t:
        payload=t.extractfile('label-TextGrid.zip').read()
    records={}; groups=defaultdict(list)
    with ZipFile(BytesIO(payload)) as z:
        for speaker,(name,role,seconds) in sources.items():
            raw=z.read(name+'.TextGrid')
            ts,info=tokens(speaker,raw,seconds)
            records[speaker]=dict(recording=name,role=role,source_seconds=[0,seconds],textgrid_sha256=sha256(raw).hexdigest(),**info)
            groups[role].extend(ts)
    inventories={}; selected={}
    for scope,ts in [('same_heldout',groups['heldout']),('other_heldout',groups['heldout']),
                     ('donor120',[t for t in groups['donor'] if t.word_end<=120*RATE]),
                     ('donor240',groups['donor'])]:
        bank=index(ts)
        for lexical in ((True,) if scope=='other_heldout' else (True,False)):
            label=scope+('_lexically_disjoint' if lexical else '_word_tokens_only')
            summary,trials=pool(groups['heldout'],bank,scope,lexical)
            inventories[label]=summary;selected[label]=trials
            print(label,summary['triplets'],summary['unique_x'],summary['per_x_speaker'],flush=True)
        if scope=='donor120':
            label='donor120_lexically_disjoint_surface_coda'
            summary,trials=pool(groups['heldout'],bank,scope,True,coda_only=True)
            inventories[label]=summary;selected[label]=trials
            print(label,summary['triplets'],summary['unique_x'],summary['per_x_speaker'],flush=True)
    chosen=sorted({t for cases in selected.values() for trip in cases for t in trip},key=lambda t:(t.speaker,t.phone_index))
    cols=list(Token.__dataclass_fields__)
    out=dict(study='Seoul annotation-only exact triphone contrast inventory',script_sha256=digest(Path(__file__)),
             corpus='OpenSLR 113, Korean Corpus of Spontaneous Speech (Yun et al., 2015), CC BY-NC 2.0.',
             source_url='https://www.openslr.org/113/',label_archive_sha256=LABEL_SHA,source_sampling_rate_for_boundaries=RATE,
             holdout_iq_registry_sha256=HOLD_SHA,donor_registry_sha256=DONOR_SHA,
             criteria=dict(phones='exact adjacent named phone labels; all three inside one clean Hangul orthographic and spoken word; compare vowels to vowels, consonants to consonants',
                           center='at least two complete 20 ms native words; longest/shortest central duration <= 1.25 and triphone duration <= 1.5',
                           donor_spans='donor120 uses whole exemplar words contained in source [0,120), primary; separately enumerated donor240 extends that same sixteen-voice bank to [0,240)',
                           position='assign only when romanized spoken syllables concatenate exactly to the observed phones, Hangul and romanized syllable counts agree, and the Hangul final jamo agrees with number of post-vowel phones; unresolved labels stay explicit. Coda-specific pool requires X/A/B observed native phones each equal its seven-way mapped spoken final. Word-final centers cannot occur because all flanks are word-internal.',
                           exemplars='A and B from one speaker and different word tokens; in the same-speaker pool all X/A/B word occurrences differ',
                           lexical='strong pool also requires three mutually distinct orthographic strings and three mutually distinct spoken strings',
                           selection='one closest-duration A/B pair per X; ties by triphone duration range, then SHA256 of three unique IDs; X always shares center with A',
                           uncertainty='repeated X words, phones and exemplars are dependent; ABX combinations and X tokens are not independent speaker observations'),
             speakers=records,pools=inventories,token_columns=cols,token_key='speaker.phone_index',
             tokens=[[getattr(t,k) for k in cols] for t in chosen],
             trials={k:[[x.key,a.key,b.key] for x,a,b in v] for k,v in selected.items()})
    dest.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
    print('seal',digest(dest))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=HERE/'annotations.json')
    analyze(parser.parse_args().output)
