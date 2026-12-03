# Carousel-v1 check · results

[`protocol.md`](protocol.md) is immutable from the registration commit (`1ed56c8`). `run_check.sh`
refuses to run if it or any other manifest file changes. Results are recorded here.

## Arm M: session M (development evidence; ran 14:16–14:29 UTC, 2026-12-03)

`restore_sessM.py` restored six Edogawa 6140 kHz recordings of 481 s or more from `871ff9c5`. Every
part hash and PCM hash matched the receipts ([segments](results/arm-M-segments.json)). The two
shorter recordings, 239.2 s and 261.7 s, were not eligible. `run_check.sh M` then ran the solver and
v1 once per segment ([log](results/arm-M.log), [summary with per-segment rows](results/arm-M-summary.json)).

| segment | recording (UTC start, s) | received | complete | solver keys | v1 period | v1 keys | agree | conflicts | v1 new |
|---|---|---|---|---|---|---|---|---|---|
| seg01 | 11-28 20:27, 673 | 512 | 510 | 475 | **897** confirmed | 280 | 279 | 1 | 0 |
| seg02 | 11-28 20:43, 3,500 | 1,134 | 1,013 | 937 | **897** confirmed | 565 | 562 | 1 | 2 |
| seg03 | 11-28 21:42, 799 | 29 | 11 | 11 | none | 0 | 0 | 0 | 0 |
| seg04 | 11-28 21:55, 3,500 | 1,578 | 1,084 | 997 | **601** confirmed | 518 | 491 | 1 | 26 |
| seg05 | 11-28 22:54, 2,491 | 1,418 | 1,127 | 1,028 | **601** confirmed | 626 | 596 | 0 | 30 |
| seg06 | 11-28 23:40, 1,187 | 784 | 638 | 586 | **601** confirmed | 302 | 294 | 0 | 8 |
| **total** | | **5,455** | **4,383** | **4,034** | 5 of 6 | **2,291** | **2,222** | **3** | **66** |

- **The carousel period changed during session M.** It was 897 until at least 21:41 UTC (seg02's end) and 601 from
  21:55 UTC.
  - Every segment with enough data confirms one of the two periods. Every strict2/filtered control at
    P±1..3 is clean, and XOR-linking was never blocked.
  - This is the mechanism B0 reproduced on planted edits (EDIT_NOT_HANDLED, session-M signature
    REPRODUCED). It explains why session M's whole-stream run confirmed no Edogawa 6140 period. Run per
    segment, v1 works.
- **The per-group solver makes the carousel nearly redundant here.**
  - It keys **4,034 of 4,383 complete groups (92%)**. Session M's earlier pipeline keyed about 30% (1,555
    class A plus 258 class-B-only).
  - v1 adds 66 keys on groups the solver did not accept, 1.2% of received groups. None of them flags
    in the role-0 audit. The audit's wrong-key control flags 75% of rolled keys on this arm.
- **Three conflicts, all in key bytes 14–15.** These are role-1 j = 3, 4, which the role-0 audit cannot
  see. Both keys pass the role-0 audit in all three.

  | segment | counter | v1 provenance | differing bytes |
  |---|---|---|---|
  | seg01 | 43,969,880 | fill crib | 14, 15 |
  | seg02 | 43,970,478 | fill crib | 14, 15 |
  | seg04 | 43,974,168 | XOR link | 14 |

  - A fill-crib key is the pure-0xBB phase tail XOR 0xBB, which fixes all 16 bytes. So in seg01 and
    seg02 the solver's last two bytes are the likely error.
  - The solver's own margin field is 1.84 there, against 1.12 for seg04. The solver accepts on bytes
    0–11; bytes 12–15 rest on its text model alone.
  - This is not adjudicated further. Arm M decides nothing.

## Arm P: capture sessions 1 and 2 (prospective; decides)

Waiting for session 2 (recording 19:58–23:30 UTC) and its capture evaluation.
