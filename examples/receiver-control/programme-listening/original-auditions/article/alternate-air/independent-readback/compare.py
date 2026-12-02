"""Pair genuine word times and compare consecutive Hangul independently of spacing."""
from hashlib import sha256
import re
import unicodedata

HANGUL=re.compile(r"[가-힣]")


def spelling(text):
    return "".join(HANGUL.findall(unicodedata.normalize("NFC",text)))


def word_sequence(rows):
    return [(spelling(txt),float(t)) for txt,t in rows if spelling(txt)]


def syllables(rows):
    # Where a reader supplies word timing, retain that measured midpoint for
    # every syllable of the word. Do not infer subword times from word length.
    return [(char,t) for text,t in word_sequence(rows) for char in text]


def agreement(first,second,shift=0.):
    a=word_sequence(first)
    b=word_sequence(second)
    pairs=[]
    for i,(x,t) in enumerate(a):
        if len(x)<2:
            continue
        for j,(y,u) in enumerate(b):
            if x==y and abs(t-u-shift)<=1.:
                pairs.append((abs(t-u-shift),i,j))
    used1,used2=set(),set()
    equal=[]
    for _,i,j in sorted(pairs):
        if i in used1 or j in used2:
            continue
        used1.add(i);used2.add(j)
        equal.append((a[i][0],a[i][1],b[j][1]))
    a,b=syllables(a),syllables(b)
    runs=[]
    for i,(ch,t) in enumerate(a):
        for j,(other,u) in enumerate(b):
            if ch!=other or abs(t-u-shift)>1.:
                continue
            if i and j and a[i-1][0]==b[j-1][0] and abs(a[i-1][1]-b[j-1][1]-shift)<=1.:
                continue
            k=0
            while i+k<len(a) and j+k<len(b) and a[i+k][0]==b[j+k][0] and abs(a[i+k][1]-b[j+k][1]-shift)<=1.:
                k+=1
            if k>=3:
                runs.append(("".join(x for x,_ in a[i:i+k]),a[i][1],a[i+k-1][1],b[j][1],b[j+k-1][1]))
    return equal,runs


def metrics(first,second,shift=0.):
    words,runs=agreement(first,second,shift)
    def protect(records):
        return [dict(syllables=len(s),sha256=sha256(s.encode()).hexdigest(),seconds=ts) for s,*ts in records]
    return dict(exact_multisyllabic_words=len(words),longest_timed_run=max((len(x[0]) for x in runs),default=0),
                timed_runs_three_or_longer=len(runs),word_evidence=protect(words),run_evidence=protect(runs))
