"""Small bidirectional GRU for donor-balanced 11-band sequence regression."""
import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HIDDEN = 24
TARGETS = 11
CORE = 80
GUARD = 8
BATCH = 16
EPOCHS = 8
RATE = .002
DECAY = .0001
DIRECTIONS = ("forward", "backward")


def sigmoid(x):
    mag = np.exp(-np.abs(x))
    return np.where(x >= 0, 1/(1+mag), mag/(1+mag))


def initialize(features, targets, hidden, rng, dtype):
    def matrix(rows, columns):
        return (rng.standard_normal((rows, columns)) * np.sqrt(2/(rows+columns))).astype(dtype)
    params = {}
    for direction in DIRECTIONS:
        params[direction+"_input"] = matrix(features, 3*hidden)
        params[direction+"_gates"] = matrix(hidden, 2*hidden)
        params[direction+"_candidate"] = matrix(hidden, hidden)
        params[direction+"_bias"] = np.zeros(3*hidden, dtype=dtype)
    params["output"] = matrix(2*hidden, targets)
    params["output_bias"] = np.zeros(targets,dtype=dtype)
    return params


def direction_forward(x, p, direction):
    """Time-major reset-before GRU. State is zero at each independent clip's outer guard."""
    wx, gates, candidate, bias = [p[direction+"_"+key] for key in ("input","gates","candidate","bias")]
    steps, batch = x.shape[:2]
    hidden = gates.shape[0]
    affine = x @ wx + bias
    h = np.zeros((steps+1,batch,hidden),dtype=x.dtype)
    zr = np.empty((steps,batch,2*hidden),dtype=x.dtype)
    n = np.empty_like(h[:-1])
    for t in range(steps):
        zr[t] = sigmoid(affine[t,:,:2*hidden] + h[t] @ gates)
        z, r = np.split(zr[t],2,axis=-1)
        n[t] = np.tanh(affine[t,:,2*hidden:] + (r*h[t]) @ candidate)
        h[t+1] = z*h[t] + (1-z)*n[t]
    return h[1:], (x,h,zr,n)


def direction_gradients(dy, tape, p, direction):
    x,h,zr,n = tape
    gates, candidate = p[direction+"_gates"],p[direction+"_candidate"]
    hidden = gates.shape[0]
    z,r = np.split(zr,2,axis=-1)
    deriv = np.empty((*dy.shape[:2],3*hidden),dtype=dy.dtype)
    carry = np.zeros_like(h[0])
    for t in range(len(x)-1,-1,-1):
        dh = carry + dy[t]
        dz = dh*(h[t]-n[t])*z[t]*(1-z[t])
        dn = dh*(1-z[t])*(1-n[t]**2)
        drh = dn @ candidate.T
        dr = drh*h[t]*r[t]*(1-r[t])
        deriv[t] = np.concatenate((dz,dr,dn),axis=-1)
        carry = dh*z[t] + drh*r[t] + deriv[t,:,:2*hidden] @ gates.T
    flat = deriv.reshape(-1,3*hidden)
    return {
        direction+"_input": x.reshape(-1,x.shape[-1]).T @ flat,
        direction+"_bias": flat.sum(axis=0),
        direction+"_gates": h[:-1].reshape(-1,hidden).T @ flat[:,:2*hidden],
        direction+"_candidate": (r*h[:-1]).reshape(-1,hidden).T @ flat[:,2*hidden:],
    }


def forward(x, p):
    f, ft = direction_forward(x,p,"forward")
    b, bt = direction_forward(x[::-1],p,"backward")
    state = np.concatenate((f,b[::-1]),axis=-1)
    return state @ p["output"] + p["output_bias"], (state,ft,bt)


def loss_gradients(x, target, p, guard=GUARD):
    """Compute mean Huber loss and all analytic parameter gradients on the clip interior."""
    y, (state,ft,bt) = forward(x,p)
    interior = slice(guard,len(x)-guard)
    err = y[interior] - target
    absolute = np.abs(err)
    loss = np.mean(np.where(absolute <= 1, .5*err**2, absolute-.5))
    d = np.zeros_like(y)
    d[interior] = np.clip(err,-1,1)/err.size
    flat = d.reshape(-1,d.shape[-1])
    grads = dict(output=state.reshape(-1,state.shape[-1]).T @ flat,output_bias=flat.sum(axis=0))
    df, db = np.split(d @ p["output"].T,2,axis=-1)
    grads.update(direction_gradients(df,ft,p,"forward"))
    grads.update(direction_gradients(db[::-1],bt,p,"backward"))
    return float(loss),grads


def standardize(sources):
    """Equal weight to each donor in each channel's population mean and variance."""
    mean = np.mean([x.mean(axis=0,dtype=np.float64) for x in sources],axis=0)
    variance = np.mean([np.mean((x-mean)**2,axis=0) for x in sources],axis=0)
    scale = np.maximum(np.sqrt(variance),1e-5)
    return mean.astype(np.float32),scale.astype(np.float32)


def normalize_sources(xs, ys):
    if len(xs)!=len(ys) or not len(xs):
        raise ValueError("Expected paired nonempty donor lists")
    xlist, ylist = [np.asarray(x,dtype=np.float32) for x in xs], [np.asarray(y,dtype=np.float32) for y in ys]
    for x,y in zip(xlist,ylist,strict=True):
        if (x.ndim!=2 or not x.shape[1] or x.shape[1]!=xlist[0].shape[1] or len(x)<CORE
                or y.shape!=(len(x),TARGETS) or not np.isfinite(x).all() or not np.isfinite(y).all()):
            raise ValueError("Expected finite, paired donor time series with at least 80 rows and 11 targets")
    xm,xscl = standardize(xlist)
    ym,yscl = standardize(ylist)
    return ([(x-xm)/xscl for x in xlist],[(y-ym)/yscl for y in ylist],
            dict(x_mean=xm,x_scale=xscl,y_mean=ym,y_scale=yscl))


def clip(x, start):
    rows = np.clip(start+np.arange(-GUARD,CORE+GUARD),0,len(x)-1)
    return x[rows]


def starts_for_epoch(length, count, rng):
    """Uniformly select count non-overlapping 80-hop cores from all legal start tuples."""
    # Subtract each core's 79 reserved interior rows from the sampling axis.
    # Distinct order statistics there are therefore at least 80 apart here.
    compact = np.sort(rng.choice(length - (CORE-1)*count,count,replace=False))
    return compact + (CORE-1)*np.arange(count)


def fit(xs, ys, seed=2026120281):
    """Fit a numeric-only weight dictionary to aligned feature/target arrays, one pair per donor."""
    xlist,ylist,norm = normalize_sources(xs,ys)
    rng = np.random.default_rng(seed)
    p = initialize(xlist[0].shape[-1],TARGETS,HIDDEN,rng,np.float32)
    first, second = ({k:np.zeros_like(v) for k,v in p.items()} for _ in range(2))
    clips_per_donor = min(24,min(len(x)//CORE for x in xlist))
    step = 0
    losses = []
    with threadpool_limits(limits=1,user_api="blas"):
        for _ in range(EPOCHS):
            clips = [(i,int(start)) for i,src in enumerate(xlist)
                     for start in starts_for_epoch(len(src),clips_per_donor,rng)]
            rng.shuffle(clips)
            epoch_loss = 0.
            for begin in range(0,len(clips),BATCH):
                subset = clips[begin:begin+BATCH]
                x = np.stack([clip(xlist[i],a) for i,a in subset],axis=1)
                y = np.stack([ylist[i][a:a+CORE] for i,a in subset],axis=1)
                loss, grad = loss_gradients(x,y,p)
                if not np.isfinite(loss):
                    raise ValueError("Nonfinite donor regression loss")
                epoch_loss += loss*len(subset)
                step += 1
                for k,g in grad.items():
                    first[k] = .9*first[k] + .1*g
                    second[k] = .999*second[k] + .001*g*g
                    if not k.endswith("bias"):
                        p[k] *= 1-RATE*DECAY
                    p[k] -= RATE*(first[k]/(1-.9**step))/(np.sqrt(second[k]/(1-.999**step))+1e-8)
            losses.append(epoch_loss/len(clips))
    return {**p,**norm,"training_huber":np.array(losses),"clips_per_donor":np.array(clips_per_donor,dtype=np.int64)}


def predict(x, weights):
    """Predict unnormalized 11-channel targets with fixed 80-hop cores and nearest-edge guards."""
    x = np.asarray(x,dtype=np.float32)
    if x.ndim!=2 or x.shape[1]!=len(weights["x_mean"]) or not np.isfinite(x).all():
        raise ValueError("Expected finite features with the fitted width")
    result = np.empty((len(x),TARGETS),dtype=np.float32)
    x = (x-weights["x_mean"])/weights["x_scale"]
    with threadpool_limits(limits=1,user_api="blas"):
        for i in range(0,len(x),BATCH*CORE):
            starts = list(range(i,min(i+BATCH*CORE,len(x)),CORE))
            batch = np.stack([clip(x,a) for a in starts],axis=1)
            y,_ = forward(batch,weights)
            for j,start in enumerate(starts):
                n=min(CORE,len(x)-start)
                result[start:start+n] = y[GUARD:GUARD+n,j]*weights["y_scale"] + weights["y_mean"]
    return result


def self_check():
    schedule_rng = np.random.default_rng(1781)
    schedules = 0
    for length in (80,81,159,160,399,400,1945,12000):
        for _ in range(100):
            starts=starts_for_epoch(length,min(24,length//CORE),schedule_rng)
            if starts[0]<0 or starts[-1]+CORE>length or np.any(np.diff(starts)<CORE):
                raise ValueError("Donor cores overlap or extend beyond the recording")
            schedules+=1
    rng = np.random.default_rng(42)
    x, y = rng.normal(size=(7,2,3)), rng.normal(size=(5,2,TARGETS))
    p = initialize(3,TARGETS,3,rng,np.float64)
    _,g = loss_gradients(x,y,p,guard=1)
    max_error = {}
    for k in p:
        errors = []
        for i in range(p[k].size):
            v = p[k].flat[i]
            p[k].flat[i] = v+1e-5
            plus = loss_gradients(x,y,p,guard=1)[0]
            p[k].flat[i] = v-1e-5
            minus = loss_gradients(x,y,p,guard=1)[0]
            p[k].flat[i] = v
            errors.append(abs((plus-minus)/2e-5-g[k].flat[i]))
        max_error[k] = float(max(errors))
    if max(max_error.values()) > 2e-8:
        raise ValueError("Analytic bidirectional gradient differs from central differences")
    proj = rng.normal(size=(9,TARGETS))
    def pair(rows):
        x = rng.normal(size=(rows,3)).astype(np.float32)
        neighbor = np.column_stack((x[np.maximum(np.arange(rows)-1,0)],x,x[np.minimum(np.arange(rows)+1,rows-1)]))
        return x,(.35*neighbor@proj).astype(np.float32)
    data = [pair(n) for n in (1945,2100,1980,2001)]
    w = fit([s[0] for s in data],[s[1] for s in data])
    query, ref = pair(613)
    prediction = predict(query,w)
    baseline = float(np.mean((ref-w["y_mean"])**2))
    mse = float(np.mean((ref-prediction)**2))
    if mse >= .8*baseline or w["training_huber"][-1] >= w["training_huber"][0]:
        raise ValueError("Synthetic temporal regression failed")
    return dict(nonoverlap_schedules_checked=schedules,finite_differences=sum(v.size for v in p.values()),maximum_absolute_gradient_error=max_error,
                synthetic_unseen_frames=len(query),unseen_constant_mse=baseline,unseen_model_mse=mse,
                training_huber=w["training_huber"].tolist(),clips_per_donor=int(w["clips_per_donor"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check",type=Path,required=True)
    arg=parser.parse_args()
    with threadpool_limits(limits=1):
        r=self_check()
    with arg.self_check.open("x") as dest:
        dest.write(json.dumps(r,indent=2,allow_nan=False)+"\n")
