"""Render the independent-verification record of a lane unit from the workflow journal (journal.jsonl of a finished lane run).
Results appear in completion order: builder, verifier, fixer, re-verifier, so idx is the 4-tuple of result positions.
Set M1_WF_DIR to the directory that holds the run folders (<session>/subagents/workflows/); edit the render() calls at the bottom.
Written 2026-12-06 for the records stage2-step4b-review.md and stage2-step7-review.md."""
import json, os, sys
W=os.environ.get("M1_WF_DIR","/root/.claude/projects/-home-user-kcbs-drm/2a24cd7b-e1de-5588-b4b5-0aae174cbeaf/subagents/workflows/")
if not W.endswith("/"): W+="/"
def load(w):
    return [json.loads(l)["result"] for l in open(W+w+"/journal.jsonl") if json.loads(l)["type"]=="result"]
def clean(s):
    return str(s).replace("/home/user/kcbs-drm/examples/dec05/m1-capture/","").replace("/home/user/kcbs-drm/","")
def rel(files): return [clean(f) for f in files]
def render(wf, lane, unit, idx, title, outpath, note):
    r=load(wf); b,v,f,rv=(r[i] for i in idx)
    files=rel(list(dict.fromkeys((b.get("files") or [])+(f.get("files") or []))))
    lines=[]
    A=lines.append
    A(f"# {title}: verification record (2026-12-06)\n")
    A(f"Status: accepted by an independent re-verifier after one fix round. Workflow `{wf}` (lane {lane}, unit {unit}: builder, verifier, fixer, re-verifier).")
    A(f"Files: "+", ".join(f"`{x}`" for x in files)+".\n")
    mv=v.get("mutation_sampling") or {}; mr=rv.get("mutation_sampling") or {}
    tests=f.get("tests") or {}
    A("| item | value |\n|---|---|")
    A(f"| re-verifier verdict | {rv.get('verdict')} |")
    A(f"| tests after the fix round | {tests.get('passed')} passed, {tests.get('failed')} failed, {tests.get('skipped')} skipped |")
    A(f"| first verifier | {v.get('verdict')}, {len(v.get('findings') or [])} findings, mutation {mv.get('planted')} planted / {mv.get('caught')} caught |")
    A(f"| re-verifier mutation sampling | {mr.get('planted')} planted / {mr.get('caught')} caught; {len(mr.get('missed') or [])} survivors listed below |\n")
    A("Re-verifier summary: "+clean(rv.get("summary","")).strip()+"\n")
    A("## Independent runs of the re-verifier\n")
    for x in rv.get("independent_runs") or []: A("- "+clean(x))
    A("\n## Mutants that survived the re-verifier's sampling\n")
    for x in mr.get("missed") or []: A("- "+clean(x))
    A("\n## Residual findings of the re-verifier (all minor unless marked)\n")
    for x in rv.get("findings") or []:
        A(f"- ({x.get('severity')}) `{clean(x.get('where'))}`: {clean(x.get('claim'))} Change: {clean(x.get('change'))}")
    A("\n## Specification gaps reported by the re-verifier\n")
    for x in rv.get("spec_conformance_gaps") or []: A("- "+clean(x))
    A("\n## Deviations reported by the fixer\n")
    for x in f.get("deviations") or []: A("- "+clean(x))
    seen={}
    for src in (b.get("spec_issues") or [], f.get("spec_issues") or []):
        for s in src: seen[(s.get("section"),(s.get("issue") or "")[:80])]=s
    A("\n## Spec issues for the freeze commit (numbered text changes; none edited into the specs)\n")
    for i,s in enumerate(seen.values(),1):
        A(f"{i}. {clean(s.get('section'))} (blocking: {s.get('blocking')}).\n   Issue: {clean(s.get('issue'))}\n   Proposed text: {clean(s.get('proposed_text'))}\n")
    A(note)
    open(outpath,"w").write("\n".join(lines)+"\n")
    print(outpath, len(lines), "lines;", len(seen), "spec issues")
base=os.environ.get("M1_REVIEW_DIR","/home/user/kcbs-drm/examples/dec05/m1-capture/spec-reviews/")
render("wf_cb0ea6bc-6d4","A","a4b",(4,5,6,7),"Stage 2, step 4b (gate drift log, checks C1 to C13)",base+"stage2-step4b-review.md",
  "The builder's and fixer's own reports are the source of the spec issues above; the review verdicts are those of the independent verifier and re-verifier agents.")
render("wf_37dc27b2-c3c","B","b7",(0,1,2,3),"Stage 2, step 7 (orchestrator pieces X1a, X1b, X1c)",base+"stage2-step7-review.md",
  "Step 7 was committed earlier as WIP (unreviewed); this record is the acceptance that drops that label.")
