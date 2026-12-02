"""Verify the measured signed oscillator and broadband waveform on a fixed performance clock."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile

from search import arrays
from study import HERE, WORK, PROTO, RECORDS, checked, digest, read, save


def row_corr(a,b):
    assert a.shape==b.shape
    x=a-a.mean(0)
    y=b-b.mean(0)
    norm=np.sqrt(np.sum(x*x,axis=0)*np.sum(y*y,axis=0))
    return float(np.divide(np.sum(x*y,axis=0),norm,out=np.zeros_like(norm),where=norm>1e-10).mean())


def metrics(x,r,clock,domain):
    offsets=(-250,0,250)
    indexes=clock+np.arange(len(domain))
    valid=domain&(indexes>=250)&(indexes<len(r['hz'])-250)
    broadband=valid&x['valid']
    pitch=valid&x['mask']&x['audible_reliable']
    safe=np.clip(indexes,250,len(r['hz'])-251)
    for delta in offsets:
        pitch &= r['mask'][safe+delta]
    means={}
    for d in offsets:
        spread=np.abs(1200*np.log2(x['audible_hz'][pitch]/r['hz'][indexes[pitch]+d]))
        means[str(d)]=dict(measured_period_hits=int((spread<=100).sum()),observed_pitch=int(pitch.sum()),
                           measured_within_semitone=float(np.mean(spread<=100)) if len(spread) else None,
                           median_period_error_cents=float(np.median(spread)) if len(spread) else None,
                           rhythm_rows=int(broadband.sum()),
                           rhythm=row_corr(x['rhythm'][broadband],r['rhythm'][indexes[broadband]+d]) if broadband.any() else None)
    return means


def main():
    checked(HERE/'audible-method.md','a58c4b10017b6c7a45d013daaa7a64f62b05433af5eb6220de4431bc8d82424a')
    audit=read(WORK/'result.json')
    query=read(checked(WORK/'queries.json',audit['queries_sha256']))['sources']
    ref=read(checked(WORK/'references.json',audit['reference_sha256']))['sources']
    rows={}
    for name in RECORDS:
        result=audit['results'][name]
        if not result['performance_confirmed']:
            rows[name]=dict(status='no_registered_chronological_anchor')
            continue
        pair=result['clock_consistent_pairs'][0]
        anchors=[result['windows'][pair[k]] for k in ('first_index','second_index')]
        assert all(a['independent_window_pass'] for a in anchors)
        registered=int(query[name]['first_native_word'])
        clock=round(np.mean([a['album_minus_native_word']+registered for a in anchors]))
        with np.load(checked(WORK/query[name]['query_file'],query[name]['query_sha256'])) as z:
            q={k:z[k] for k in z.files}
        target=arrays(WORK/'reference',ref[name])
        inside=np.zeros(len(q['valid']),dtype=bool)
        for a in anchors:
            start=a['relative_start_word']
            inside[start:start+500]=True
        first=anchors[0]['relative_start_word']
        paths={}
        for sub in ('estimated-music','estimated-repeat-rate'):
            base=WORK/name/sub
            record=read(base/'report.json')
            origin=registered+first
            contains=[r for r in record['files'] if r['first_native_tick']*20+r['first_slot']<=origin and
                      origin+500<=r['first_native_tick']*20+r['first_slot']+r['timeline_slots']]
            assert len(contains)==1
            file=contains[0]
            rate,samples=wavfile.read(checked(base/file['file'],file['sha256']),mmap=True)
            assert rate==32000 and samples.dtype==np.int16
            s=640*(origin-file['first_native_tick']*20-file['first_slot'])
            dest=WORK/f'{name}-{sub}-10s.wav'
            if dest.exists():raise FileExistsError(dest)
            wavfile.write(dest,rate,samples[s:s+500*640])
            paths[sub]=dict(file=dest.name,sha256=digest(dest),source_sha256=file['sha256'])
        rows[name]=dict(status='fixed_clock_checked',absolute_word0=registered,
                        reference_word_at_first_received=clock,reference_seconds_at_first_received=clock*.02,
                        chosen_pair=pair,first_example_word=registered+first,examples=paths,
                        chosen_intervals=metrics(q,target,clock,inside),outside_pair=metrics(q,target,clock,~inside))
    save(WORK/'audible.json',dict(protocol_sha256=PROTO,method_sha256=digest(HERE/'audible-method.md'),
                                 code_sha256=digest(Path(__file__)),retrieval_sha256=digest(WORK/'result.json'),sources=rows))


if __name__=='__main__':
    main()
