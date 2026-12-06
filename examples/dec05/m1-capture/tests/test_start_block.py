"""start_block.sh block records (ANALYSIS-SPEC 1.6 item 6, 4.9 item 0): start_end.txt and the recorded-blocks registry.

The script is copied into a throwaway tree whose record_loop_grid.sh is a stub, so no recorder, receiver or network is used.
START is a few seconds in the past so that the script does not wait.
"""
import os
import shutil
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "start_block.sh"
NOW = datetime.now(timezone.utc)

pytestmark = pytest.mark.skipif((NOW.hour == 23 and NOW.minute > 25) or (NOW.hour == 0 and NOW.minute == 0),
                                reason="a block must not cross midnight UTC")


@pytest.fixture()
def tree(tmp_path):
    d = tmp_path / "examples" / "dec05" / "m1-capture"
    d.mkdir(parents=True)
    shutil.copy(SCRIPT, d / "start_block.sh")
    loop = tmp_path / "examples" / "dec03" / "capture" / "amend3"
    loop.mkdir(parents=True)
    # the stub records its arguments and whether the block records already existed when it was launched (cwd = tree root)
    (loop / "record_loop_grid.sh").write_text(
        '#!/bin/bash\necho "$@" >> "$5/stub-loops.log"\n'
        '[ -f "$5/start_end.txt" ] && [ -s examples/dec05/m1-capture/results/session/recorded-blocks.txt ] && echo order-ok >> "$5/stub-order.log"\n')
    return tmp_path


def run(tree, start, end, out="out"):
    p = subprocess.run(["bash", str(tree / "examples/dec05/m1-capture/start_block.sh"), start, end, str(tree / out)],
                       capture_output=True, text=True, timeout=60)
    return p


def times():
    start = (datetime.now(timezone.utc) - timedelta(seconds=5)).replace(microsecond=0)
    end = (start + timedelta(minutes=20)).strftime("%H:%M")
    return start, end


def reg(tree):
    f = tree / "examples/dec05/m1-capture/results/session/recorded-blocks.txt"
    return f.read_text().splitlines() if f.exists() else []


def test_first_start_writes_start_end_and_registry_line(tree):
    start, end = times()
    s_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    p = run(tree, s_iso, end)
    assert p.returncode == 0, p.stderr
    se = (tree / "out" / "start_end.txt").read_text()
    end_iso = datetime.strptime(start.strftime("%F ") + end, "%Y-%m-%d %H:%M").strftime("%Y-%m-%dT%H:%M:00Z")
    assert se == f"start_utc={s_iso}\nend_utc={end_iso}\nend_hhmm={end}\n"
    assert reg(tree) == [f"{start.strftime('%Y%m%dT%H%M%SZ')},{s_iso},{end_iso}"]
    time.sleep(1.0)
    assert len((tree / "out" / "stub-loops.log").read_text().splitlines()) == 4  # the four loops of the registered list
    # the records exist before any loop is launched (all four loops saw start_end.txt and a non-empty registry)
    assert len((tree / "out" / "stub-order.log").read_text().splitlines()) == 4


def test_compact_start_gives_the_same_block_id(tree):
    start, end = times()
    p = run(tree, start.strftime("%Y%m%dT%H%M%SZ"), end)
    assert p.returncode == 0, p.stderr
    assert reg(tree)[0].split(",")[0] == start.strftime("%Y%m%dT%H%M%SZ")
    assert reg(tree)[0].split(",")[1] == start.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_restart_of_the_same_block_adds_no_second_line(tree):
    start, end = times()
    s_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert run(tree, s_iso, end).returncode == 0
    before = ((tree / "out" / "start_end.txt").read_bytes(), reg(tree))
    time.sleep(1.0)
    p = run(tree, s_iso, end)
    assert p.returncode == 0, p.stderr
    assert ((tree / "out" / "start_end.txt").read_bytes(), reg(tree)) == before and len(reg(tree)) == 1


def test_other_end_for_the_same_outdir_is_refused_and_changes_nothing(tree):
    start, end = times()
    s_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert run(tree, s_iso, end).returncode == 0
    time.sleep(1.0)
    other = (start + timedelta(minutes=30)).strftime("%H:%M")
    before = ((tree / "out" / "start_end.txt").read_bytes(), reg(tree))
    p = run(tree, s_iso, other)
    assert p.returncode == 2 and "start_end.txt" in p.stderr
    assert ((tree / "out" / "start_end.txt").read_bytes(), reg(tree)) == before


def test_registry_line_with_other_values_is_refused_before_any_loop_starts(tree):
    start, end = times()
    s_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    r = tree / "examples/dec05/m1-capture/results/session/recorded-blocks.txt"
    r.parent.mkdir(parents=True)
    r.write_text(f"{start.strftime('%Y%m%dT%H%M%SZ')},{s_iso},1999-01-01T00:00:00Z\n")
    p = run(tree, s_iso, end, out="out2")
    assert p.returncode == 2 and "already holds block" in p.stderr
    time.sleep(0.5)
    assert not (tree / "out2" / "stub-loops.log").exists()
    assert r.read_text().count("\n") == 1


def test_two_blocks_make_two_lines_in_start_order(tree):
    start, end = times()
    a = start - timedelta(minutes=3)
    assert run(tree, a.strftime("%Y-%m-%dT%H:%M:%SZ"), end, out="o1").returncode == 0
    assert run(tree, start.strftime("%Y-%m-%dT%H:%M:%SZ"), end, out="o2").returncode == 0
    ids = [l.split(",")[0] for l in reg(tree)]
    assert ids == [a.strftime("%Y%m%dT%H%M%SZ"), start.strftime("%Y%m%dT%H%M%SZ")]


def test_refusals_of_the_original_script_still_hold(tree):
    start, _ = times()
    s_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    near_end = (datetime.now(timezone.utc) + timedelta(minutes=5)).strftime("%H:%M")
    p = run(tree, s_iso, near_end)
    assert p.returncode == 2 and "refused" in p.stderr and reg(tree) == []
    assert run(tree, "2026-12-06", "10:00").returncode == 2
    assert run(tree, s_iso, "25").returncode == 2


def test_stale_start_end_is_refused_before_the_wait_and_nothing_is_written(tree):
    start = (datetime.now(timezone.utc) + timedelta(seconds=25)).replace(microsecond=0)  # a post-wait refusal would sleep 30 s
    end = (start + timedelta(minutes=20)).strftime("%H:%M")
    out = tree / "fresh"
    out.mkdir()
    (out / "start_end.txt").write_text("start_utc=1999-01-01T00:00:00Z\nend_utc=1999-01-01T01:00:00Z\nend_hhmm=01:00\n")
    t0 = time.monotonic()
    p = run(tree, start.strftime("%Y-%m-%dT%H:%M:%SZ"), end, out="fresh")
    assert time.monotonic() - t0 < 10
    assert p.returncode == 2 and "start_end.txt" in p.stderr
    assert reg(tree) == [] and not (out / "stub-loops.log").exists()


def test_conflicting_registry_line_is_refused_before_the_wait(tree):
    start = (datetime.now(timezone.utc) + timedelta(seconds=25)).replace(microsecond=0)
    end = (start + timedelta(minutes=20)).strftime("%H:%M")
    r = tree / "examples/dec05/m1-capture/results/session/recorded-blocks.txt"
    r.parent.mkdir(parents=True)
    r.write_text(f"{start.strftime('%Y%m%dT%H%M%SZ')},{start.strftime('%Y-%m-%dT%H:%M:%SZ')},1999-01-01T00:00:00Z\n")
    t0 = time.monotonic()
    p = run(tree, start.strftime("%Y-%m-%dT%H:%M:%SZ"), end, out="fresh2")
    assert time.monotonic() - t0 < 10
    assert p.returncode == 2 and "already holds block" in p.stderr
    assert not (tree / "fresh2").exists() and r.read_text().count("\n") == 1


def test_unwritable_registry_location_is_refused_before_the_wait(tree):
    start = (datetime.now(timezone.utc) + timedelta(seconds=25)).replace(microsecond=0)
    end = (start + timedelta(minutes=20)).strftime("%H:%M")
    blocker = tree / "examples/dec05/m1-capture/results"
    blocker.parent.mkdir(parents=True, exist_ok=True)
    blocker.write_text("a file where the results directory should be\n")
    t0 = time.monotonic()
    p = run(tree, start.strftime("%Y-%m-%dT%H:%M:%SZ"), end, out="fresh3")
    assert time.monotonic() - t0 < 10
    assert p.returncode != 0 and not (tree / "fresh3").exists()


def test_start_with_an_offset_is_recorded_in_utc(tree):
    start, end = times()
    plus9 = start.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%dT%H:%M:%S+09:00")
    p = run(tree, plus9, end)
    assert p.returncode == 0, p.stderr
    s_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert reg(tree)[0].split(",")[:2] == [start.strftime("%Y%m%dT%H%M%SZ"), s_iso]
    assert (tree / "out" / "start_end.txt").read_text().splitlines()[0] == f"start_utc={s_iso}"


def test_registry_without_a_final_newline_gets_one_before_the_append(tree):
    start, end = times()
    r = tree / "examples/dec05/m1-capture/results/session/recorded-blocks.txt"
    r.parent.mkdir(parents=True)
    r.write_text("20200101T000000Z,2020-01-01T00:00:00Z,2020-01-01T10:00:00Z")  # hand-edited, no final newline
    assert run(tree, start.strftime("%Y-%m-%dT%H:%M:%SZ"), end).returncode == 0
    lines = reg(tree)
    assert len(lines) == 2 and lines[0].startswith("20200101T000000Z,") and lines[1].startswith(start.strftime("%Y%m%dT%H%M%SZ") + ",")
