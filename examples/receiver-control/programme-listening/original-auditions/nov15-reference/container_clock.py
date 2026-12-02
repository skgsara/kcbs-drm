"""Audit the complete MP4 timing index and its relationship to the named TS sources, without decoding programme audio."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import unpack_from

import numpy as np

from acquire import SIZE, digest


def children(data,a,b):
    pos=a;items={}
    while pos+8<=b:
        length,kind=unpack_from('>I4s',data,pos);header=8
        if length==1:length=unpack_from('>Q',data,pos+8)[0];header=16
        if length<header or pos+length>b:break
        key=kind.decode('ascii');items.setdefault(key,[]).append((pos+header,pos+length));pos+=length
    return items


def unpack_table(data,span,width):
    a,b=span;n=unpack_from('>I',data,a+4)[0]
    vals=np.frombuffer(data[a+8:b],dtype='>u4')
    if vals.size!=n*width:raise ValueError('Wrong MP4 table length')
    return vals.astype(np.int64).reshape(n,width)


def main(folder):
    meta=json.loads((folder/'reference.json').read_bytes());head=(folder/'head.bin').read_bytes()+(folder/'moov-tail.bin').read_bytes()
    root=children(head,0,len(head));moov,=root['moov'];movie=children(head,*moov);trak,=movie['trak'];track=children(head,*trak)
    edit,=children(head,*track['edts'][0])['elst'];ea,eb=edit
    assert head[ea]==1 and unpack_from('>I',head,ea+4)[0]==1
    edit_duration,first_media,rate_int,rate_frac=unpack_from('>Qqhh',head,ea+8);assert first_media==0 and (rate_int,rate_frac)==(1,0)
    mhd=movie['mvhd'][0][0];assert head[mhd]==1; movie_scale,movie_dur=unpack_from('>IQ',head,mhd+20)
    media=children(head,*track['mdia'][0]);mdh=media['mdhd'][0][0];assert head[mdh]==1;sample_rate,duration=unpack_from('>IQ',head,mdh+20)
    db=children(head,*media['minf'][0]);stbl=children(head,*db['stbl'][0]);ticks=unpack_table(head,stbl['stts'][0],2)
    assert ticks.shape==(1,2) and int(ticks[0,0]*ticks[0,1])==duration and sample_rate==48000
    n,step=map(int,ticks[0]);assert step==2048 and 'ctts' not in stbl and movie_dur==edit_duration
    sizes,=stbl['stsz'];default,length=unpack_from('>II',head,sizes[0]+4)
    assert default==0 and n==length
    words=np.frombuffer(head[sizes[0]+12:sizes[1]],'>u4').astype('i8');assert len(words)==n and np.all(words>0)
    co=unpack_table(head,stbl['stco'][0],1).ravel();sc=unpack_table(head,stbl['stsc'][0],3)
    assert np.all(sc[:,2]==1) and np.all(np.diff(sc[:,0])>0) and sc[0,0]==1
    per=sc[np.searchsorted(sc[:,0],np.arange(1,len(co)+1),side='right')-1,1]
    boundaries=np.r_[0,np.cumsum(per)];assert boundaries[-1]==n
    bytes_before=np.r_[0,np.cumsum(words)]; chunk_bytes=np.diff(bytes_before[boundaries]);assert np.all(co[1:]==(co+chunk_bytes)[:-1])
    assert int(co[-1]+chunk_bytes[-1])==SIZE
    tags=meta['container_tags'];paths=re.findall(r'(\d{4}-\d\d-\d\d/\d\d_\d\d_\d\d\.\d+\.ts)',tags['comment']);
    clocks=[datetime.strptime(x,'%Y-%m-%d/%H_%M_%S.%f.ts') for x in paths]
    ns=[(b-a).total_seconds() for a,b in zip(clocks,clocks[1:])]
    assert len(clocks)==23 and all(3599<v<3601 for v in ns)
    first=datetime(2026,11,15,4,15,1);t=meta['windows']['kst']['media_seconds']; cross=[]
    for clock,path in zip(clocks,paths):
        rel=(clock-first).total_seconds()
        if t[0]<=rel<t[1]:
            ix=int(np.floor(rel*sample_rate/step));chunk=int(np.searchsorted(boundaries,ix,side='right')-1)
            cross.append(dict(ts_name=path,elapsed_seconds_if_filename_origin=rel,clip_seconds=rel-t[0],
                        query_seconds=rel-t[0]-100,mp4_sample_index=ix,mp4_pts=int(ix*step),
                        m4a_payload_start_byte=int(co[chunk]+bytes_before[ix]-bytes_before[boundaries[chunk]]),
                        mp4_packet_duration_48000=step,inside_edit_change=False))
    end_kst=(first.replace(tzinfo=timezone(timedelta(hours=9)))+timedelta(seconds=duration/sample_rate)).astimezone(timezone.utc)
    result=dict(code_sha256=digest(Path(__file__)),source_receipt=digest(folder/'reference.json'),
         mp4_index_sha256=sha256(head[:moov[1]]).hexdigest(),movie_time_scale=movie_scale,media_time_scale=sample_rate,
         mp4_duration_sample_ticks=duration,entries_in_time_to_sample_table=len(ticks),aac_frames=n,ticks_per_aac_frame=step,
         mp4_duration_seconds=duration/sample_rate,composition_time_offset_table='ctts' in stbl,
         edits=[dict(duration_movie_ticks=edit_duration,media_start=first_media,rate=rate_int)],
         contiguous_media_chunks=len(co),first_mdat_payload_byte=int(co[0]),last_mdat_byte_exclusive=int(co[-1]+chunk_bytes[-1]),
         all_sample_sizes_positive=True,missing_encoded_ticks=0,explicit_empty_edits=0,
         movie_creation_and_modification_times=unpack_from('>QQ',head,mhd+4),
         track_creation_and_modification_times=unpack_from('>QQ',head,mdh+4),
         original_ts_source_names=paths,successive_ts_start_offset_range_seconds=[min(ns),max(ns)],
         source_continuity_counters_or_programme_timestamps_in_m4a=False,join_in_filename_kst_candidate=cross,
         filename_local_nominal_end_utc=end_kst.isoformat())
    target=folder/'container-clock.json';body=json.dumps(result,indent=2)+'\n'
    if target.exists() and target.read_text()!=body:raise ValueError('Previous index audit differs')
    target.write_text(body)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);main(p.parse_args().folder)
