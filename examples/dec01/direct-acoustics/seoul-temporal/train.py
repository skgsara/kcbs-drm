"""Train one temporal spectrum model on Seoul, then adapt and score four source-disjoint A1 folds."""
import argparse
from dataclasses import dataclass
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

import numpy as np
from pystoi import stoi
from threadpoolctl import threadpool_limits

from network import TemporalModel
from prepare import arrays, DIGEST, direct_words, GENERAL, HERE, prior, SEOUL_STUDY

SEED = 20261223
CORE, HALO, BATCH = 96, 15, 12
OFFSETS = np.arange(-HALO, CORE+HALO)
INTERIOR = (OFFSETS >= 0) & (OFFSETS < CORE)


@dataclass
class Sequence:
    name: str
    x: np.ndarray
    octets: np.ndarray
    y: np.ndarray


def array_hash(a, dtype):
    return hashlib.sha256(np.ascontiguousarray(a, dtype=dtype).tobytes()).hexdigest()


def training_data(cache):
    file = cache/"manifest.json"
    manifest = json.loads(file.read_text())
    for name,digest in manifest["hashes"].items():
        if DIGEST(prior.ROOT/name)!=digest:
            raise ValueError(f"cached preparation source changed: {name}")
    pinned = json.loads((SEOUL_STUDY/"receipt.json").read_text())["speakers"]
    recordings = []
    for ref,entry in zip(pinned,manifest["recordings"],strict=True):
        path = cache/entry["file"]
        if (entry["speaker"]!=ref["speaker"] or entry["stock_pcm_sha256"]!=ref["decoded_pcm_sha256"]
                or entry["stream_sha256"]!=ref["stream_sha256"] or DIGEST(path)!=entry["sha256"]):
            raise ValueError("Seoul feature origin or digest mismatch")
        with np.load(path,allow_pickle=False) as z:
            seq=Sequence(entry["speaker"],z["continuous"],z["octets"],z["bands"])
        if (seq.x.shape!=(12000,315) or seq.octets.shape!=(12000,6) or seq.y.shape!=(12000,32)
                or seq.x.dtype!=np.float32 or seq.octets.dtype!=np.uint8 or seq.y.dtype!=np.float32):
            raise ValueError("unexpected Seoul record shape or dtype")
        recordings.append(seq)
    return recordings,manifest


def stats(arrays):
    n = sum(len(x) for x in arrays)
    mean = sum(x.sum(axis=0,dtype=np.float64) for x in arrays)/n
    variance = sum(np.square(x-mean).sum(axis=0,dtype=np.float64) for x in arrays)/n
    return mean.astype(np.float32), np.maximum(np.sqrt(variance), .05).astype(np.float32)


def standardize(recording, mean_x, scale_x, mean_y, scale_y):
    recording.x -= mean_x
    recording.x /= scale_x
    np.clip(recording.x,-6,6,out=recording.x)
    recording.y -= mean_y
    recording.y /= scale_y


def source_blocks(recordings):
    return [(i,start) for i,recording in enumerate(recordings) for start in range(0,len(recording.x),CORE)]


def train_epoch(model, recordings, blocks, rate):
    total, count = 0., 0
    for i in range(0,len(blocks),BATCH):
        xs, octets, ys, valids = [], [], [], []
        for seq_idx,start in blocks[i:i+BATCH]:
            record=recordings[seq_idx]
            absolute=start+OFFSETS
            idx=np.clip(absolute,0,len(record.x)-1)
            xs.append(record.x[idx])
            octets.append(record.octets[idx])
            ys.append(record.y[idx])
            valids.append(INTERIOR & (absolute<len(record.x)))
        valid=np.stack(valids)
        loss=model.train_batch(np.stack(xs),np.stack(octets),np.stack(ys),valid,rate)
        frames=int(valid.sum())
        total+=loss*frames
        count+=frames
    if not np.isfinite(total):
        raise ValueError("non-finite training loss")
    return dict(learning_rate=rate, frames=count, standardized_band_mse=total/count)


def predict_source(model, x, octets):
    """The prediction entry point accepts only a single recording's direct features."""
    starts=np.arange(0,len(x),CORE)
    chunks=[]
    for i in range(0,len(starts),BATCH):
        ix=np.clip(starts[i:i+BATCH,None]+OFFSETS,0,len(x)-1)
        chunks.append(model.predict(x[ix],octets[ix])[:,HALO:HALO+CORE].reshape(-1,32))
    return np.concatenate(chunks)[:len(x)]


def shuffled_spectrum(bands, modes, fold):
    order=np.arange(len(bands))
    for mode in np.unique(modes):
        indices=np.flatnonzero(modes==mode)
        order[indices]=np.random.default_rng([SEED,2,fold,int(mode)]).permutation(indices)
    return bands[order]


def measure(estimate, truth, pcm, fold):
    rendered=prior.synthesize(estimate,fold)
    if not np.isfinite(rendered).all() or rendered.shape!=pcm.shape:
        raise ValueError("invalid synthesized waveform")
    np.random.seed(SEED+fold)
    error=estimate.astype(np.float64)-truth.astype(np.float64)
    centered=error-error.mean(axis=1,keepdims=True)
    factor=20/np.log(10)
    return dict(estoi=float(stoi(pcm.astype(np.float64),rendered,prior.RATE,extended=True)),
                centered_band_rmse_db=float(factor*np.median(np.sqrt(np.mean(centered**2,axis=1)))),
                uncentered_band_rmse_db=float(factor*np.median(np.sqrt(np.mean(error**2,axis=1)))),
                bands_sha256=array_hash(estimate,"<f4"), in_memory_pcm_sha256=array_hash(rendered,"<f8"))


def run(args):
    corpus, manifest=training_data(args.cache)
    source_spectra=[r.y for r in corpus]
    low=np.min([y.min(axis=0) for y in source_spectra],axis=0)
    high=np.max([y.max(axis=0) for y in source_spectra],axis=0)
    mean_x,scale_x=stats([r.x for r in corpus])
    mean_y,scale_y=stats(source_spectra)
    for seq in corpus:
        standardize(seq,mean_x,scale_x,mean_y,scale_y)
    model=TemporalModel(SEED)
    blocks=source_blocks(corpus)
    if len(corpus)!=16 or sum(len(r.x) for r in corpus)!=192000 or len(blocks)!=2000:
        raise ValueError("incomplete training cohort")
    pretrain_trace=[]
    for epoch in range(12):
        order=np.random.default_rng([SEED,0,epoch]).permutation(len(blocks))
        record=train_epoch(model,corpus,[blocks[i] for i in order],.0008 if epoch<8 else .0003)
        if record["frames"]!=192000:
            raise ValueError("partial pretraining epoch")
        pretrain_trace.append(record)
        print(f"Seoul epoch {epoch+1} MSE {record['standardized_band_mse']:.5f}",flush=True)
    pretrained_hash=model.fingerprint()

    baseline_file=SEOUL_STUDY/"receipt.json"
    past=json.loads(baseline_file.read_text())["folds"]
    development=[]
    references=[]
    for ref in past:
        home=args.a1/ref["target"]
        stream,raw=home/"speech.192",home/"clean.pcm"
        if DIGEST(stream)!=ref["stream_sha256"] or DIGEST(raw)!=ref["pcm_sha256"]:
            raise ValueError("A1 target provenance mismatch")
        pcm=np.fromfile(raw,"<i2")
        x,octets,y=arrays(direct_words(stream),pcm)
        if len(x)!=ref["frames"]:
            raise ValueError("A1 duration changed")
        seq=Sequence(ref["target"],x,octets,y.copy())
        standardize(seq,mean_x,scale_x,mean_y,scale_y)
        development.append(seq)
        references.append((y,pcm))

    folds=[]
    for fold,target in enumerate(development):
        donors=[r for i,r in enumerate(development) if i!=fold]
        mix=corpus+donors
        other=[(i+len(corpus),s) for i,s in source_blocks(donors)]
        net=model.copy_for_adaptation()
        trace=[]
        for epoch in range(12):
            rng=np.random.default_rng([SEED,1,fold,epoch])
            rehearsal=rng.choice(len(blocks),len(other),replace=False)
            epoch_blocks=other+[blocks[i] for i in rehearsal]
            rng.shuffle(epoch_blocks)
            trace.append(train_epoch(net,mix,epoch_blocks,.00025 if epoch<8 else .00010))
        prediction=predict_source(net,target.x,target.octets)*scale_y+mean_y
        np.clip(prediction,low,high,out=prediction)
        control=shuffled_spectrum(prediction,target.octets[:,0],fold)
        # The target PCM and acoustic reference bands enter scoring only after inference is complete.
        truth,pcm=references[fold]
        ordered=measure(prediction,truth,pcm,fold)
        shuffled=measure(control,truth,pcm,fold)
        oracle=measure(truth,truth,pcm,fold)
        previous=past[fold]
        folds.append(dict(target=target.name,frames=len(truth),samples=len(pcm),
                          stream_sha256=previous["stream_sha256"],pcm_sha256=previous["pcm_sha256"],
                          adaptation_donors=[r.name for r in donors],adaptation_epochs=trace,
                          adapted_weights_sha256=net.fingerprint(),ordered=ordered,within_exact_mode_shuffle=shuffled,
                          reference_bands_same_vocoder=oracle,
                          previous_seoul_forest_estoi=previous["nonlinear"]["estoi"],
                          previous_augmented_ridge_estoi=previous["published_ridge_estoi"],
                          gain_vs_shuffle=ordered["estoi"]-shuffled["estoi"],
                          gain_vs_forest=ordered["estoi"]-previous["nonlinear"]["estoi"],
                          gain_vs_ridge=ordered["estoi"]-previous["published_ridge_estoi"]))
        print(f"{target.name} eSTOI {ordered['estoi']:.4f}",flush=True)
    medians={k:float(np.median([r[k]["estoi"] for r in folds])) for k in
             ("ordered","within_exact_mode_shuffle","reference_bands_same_vocoder")}
    gains={k:float(np.median([r[k] for r in folds])) for k in ("gain_vs_shuffle","gain_vs_forest","gain_vs_ridge")}
    material=gains["gain_vs_ridge"]>=.03
    gate=bool(material and medians["ordered"]>=.60 and folds[0]["ordered"]["estoi"]>=.60 and
              min(r["gain_vs_shuffle"] for r in folds)>0 and gains["gain_vs_shuffle"]>=.05)
    files=[Path(__file__),HERE/"network.py",HERE/"protocol.md",baseline_file,
           GENERAL/"receipt.json",prior.HERE/"oracle_bands_receipt.json"]
    result=dict(method="Seoul temporal convolution with learned received-octet embeddings",seed=SEED,
                parameter_count=sum(int(v.size) for v in model.parameters.values()),
                training_centers_per_epoch=192000,pretraining_blocks=len(blocks),training_sources=manifest["recordings"],
                pretraining_epochs=pretrain_trace,pretrained_weights_sha256=pretrained_hash,
                training_mean_input_sha256=array_hash(mean_x,"<f4"),training_scale_input_sha256=array_hash(scale_x,"<f4"),
                training_mean_bands_sha256=array_hash(mean_y,"<f4"),training_scale_bands_sha256=array_hash(scale_y,"<f4"),
                folds=folds,median_estoi=medians,median_paired=gains,material_improvement=material,
                demonstration_qualified=gate, software={n:version(n) for n in ("numpy","scipy","pystoi")},
                hashes={**manifest["hashes"],**{str(f.relative_to(prior.ROOT)):DIGEST(f) for f in files}})
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    work=prior.ROOT/"work/dec01-iq"
    parser.add_argument("--cache",type=Path,default=work/"seoul-temporal/features")
    parser.add_argument("--a1",type=Path,default=work/"issue4-acelp/run1")
    parser.add_argument("--output",type=Path,default=HERE/"receipt.json")
    with threadpool_limits(limits=1):
        run(parser.parse_args())
