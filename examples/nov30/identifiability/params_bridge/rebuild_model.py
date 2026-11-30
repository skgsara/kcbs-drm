"""Rebuild params' field model (the equivalent of `mask_method_params.py --make-corpora --train`).

    python examples/nov30/identifiability/params_bridge/rebuild_model.py [corpora] [train] [--jobs 2]

The frozen script's CLI hard-codes work/benchmark/tasks/dev.T1.inputs.npz and work/methods/params/*, which are
absent here.  This driver calls the same functions with explicit paths:
  mp.corpus_train_streams  (clear consecutive frames of mp.TRAIN_SOURCES; TRAIN_DIR = work/a2/params/train)
  mp.corpus_role0          (role-0 frames of the rebuilt work/a2/params/dev/dev.T1.inputs.npz)
  mp.train_model           (FieldModel + value tables; OWN_ITEM_STREAMS held out exactly as frozen)
and writes the frozen weights (params.freeze.json 'weights_content') to work/a2/params/weights.frozen.json.
train_model pickles the corpus path strings; by default they are given as the frozen paths
(work/methods/params/corpus_*.npz, symlinked to the corpora built here) so model.pkl is comparable byte for byte
with the frozen SHA-256.
Outputs: work/a2/params/model/{corpus_syn.npz, corpus_dev_role0.npz, model.pkl, receipt.json}.
"""
import argparse
import json
import pickle
import time

import numpy as np

from common import DEV_DIR, MODEL, MODEL_DIR, TRAIN_DIR, freeze, mp, sha256, write_frozen_weights


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('steps', nargs='*', default=['corpora', 'train'],
                    help="corpora (= corpus-syn + corpus-dev), corpus-syn, corpus-dev, train")
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--no-frozen-paths', dest='frozen_paths', action='store_false',
                    help='pickle the work/a2 corpus paths instead of the frozen work/methods/params ones')
    a = ap.parse_args()
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    mp.TRAIN_DIR = TRAIN_DIR
    syn, real = MODEL_DIR/'corpus_syn.npz', MODEL_DIR/'corpus_dev_role0.npz'
    rpath = MODEL_DIR/'receipt.json'
    rec = json.loads(rpath.read_text()) if rpath.exists() else {}
    fz = freeze()
    wpath, wsha, wok = write_frozen_weights()
    rec['weights'] = dict(path=str(wpath), sha256=wsha, frozen_sha256=fz['weights_sha256'], identical=wok)
    rec['decoder'] = dict(path=str(mp.BINARY), sha256=sha256(mp.BINARY), frozen_sha256=fz['decoder']['sha256'],
                          identical=sha256(mp.BINARY) == fz['decoder']['sha256'])
    steps = set(a.steps)
    if 'corpora' in steps:
        steps |= {'corpus-syn', 'corpus-dev'}
    held = [i for i, s in enumerate(mp.TRAIN_SOURCES) if s['name'] in mp.OWN_ITEM_STREAMS]
    rec.setdefault('corpora', dict(frozen_note=fz['field_model_trained_on']))
    if 'corpus-syn' in steps:
        t0 = time.time()
        mp.corpus_train_streams(out=syn, jobs=a.jobs)
        cs = np.load(syn)
        rec['corpora']['syn'] = dict(path=str(syn), sha256=sha256(syn), frames=int(len(cs['stream'])),
                                     frames_used_by_model=int((~np.isin(cs['stream'], held)).sum()),
                                     entries=int(len(cs['e_site'])), seconds=round(time.time() - t0, 1))
        print(json.dumps(rec['corpora']['syn'], indent=1), flush=True)
    if 'corpus-dev' in steps:
        t0 = time.time()
        mp.corpus_role0(DEV_DIR/'dev.T1.inputs.npz', real, jobs=a.jobs)
        cr = np.load(real)
        rec['corpora']['dev_role0'] = dict(path=str(real), sha256=sha256(real), frames=int(len(cr['stream'])),
                                           groups=int(len(np.unique(cr['group']))), entries=int(len(cr['e_site'])),
                                           seconds=round(time.time() - t0, 1))
        print(json.dumps(rec['corpora']['dev_role0'], indent=1), flush=True)
    if 'train' in steps:
        t0 = time.time()
        if a.frozen_paths:
            # train_model pickles str(syn) and str(real): give it the frozen paths (work/methods/params/...)
            # as symlinks to the corpora built here, so the pickle can be compared byte for byte.
            links = []
            for src, dst in ((syn, mp.WORK/'corpus_syn.npz'), (real, mp.WORK/'corpus_dev_role0.npz')):
                if dst.exists() and not dst.is_symlink():
                    raise SystemExit(f'{dst} exists and is not a symlink; refusing to replace it')
                if dst.is_symlink():
                    dst.unlink()
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.symlink_to(src)
                links.append(dst)
            mp.train_model(out=MODEL, syn=links[0], real=(links[1],))
        else:
            mp.train_model(out=MODEL, syn=syn, real=(real,))
        with open(MODEL, 'rb') as f:
            m = pickle.load(f)
        fm = m['model']
        rec['model'] = dict(path=str(MODEL), sha256=sha256(MODEL), frozen_sha256=fz['model_sha256'],
                            identical=sha256(MODEL) == fz['model_sha256'], fields=int(len(fm.keys)),
                            neighbour_tables={str(k): len(v) for k, v in fm.nbtab.items()},
                            value_tables=len(m['scales']), seconds=round(time.time() - t0, 1),
                            pickled_corpus_paths=dict(syn=m['syn'], real=m['real']))
        print(json.dumps(rec['model'], indent=1), flush=True)
    rpath.write_text(json.dumps(rec, indent=2))


if __name__ == '__main__':
    main()
