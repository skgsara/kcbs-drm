"""Freeze per-coordinate public residual and consecutive-frame endpoint bounds."""
import argparse
import json
from pathlib import Path
import numpy as np

from bounds import CODEC_LEGAL, HERE, ROOT, REGISTRATION, digest, project, public_tables, _stabilized_bounds

BEGIN = 2631293400
ORIGINAL = {"3205":"14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06",
            "6140":"8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c"}
KNOWN = np.arange(33)%3!=1


def globals_for(tables):
    mean,pred,coarse,books = tables
    box = np.array([np.hstack([reducer(book.first,axis=0),reducer(book.second,axis=0)])
                    for book in books for reducer in (np.min,np.max)]).reshape(2,2,16)
    ar = _stabilized_bounds(box[0]+mean+(CODEC_LEGAL-mean)*pred)
    sn = _stabilized_bounds(box[1]+mean+np.stack([coarse.min(axis=0),coarse.max(axis=0)]))
    return np.stack([box[:,0].min(axis=0),box[:,1].max(axis=0)]),np.stack([np.minimum(ar[0],sn[0]),np.maximum(ar[1],sn[1])])


def load(path):
    with np.load(path,allow_pickle=False) as z:
        coords=(20*z["ticks"][:,None]+np.arange(20)).ravel().astype(np.int64)
        return z["direct_octets"].reshape(-1,33),z["direct_octet_mask"].reshape(-1,33),coords


def summary(box, global_box):
    widths = box[:,1]-box[:,0]
    return dict(n=len(box), narrowed_coordinates=int((widths < global_box[1]-global_box[0]-.0001).sum()),
                rows_with_narrowing=int((widths < global_box[1]-global_box[0]-.0001).any(axis=1).sum()),
                positive=int((box[:,0]>0).sum()),negative=int((box[:,1]<0).sum()),
                exact=int((widths==0).sum()), median_width_hz=float(np.median(widths)) if len(box) else None,
                median_width_by_coordinate_hz=np.median(widths,axis=0).tolist() if len(box) else None)


def save(out,name,words,mask,coords,tables,keep=None):
    idx,box,ep,valid=project(words,mask,coords,tables)
    if keep is not None:
        take=keep[idx]
        idx,box,ep,valid=idx[take],box[take],ep[take],valid[take]
    r0,e0=globals_for(tables)
    path=out/(name+".npz")
    np.savez_compressed(path,coords=coords[idx],residual=box,endpoint=ep,all_layouts_legal=valid)
    return dict(received_tcx=len(idx),all_layouts_legal=int(valid.sum()),residual=summary(box,r0),
                ordinary_endpoint=summary(ep[np.isfinite(ep).all(axis=(1,2))],e0),archive_sha256=digest(path))


def run(out):
    if digest(HERE/"protocol.md")!=REGISTRATION:
        raise ValueError("registration changed")
    out.mkdir(parents=True,exist_ok=False)
    tables=public_tables(out)
    intrinsic=globals_for(tables)
    data={}
    for freq in ORIGINAL:
        native=ROOT/"work/dec01-iq/nov27-research"/("rf-"+freq)/"transport/direct-slots.npz"
        if digest(native)!=ORIGINAL[freq]:
            raise ValueError("different November 27 receiver")
        w,m,c=load(native)
        name="nov27-"+freq
        data[name]=save(out,name,w,m,c,tables,(c>=BEGIN)&(c<BEGIN+600))
        data[name]["projection_sha256"]=digest(native)
        for arm,path in (("primary",Path("transport")),("diversity",Path("diversity/transport"))):
            projection=ROOT/"work/dec01-iq"/("issue4-"+freq)/path/"direct-slots.npz"
            w,m,c=load(projection)
            name=freq+"-"+arm
            data[name]=save(out,name,w,m,c,tables)
            data[name]["projection_sha256"]=digest(projection)
    authored=ROOT/"work/dec01-iq/tcx-observed/authored.192"
    pinned=json.loads((HERE.parent/"tcx-observed/result.json").read_text())["stock"]["stream_sha256"]
    if digest(authored)!=pinned:
        raise ValueError("authored control differs")
    raw=np.fromfile(authored,"<u2").reshape(-1,266)
    words=np.zeros((len(raw),33),np.uint8)
    words[:,KNOWN]=np.packbits(raw[:,2:][:,np.repeat(KNOWN,8)]==0x81,axis=1)
    data["authored"]=save(out,"authored",words,np.broadcast_to(KNOWN,words.shape),np.arange(len(raw)),tables)
    with (out/"physical.json").open("x") as f:
        json.dump(dict(protocol_sha256=REGISTRATION,mode_only_residual_hz=intrinsic[0].tolist(),
                  mode_only_ordinary_endpoint_hz=intrinsic[1].tolist(),results=data),f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
