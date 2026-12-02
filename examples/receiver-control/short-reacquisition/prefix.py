"""Test the unmodified restart schedule on three independently fixed 54-second capture prefixes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import soundfile as sf

import run
from extract_iq_channel import extract

PROTOCOL='239440cbf0a3b3b80114536f19710d4f549517f476df4eefaebc454ecbdb0999'
SOURCES={'3205':'39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0',
         '6140':'b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b',
         '173139':'0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f'}


def job(args):
    trial,name=args
    old=run.BASE/(name+'-diversity') if name!='173139' else run.BASE/'receiver/nov19-transition'
    info=run.read(old/'report.json')
    source=Path(info['source'])
    if run.sha(source)!=SOURCES[name]:
        raise ValueError('input source differs from the registered public capture')
    rate=info['sample_rate_hz']
    length=54*rate
    dest=run.WORK/'prefix'/trial/name
    dest.mkdir(parents=True,exist_ok=False)
    iq=dest/'centered.wav'
    if name=='173139':
        n=run.convert_cs8(source,iq,rate,48000,info['channel_offset_hz'],0,length)
        if n!=54*48000:raise ValueError('incomplete prefix')
    else:
        x,_=sf.read(source,frames=length,dtype='int16',always_2d=True)
        if len(x)!=length or sf.info(source).subtype!='PCM_16':
            raise ValueError('WAV prefix is not lossless PCM16')
        raw=iq if rate==12000 else dest/'original-prefix.wav'
        sf.write(raw,x,rate,subtype='PCM_16')
        if raw!=iq:
            extract(raw,iq,0)
    cache={}
    paths=[]
    records=[]
    for start in [None,*run.schedule(length,rate)]:
        profiles=[('wiener',1),('linear-time',2)]
        if start is None:
            profiles.append(('linear-time-modmetric',2))
        for profile,iteration in profiles:
            tag='full' if start is None else str(int(start*100))
            d=dest/(tag+'-'+profile)
            record=run.row(iq,d,profile,iteration,start,rate,length)
            if start is None and not record['fac_accepted']:
                raise ValueError('existing three-pass service identity failed')
            if record['fac_accepted'] and record['native_rows']:
                paths.append(run.confirmed(d))
            records.append(record)
        if start is None:
            before,baseline=run.snapshot(paths,dest/'base',cache)
    after,combined=run.snapshot(paths,dest/'combined',cache)
    comparison=run.compare(before,after)
    frozen=set(before.packets)
    for r in records:
        if r['start_seconds'] is None:continue
        path=str(dest/r['directory']/'rf/msc.bin')
        witnessed={k for k,origins in after.witnesses.items() if path in origins}
        r['new_packets_in_fixed_schedule_order']=len(witnessed-frozen)
        frozen|=witnessed
    if frozen!=set(after.packets) or run.sha(source)!=SOURCES[name]:
        raise ValueError('source or coordinate ledger changed')
    run.save(dest/'result.json',dict(protocol_sha256=PROTOCOL,caller_sha256=run.sha(Path(__file__)),source_sha256=SOURCES[name],
                                     original_sample_range=[0,length],original_sample_rate=rate,centered_sha256=run.sha(iq),
                                     passes=records,baseline=baseline,combined=combined,comparison=comparison))
    print(trial,name,'added',comparison['gains'],'complete direct words',combined['complete_direct_words'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial',choices=('first','repeat'))
    p.add_argument('--workers',type=int,choices=(1,2,3),default=3)
    args=p.parse_args()
    if run.sha(run.HERE/'prefix-protocol.md')!=PROTOCOL:
        raise ValueError('prefix protocol differs')
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(job,[(args.trial,name) for name in SOURCES]))
