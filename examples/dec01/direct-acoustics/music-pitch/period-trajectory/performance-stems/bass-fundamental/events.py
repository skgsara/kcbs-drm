"""Score absolute note names and predeclared consecutive-pair controls."""
import numpy as np

ARMS = ("signed","previous_signed","previous_ordered")


def midi(hz):
    return 69+12*np.log2(hz/440)


def name(note):
    return ("C","C♯","D","E♭","E","F","F♯","G","A♭","A","B♭","B")[note%12]+str(note//12-1)


def events(panels,shift=0,octave=0):
    data = []
    edges = []
    for panel in panels:
        hz = np.roll(panel["bass"],shift)*2.**octave
        available = panel["received"]
        valid = available & np.isfinite(hz)
        original = np.full(len(hz),-1,int)
        original[valid] = np.rint(midi(hz[valid])).astype(int)
        named = original.copy()
        for lo,hi in np.flatnonzero(np.diff(np.r_[False,original<0,False])).reshape(-1,2):
            if hi-lo<=2 and lo>0 and hi<len(hz) and original[lo-1]==original[hi] and available[lo:hi].all():
                named[lo:hi] = original[lo-1]
        changes = np.r_[0,np.flatnonzero(np.diff(named)!=0)+1,len(hz)]
        last = None
        for lo,hi in zip(changes[:-1],changes[1:],strict=True):
            here = int(named[lo])
            if here<0:
                continue
            supported = np.flatnonzero(valid[lo:hi])+lo
            if len(supported)<6:
                last = None
                continue
            pos = len(data)
            if last is not None:
                prev,old_note,stop = last
                if here!=old_note and lo-stop<=10 and available[stop:lo].all():
                    edges.append((prev,pos))
            arrays = {k:panel[k][supported] for k in ARMS}
            data.append(dict(panel=panel["label"],first=panel["first"]+int(lo),end=panel["first"]+int(hi),
                             note=here,reference=hz[supported],queries=arrays))
            last = pos,here,hi
    return data,edges


def tables(data,all_notes):
    hits = np.zeros((len(data),len(all_notes),len(ARMS)),int)
    for i,row in enumerate(data):
        ref = midi(row["reference"])[:,None]+(all_notes[None,:]-row["note"])
        for j,key in enumerate(ARMS):
            query = midi(row["queries"][key])[:,None]
            ok = np.isfinite(query)&(np.rint(query)==all_notes[None,:])&(np.abs(query-ref)<=.5)
            hits[i,:,j] = ok.sum(axis=0)
    return hits


def pair_indices(mask,edges):
    selected = []
    used = set()
    for a,b in edges:
        if a not in used and b not in used and mask[a] and mask[b]:
            selected.append([int(a),int(b)])
            used.update((a,b))
    return selected


def score_case(data,edges,counts,indices):
    if not data:
        return dict(events=0,new_recall=0.,old_recall=0.,gained=[],lost=[],novel=[],extension=[],net=0)
    got = counts[np.arange(len(data)),indices]
    n = np.asarray([len(e["reference"]) for e in data])
    new,old,ordered = (got>=np.maximum(4,.6*n)[:,None]).T
    novel = pair_indices(new&~old&~ordered,edges)
    def filtered(both,other):
        return [e for e in edges if both[e[0]] and both[e[1]] and not (other[e[0]] and other[e[1]])]
    gains = pair_indices(new,filtered(new,old))
    losses = pair_indices(old,filtered(old,new))
    extensions = [e for e in edges if new[e[0]] and new[e[1]] and sum(int(not(old[i] or ordered[i])) for i in e)==1]
    return dict(events=len(data),new_recall=float(new.mean()),old_recall=float(old.mean()),net=len(gains)-len(losses),
                gained=gains,lost=losses,novel=novel,extension=pair_indices(new,extensions))


def controls(panels):
    data,edges = events(panels)
    original = np.array([e["note"] for e in data],int)
    possible = np.unique(original)
    idx = np.searchsorted(possible,original)
    totals = tables(data,possible)
    matched = score_case(data,edges,totals,idx)
    detail = [{k:v for k,v in row.items() if k not in ("queries","reference")}|
              dict(note_name=name(row["note"]),words=len(row["reference"]),number=i,
                   hits={k:int(totals[i,idx[i],j]) for j,k in enumerate(ARMS)}) for i,row in enumerate(data)]
    wrong = {}
    for label,shift,octave in (("early",100,0),("late",-100,0),("down",0,-1),("up",0,1)):
        dat,ed = events(panels,shift,octave)
        codes = np.array([e["note"] for e in dat],int)
        opts = np.unique(codes)
        rep = score_case(dat,ed,tables(dat,opts),np.searchsorted(opts,codes))
        wrong[label] = dict(net=rep["net"],events=rep["events"],novel=len(rep["novel"]),recall=rep["new_recall"])
    starts = np.array([e["first"] for e in data])
    rotations = {}
    for d in range(2,len(data)-1):
        if np.median(np.abs(starts-np.roll(starts,d)))>=50:
            rotations[d] = score_case(data,edges,totals,np.roll(idx,d))["net"]
    return dict(matched=matched,wrong=wrong,eligible_edges=edges,event_details=detail),rotations


def compare(groups):
    rows,rot = {},{}
    for k,panels in groups.items():
        rows[k],rot[k] = controls(panels)
    observed = sum(r["matched"]["net"] for r in rows.values())
    n_rotations = np.prod([len(v) for v in rot.values()])
    rng = np.random.default_rng(2026120344)
    if n_rotations>=99:
        surrogate = sum(rng.choice(list(v.values()),size=499) for v in rot.values())
        tail = float((1+np.sum(surrogate>=observed))/500)
    else:
        tail = None
    wrong = {k:sum(r["wrong"][k]["net"] for r in rows.values()) for k in ("early","late","down","up")}
    gates = dict(each_has_new_pair=all(len(r["matched"]["novel"])>=1 for r in rows.values()),
            three_new_pairs=sum(len(r["matched"]["novel"]) for r in rows.values())>=3,
            gain_over_loss=observed>0,each_event_recall_gain=all(r["matched"]["new_recall"]>r["matched"]["old_recall"] for r in rows.values()),
            beats_time_and_octave=observed>max(wrong.values()),beats_rotations=tail is not None and tail<=.05)
    return dict(programmes=rows,net_gain=observed,wrong_net=wrong,valid_rotations={k:len(v) for k,v in rot.items()},
                rotation_draws=499 if tail is not None else 0,rotation_p=tail,gates=gates,passes=all(gates.values()))
