"""Seal the sixteen authored waveform cases before opening their benchmark stock."""
import json
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits
import render as h
g=h.g

def checked(row):
    path=g.ROOT/row['path']
    if g.digest(path)!=row['sha256']:raise ValueError(f'File differs: {path}')
    return path

def words(path):
    with np.load(path,allow_pickle=False) as z:
        if 'words' in z:
            w=z['words'];m=np.broadcast_to(z['observed'],w.shape);coord=z['coords']
        else:
            w,m=[z[k].reshape(-1,33) for k in ['direct_octets','direct_octet_mask']]
            coord=np.repeat(z['ticks'],20)*20+np.tile(np.arange(20),len(z['ticks']))
            keep=m[:,0];w,m,coord=w[keep],m[keep],coord[keep]
    if not np.all(np.diff(coord)==1):raise ValueError('Unexpected discontinuity in registered local cases')
    return w,m,coord

def main():
    inventory=g.ROOT/'work/dec02-spectrum/gsc-spectral-pulses/speech-overlay/sealed.json'
    if g.digest(inventory)!=h.ROSTER or g.digest(h.HERE/'protocol.md')!=h.PROTO:
        raise ValueError('Wrong registered sources or trial')
    roster=json.loads(inventory.read_bytes())['sources']
    if len(roster)!=16:raise ValueError('Incomplete registered cohort')
    h.WORK.mkdir(exist_ok=False)
    books=g.tables(g.WORK/'public.bin')
    pr=np.loadtxt(g.WORK/'predictors.txt')
    params=pr[:8,0],pr[:8,1]
    ranks={};geometry={}
    results={}
    for name,row in roster.items():
        w,m,coords=words(checked(row['projection']))
        file=checked(row['files']['source'])
        rate,wave=wavfile.read(file)
        if rate!=32000 or wave.dtype!=np.int16:raise ValueError('Wrong released waveform')
        out,inds,n,clipped=h.run(w,m,wave,books,params,ranks,geometry)
        files={}
        directory=h.WORK/name;directory.mkdir()
        mask=np.zeros(len(w),bool);mask[inds]=True
        for k,a in out.items():
            if np.any(a.reshape(-1,640)[~mask]!=wave.reshape(-1,640)[~mask]) or np.any(a[wave==0]):
                raise ValueError('Inactive speech changed')
            if k=='source' or np.array_equal(a,wave): path=file
            else:
                path=directory/(k+'.wav');wavfile.write(path,32000,a)
            files[k]=dict(path=str(path.relative_to(g.ROOT)),sha256=g.digest(path),samples=len(a),
                          clipped=clipped[k],changed_samples=int(np.count_nonzero(a!=wave)))
        results[name]=dict(files=files,stock=row['stock'],projection=row['projection'],first_native_word=int(coords[0]),
           words=len(w),physical_joint_observations=n,applied_word_offsets=inds)
        print(name,n,len(inds),flush=True)
    seal=dict(protocol_sha256=h.PROTO,roster_sha256=h.ROSTER,public_geometry_sha256=g.digest(g.HERE/'geometry.py'),
              renderer_sha256=g.digest(h.HERE/'render.py'),forecaster_sha256=g.digest(Path(__file__)),sources=results)
    with (h.WORK/'sealed.json').open('x') as fd:json.dump(seal,fd,indent=2);fd.write('\n')

if __name__=='__main__':
    with threadpool_limits(1):main()
