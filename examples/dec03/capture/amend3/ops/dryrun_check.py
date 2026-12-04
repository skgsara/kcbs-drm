#!/usr/bin/env python3
"""Checker for the amendment-3 live dry run (consult memo C.5). Operational test, not a protocol file.

  dryrun_check.py --predict RUN    print the predictions from RUN/plan.json alone (written before the loops start)
  dryrun_check.py RUN              check the finished run; exit 0 if every C.5 criterion passes, else 1

Reads only RUN/plan.json, RUN/events.jsonl (launch, kill, exit times written by dryrun.sh), the receipts' status
fields (requested_seconds, sample_seconds, wall_seconds, error) and file names / sizes. Never opens a WAV or a
timing file. The first label of each receiver plays the 6140 (candidate) role, the second the 6100 (partner) role;
pairing uses the rules of run_capture_eval2.sh step 1 (partner = nearest partner stamp within 10 s with a non-empty
WAV, both >= 140 s, partner ends no more than 10 s before the candidate), without the carrier screen.
"""
import datetime as d
import glob
import json
import os
import sys
import time

RESTART_MAX = 8.0   # C.5 "restarts within about 5 s": kill -> top of the next pass (recorder exit + sleep 3)


def hms(t):
    return time.strftime("%H:%M:%S", time.gmtime(int(t)))


def st(t):
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(int(t)))


def ep(stamp):
    return int(d.datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=d.timezone.utc).timestamp())


class Plan:
    def __init__(self, run):
        p = json.load(open(os.path.join(run, "plan.json")))
        self.__dict__.update(p)
        self.cells = []
        b = self.anchor
        while b < self.end:
            stop = min(b + self.seg, self.end)
            self.cells.append((b, stop, stop - b - self.guard))
            b += self.seg
        self.labels = [l for r in self.receivers.values() for l in r]

    def stop_after(self, t):  # memo B.2: first boundary ANCHOR + k*SEG strictly after t, or END if earlier
        b = t + self.seg - ((t - self.anchor) % self.seg)
        return min(b, self.end)

    def recordable(self):
        return [(k, b, stop, dur) for k, (b, stop, dur) in enumerate(self.cells) if dur >= self.min]

    def kills(self):  # [(cell index k, offset, [labels])]
        return [(1, self.k2, self.kill2), (2, self.k3, self.kill3)]

    def after_kill(self, k, off):  # "restart", "wait" or "either" for a drop at offset off in cell k
        b, stop, _ = self.cells[k]
        left = stop - (b + off)
        if left >= self.min + self.guard + 15:
            return "restart"
        if left < self.min + self.guard + 3:
            return "wait"
        return "either"

    def exit_time(self):  # predicted exit of a loop without late drops
        last_b, last_stop, last_dur = self.cells[-1]
        return self.end if last_dur >= self.min else last_b


def predict(plan):
    P = {"cells": [], "stamps": {}, "pairs": {}, "exit": plan.exit_time()}
    for k, (b, stop, dur) in enumerate(plan.cells):
        P["cells"].append(dict(k=k + 1, start=b, stop=stop, dur=dur, recorded=dur >= plan.min))
    killed = {}  # (k, label) -> offset
    for k, off, labs in plan.kills():
        for l in labs:
            killed[(k, l)] = off
    for l in plan.labels:
        s = []
        for k, b, stop, dur in plan.recordable():
            if (k, l) in killed:
                off = killed[(k, l)]
                s.append((b, "killed at +%d s" % off))
                a = plan.after_kill(k, off)
                s.append((None, {"restart": "restart ~+%d s, sliver to %s" % (off + 4, hms(stop - plan.guard)),
                                 "wait": "waits to %s (under 150 s left)" % hms(stop), "either": "restart or wait"}[a]))
            else:
                s.append((b, "%d s" % dur))
        P["stamps"][l] = s
    for rx, (cand, part) in plan.receivers.items():
        pr = []
        for k, b, stop, dur in plan.recordable():
            kc, kp = (k, cand) in killed, (k, part) in killed
            if not kc and not kp:
                pr.append((b, "pair", dur))
            elif kc and kp and killed[(k, cand)] == killed[(k, part)]:
                off = killed[(k, cand)]
                pr.append((b, "pair" if off - 10 >= plan.min else "short", off))
            elif kc:
                off = killed[(k, cand)]
                pr.append((b, "pair" if off - 10 >= plan.min else "short", off))
            else:
                off = killed[(k, part)]
                pr.append((b, "short" if off - 10 < plan.min else ("pair" if off >= dur - 10 else "covers"), dur))
        P["pairs"][rx] = pr
    return P


def print_predictions(plan, P):
    print("ANCHOR %s, END %s, SEG %d, GUARD %d, MIN %d" % (hms(plan.anchor), hms(plan.end), plan.seg, plan.guard, plan.min))
    for c in P["cells"]:
        print("  cell %d: %s-%s, dur %d s: %s" % (c["k"], hms(c["start"]), hms(c["stop"]), c["dur"],
                                                 "recorded" if c["recorded"] else "NOT recorded (dur < 140; loops exit at %s)" % hms(c["start"])))
    for k, off, labs in plan.kills():
        b = plan.cells[k][0]
        print("  kill at %s (cell %d + %d s): %s -> %s" % (hms(b + off), k + 1, off, " ".join(labs), plan.after_kill(k, off)))
    for l in plan.labels:
        print("  %-17s %s" % (l, "; ".join((st(b)[9:] + " " + w) if b else w for b, w in P["stamps"][l])))
    for rx, pr in P["pairs"].items():
        n = sum(1 for _, v, _ in pr if v == "pair")
        print("  pairs %s: %d of %d cells: %s" % (rx, n, len(pr), ", ".join("%s %s" % (st(b)[9:], v) for b, v, _ in pr)))
    print("  loops exit at about %s (within 15 s; earlier only after a drop that leaves under 150 s before END)" % hms(P["exit"]))


def load(run, plan):
    R = {}
    for l in plan.labels:
        R[l] = []
        for j in sorted(glob.glob(os.path.join(run, l + "-*.wav.json"))):
            stamp = os.path.basename(j)[len(l) + 1:-len(".wav.json")]
            wav = j[:-len(".json")]
            txt = open(j).read()
            if not txt.strip():
                r = None
            else:
                try:
                    r = json.loads(txt)
                    r = {k: r.get(k) for k in ("requested_seconds", "sample_seconds", "wall_seconds", "error")}
                except ValueError:
                    r = "notjson"
            R[l].append(dict(stamp=stamp, t=ep(stamp), r=r, wav=wav, wav_size=os.path.getsize(wav) if os.path.exists(wav) else -1,
                             timing=os.path.exists(wav + ".timing.csv")))
    return R


def secs(seg):
    r = seg["r"]
    return float(r.get("sample_seconds") or 0) if isinstance(r, dict) else 0.0


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--predict":
        plan = Plan(sys.argv[2])
        print_predictions(plan, predict(plan))
        return 0
    run = sys.argv[1]
    plan = Plan(run)
    P = predict(plan)
    E = [json.loads(x) for x in open(os.path.join(run, "events.jsonl")) if x.strip()]
    R = load(run, plan)
    kills = [e for e in E if e["ev"] == "kill"]
    esc = {(e["label"]) for e in E if e["ev"] == "escalate"}
    kfile = {e["file"]: e for e in kills}
    res = []

    def verdict(name, ok, lines):
        res.append((name, ok))
        print("%s  %s" % ("PASS" if ok else "FAIL", name))
        for x in lines:
            print("      " + x)

    print("dry run %s: ANCHOR %s, END %s, SEG %d" % (os.path.basename(run.rstrip("/")), hms(plan.anchor), hms(plan.end), plan.seg))
    print("receipts (label stamp requested sample wall error; wav bytes>0; timing file):")
    for l in plan.labels:
        for s in R[l]:
            r = s["r"]
            desc = "(empty receipt)" if r is None else "(not JSON)" if r == "notjson" else "%s %s %s %s" % (
                r["requested_seconds"], r["sample_seconds"], r["wall_seconds"], r["error"] or "-")
            print("  %-17s %s %s; wav %s; timing %s%s" % (l, s["stamp"][9:], desc, "yes" if s["wav_size"] > 0 else "NO",
                                                     "yes" if s["timing"] else "NO", "  [killed]" if os.path.basename(s["wav"]) in kfile else ""))
    print()
    rec = plan.recordable()
    # 1. post-boundary stamps on the grid; every other stamp is a restart after a drop
    lines, ok = [], True
    for l in plan.labels:
        for k, b, stop, dur in rec:
            hit = [s for s in R[l] if b <= s["t"] <= b + 1]
            if not hit:
                ok = False; lines.append("%s: no stamp at boundary %s (cell %d)" % (l, hms(b), k + 1))
        for i, s in enumerate(R[l]):
            on = any(b <= s["t"] <= b + 1 for _, b, _, _ in rec)
            if not on:
                q = R[l][i - 1] if i > 0 else None  # the segment just before must have dropped (error or empty receipt)
                why = q if q is not None and (q["r"] is None or isinstance(q["r"], dict) and q["r"].get("error")) else None
                if why is None:
                    ok = False; lines.append("%s: stamp %s is off the grid and follows no drop" % (l, s["stamp"]))
                else:
                    lines.append("%s: %s is a restart after the drop of %s" % (l, s["stamp"][9:], why["stamp"][9:]))
    verdict("C.5-1 every post-boundary stamp is on the grid (stamp - boundary 0 or 1 s)", ok, lines)
    # 2. paired loops' stamps differ by at most 1 s
    lines, ok = [], True
    for rx, (c, p) in plan.receivers.items():
        for k, b, stop, dur in rec:
            sc = [s["t"] for s in R[c] if b <= s["t"] <= b + 1]
            sp = [s["t"] for s in R[p] if b <= s["t"] <= b + 1]
            if sc and sp:
                dt = sc[0] - sp[0]
                lines.append("%s cell %d: %s / %s, diff %+d s" % (rx, k + 1, st(sc[0])[9:], st(sp[0])[9:], dt))
                ok = ok and abs(dt) <= 1
            else:
                ok = False; lines.append("%s cell %d: boundary stamp missing (%s / %s)" % (rx, k + 1, sc, sp))
    verdict("C.5-2 paired loops' boundary stamps differ by at most 1 s", ok, lines)
    # 3. complete segments: sample = requested = stop - stamp - 10; wall - sample < 10
    lines, ok, n = [], True, 0
    for l in plan.labels:
        for s in R[l]:
            r = s["r"]
            if not isinstance(r, dict) or r.get("error"):
                continue
            n += 1
            want = plan.stop_after(s["t"]) - s["t"] - plan.guard
            good = r["requested_seconds"] == want and abs(float(r["sample_seconds"]) - want) < 0.01
            lag = float(r["wall_seconds"]) - float(r["sample_seconds"])
            if not good or lag >= 10:
                ok = False
                lines.append("%s %s: requested %s sample %s want %d; wall - sample %.2f" % (l, s["stamp"][9:], r["requested_seconds"], r["sample_seconds"], want, lag))
            else:
                lines.append("%s %s: %d s = %s - %s - 10; wall - sample %.2f s" % (l, s["stamp"][9:], want, hms(plan.stop_after(s["t"])), s["stamp"][9:], lag))
    ok = ok and n > 0
    verdict("C.5-3 complete segments have sample_seconds = stop - stamp - 10 and wall - sample < 10 s (%d segments)" % n, ok, lines)
    # 4. after each kill: restart within about 5 s, or wait when under 150 s remain; in step at the next boundary
    lines, ok = [], True
    for k, off, labs in plan.kills():
        b, stop, _ = plan.cells[k]
        want = plan.after_kill(k, off)
        for l in labs:
            ke = [e for e in kills if e["label"] == l and e["cell"] == k + 1]
            if not ke:
                ok = False; lines.append("%s cell %d: no kill recorded (events: %s)" % (l, k + 1, [e for e in E if e.get("label") == l and e["ev"] != "launch"]))
                continue
            t = ke[0]["t"]
            seg = [s for s in R[l] if os.path.basename(s["wav"]) == ke[0]["file"]]
            r = seg[0]["r"] if seg else "missing"
            if isinstance(r, dict) and str(r.get("error") or "").startswith("KeyboardInterrupt"):
                rd = "receipt error %s, sample %.1f s" % (r["error"], float(r["sample_seconds"]))
            elif r is None and l in esc:
                rd = "empty receipt (SIGTERM after SIGINT was not enough)"
            else:
                ok = False; rd = "UNEXPECTED receipt %s" % (r,)
            nxt = [s for s in R[l] if s["t"] > t]
            first = nxt[0] if nxt else None
            if first and first["t"] <= t + RESTART_MAX and first["t"] < stop:
                got = "restart"; how = "restart at %s, %.1f s after the kill, requested %s s" % (first["stamp"][9:], first["t"] - t, (first["r"] or {}).get("requested_seconds") if isinstance(first["r"], dict) else "?")
            elif first is None or first["t"] >= stop:
                got = "wait"; how = "no stamp until %s (waited)" % (first["stamp"][9:] if first else "the end")
            else:
                got = "late"; how = "next stamp %s, %.1f s after the kill (late restart)" % (first["stamp"][9:], first["t"] - t)
            step = stop >= plan.end or plan.cells[k + 1][2] < plan.min or any(stop <= s["t"] <= stop + 1 for s in R[l])
            good = (got == want or want == "either" and got in ("restart", "wait")) and step and rd[:10] != "UNEXPECTED"
            ok = ok and good
            lines.append("%s cell %d kill at %s (+%.1f s): %s; %s (expected %s); in step at %s: %s" % (
                l, k + 1, hms(t), t - b, rd, how, want, hms(stop), "yes" if step else "NO"))
    verdict("C.5-4 after each kill the loop restarts within about 5 s or waits (under 150 s left), and is in step at the next boundary", ok, lines)
    # 5. no error other than the induced ones; timing files exist
    lines, ok = [], True
    for l in plan.labels:
        for s in R[l]:
            name, r = os.path.basename(s["wav"]), s["r"]
            induced = name in kfile
            if r == "notjson":
                ok = False; lines.append("%s: receipt is not JSON" % name)
            elif r is None and not (induced and l in esc):
                ok = False; lines.append("%s: empty receipt (not an escalated kill)" % name)
            elif isinstance(r, dict) and r.get("error") and not induced:
                ok = False; lines.append("%s: error %s (not induced: a receiver or network drop; judge its B.2 handling above)" % (name, r["error"]))
            if not s["timing"]:
                ok = False; lines.append("%s: no timing file" % name)
    n = sum(len(v) for v in R.values())
    lines.append("%d receipts, %d induced kills, %d escalated" % (n, len(kills), len(esc)))
    verdict("C.5-5 receipts carry no error other than the induced ones, and timing files exist", ok, lines)
    # 6. all loops exit within 15 s of END (or of the predicted earlier exit); no recorder left
    lines, ok = [], True
    ex = {e["label"]: e["t"] for e in E if e["ev"] == "exit"}
    for l in plan.labels:
        if l not in ex:
            ok = False; lines.append("%s: no exit recorded" % l); continue
        dt = ex[l] - P["exit"]
        good = abs(dt) <= 15
        if not good and dt < 0 and R[l] and isinstance(R[l][-1]["r"], dict) and R[l][-1]["r"].get("error") \
                and R[l][-1]["t"] + float(R[l][-1]["r"]["wall_seconds"]) >= plan.end - 165:
            good = True; lines.append("%s: early exit after a drop that left under 150 s before END (B.2)" % l)
        ok = ok and good
        lines.append("%s exited %s, %+.1f s from the predicted %s (END %s)" % (l, hms(ex[l]), dt, hms(P["exit"]), hms(plan.end)))
    left = [e["n"] for e in E if e["ev"] == "recorders_left"]
    over = [e["label"] for e in E if e["ev"] == "overrun"]
    ok = ok and left == [0] and not over
    lines.append("recorders of the run left after the loops exited: %s; loops killed at END + 90 s: %s" % (left, over or "none"))
    verdict("C.5-6 all loops exit within 15 s of the predicted exit, and no recorder is left", ok, lines)
    # 7. frozen pairing rules give the pairs predicted in advance
    lines, ok = [], True
    for rx, (c, p) in plan.receivers.items():
        got, paired = [], 0.0
        for s in R[c]:
            best = None
            for q in R[p]:
                dt = abs(q["t"] - s["t"])
                if dt <= 10 and (best is None or dt < best[0]):
                    best = (dt, q)
            if s["wav_size"] < 0:
                continue
            if best is None or best[1]["wav_size"] <= 0:
                v = "nopartner"
            elif min(secs(s), secs(best[1])) < plan.min:
                v = "short"
            elif not (best[1]["t"] + secs(best[1]) >= s["t"] + secs(s) - 10):
                v = "covers"
            else:
                v = "pair"; paired += secs(s)
            got.append((s["t"], v))
            lines.append("%s %s %.1f s: %s%s" % (rx, s["stamp"][9:], secs(s), v, "" if best is None else " (partner %s, %.1f s)" % (best[1]["stamp"][9:], secs(best[1]))))
        want = sorted(b for b, v, _ in P["pairs"][rx] if v == "pair")
        have = sorted(t for t, v in got if v == "pair")
        lines.append("%s: %d pairs, paired candidate seconds %.1f; predicted %d pairs at %s; got %s" % (
            rx, len(have), paired, len(want), " ".join(st(x)[9:] for x in want), " ".join(st(x)[9:] for x in have)))
        ok = ok and have == want
    verdict("C.5-7 the frozen pairing rules give the pairs predicted in advance", ok, lines)
    allok = all(o for _, o in res)
    print("\nDRY RUN %s: %d of %d C.5 criteria passed" % ("PASSED" if allok else "FAILED", sum(1 for _, o in res if o), len(res)))
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
