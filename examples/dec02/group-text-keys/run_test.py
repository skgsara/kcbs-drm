"""One-shot TEST evaluation of the frozen per-group text-tail key solver (see protocol.md).

    python examples/dec02/group-text-keys/run_test.py OUTDIR
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import role0_flags  # noqa: E402
from group_text_keys import TextModel, solve_and_audit  # noqa: E402
from tail_fill_audit import read_groups  # noqa: E402

REF = ROOT/'contrib/kcbsdrm/reference'
TEST = {
    'nov25-2242': (['sf_2026-11-25_2242KST_3205_hl5ntr.bin'], 'keys_records_2026-11-25_2242KST_3205_hl5ntr.npz'),
    'nov26-0500': (['sf_2026-11-26_0500KST_3205_hl5ntr.bin'], 'keys_records_2026-11-26_0500KST_3205_hl5ntr.npz'),
    'nov26-0642': (['sf_2026-11-26_0642KST_merged.bin'], 'keys_records_2026-11-26_0642KST_merged.npz'),
    'nov26-1008': (['sf_2026-11-26_1008KST_merged.bin'], 'keys_records_2026-11-26_1008KST_merged.npz'),
}


def text(t):
    return t.tobytes().decode('utf-16le', 'replace').replace('\r', '\\r').replace('\n', '\\n')


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    model = TextModel.load(ROOT/'models/kcbs-text-keys-v1.npz')
    report = {}
    for name, (sfs, labels) in TEST.items():
        counters, du, _, conflicts, _ = read_groups([REF/s for s in sfs])
        summary = solve_and_audit(counters, du, model, out/f'{name}-keys.npz')
        z = np.load(out/f'{name}-keys.npz')
        lab = np.load(REF/labels)
        label = {int(c): k for c, k, v in zip(lab['counters'], lab['ks'], lab['verified']) if v.all()}
        acc = z['accepted']
        agree, dis = 0, []
        for i, c in enumerate(counters):
            if not acc[i] or int(c) not in label:
                continue
            if bytes(z['ks'][i][:11]) == bytes(label[int(c)][:11]):
                agree += 1
            else:
                dis.append(i)
        rows = []
        if dis:
            fl = role0_flags([(du[i], label[int(counters[i])]) for i in dis] + [(du[i], z['ks'][i]) for i in dis])
            for n, i in enumerate(dis):
                c = int(counters[i])
                rows.append(dict(counter=c, margin=float(z['margin_bytes0_11'][i]),
                                 label_flags=int(fl[n]), solver_flags=int(fl[len(dis)+n]),
                                 label_text=[text(du[i, p, 698:714] ^ label[c]) for p in range(3)],
                                 solver_text=[text(du[i, p, 698:714] ^ z['ks'][i]) for p in range(3)]))
        labelled_complete = sum(int(c) in label for c in counters)
        report[name] = dict(complete_groups=len(counters), accepted=int(acc.sum()),
                            accepted_fraction=round(float(acc.mean()), 4),
                            labelled_complete=labelled_complete,
                            accepted_labelled=agree+len(dis), agree_ks0_10=agree,
                            disagreements=rows, solve=summary)
        print(name, json.dumps({k: v for k, v in report[name].items() if k != 'disagreements'}), flush=True)
        for r in rows:
            print(json.dumps(r, ensure_ascii=False), flush=True)
    (out/'report.json').write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1])
