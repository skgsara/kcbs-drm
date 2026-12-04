# Scheduled receiver: treatment counts and regression checks (development data)

Written by `collect.py` from `regress.py` outputs. Counts are 20 ms slots of the received timeline.

| recording | gate | slots received | exact | fill (with gain bits) | solved | conceal | kept | bit-exact check |
|---|---|---:|---:|---:|---:|---:|---:|---|
| dev1246 | none | 40740 of 40860 | 9735 | 4701 (0) | 0 | 26424 | 14436 | stream + PCM identical |
|  | v1 | 40740 of 40860 | 9735 | 4701 (4446) | 5621 | 20803 | 20057 |  |
|  | v3 | 40740 of 40860 | 9735 | 4701 (4446) | 8722 | 17702 | 23158 | stream + PCM identical |
|  | all | 40740 of 40860 | 9735 | 4701 (4446) | 9398 | 17026 | 23834 | stream + PCM identical |
| dev0448 | none | 79140 of 82200 | 18840 | 3188 (0) | 0 | 60172 | 22028 | stream + PCM identical |
|  | v1 | 79140 of 82200 | 18840 | 3188 (2502) | 3170 | 57002 | 25198 |  |
|  | v3 | 79140 of 82200 | 18840 | 3188 (2502) | 4935 | 55237 | 26963 | stream + PCM identical |
|  | all | 79140 of 82200 | 18840 | 3188 (2502) | 6364 | 53808 | 28392 | stream + PCM identical |
| cap-s2-edo-220040Z | none | 28060 of 56340 | 5115 | 4626 (0) | 0 | 46599 | 9741 | stream + PCM identical |
|  | v1 | 28060 of 56340 | 5115 | 4626 (4580) | 7182 | 39417 | 16923 |  |
|  | v3 | 28060 of 56340 | 5115 | 4626 (4580) | 9086 | 37513 | 18827 | stream + PCM identical |
|  | all | 28060 of 56340 | 5115 | 4626 (4580) | 9257 | 37342 | 18998 | stream + PCM identical |
| cap-s2-edo-222046Z | none | 42880 of 59820 | 8505 | 6568 (0) | 0 | 44747 | 15073 | stream + PCM identical |
|  | v1 | 42880 of 59820 | 8505 | 6568 (6344) | 9165 | 35582 | 24238 |  |
|  | v3 | 42880 of 59820 | 8505 | 6568 (6344) | 12541 | 32206 | 27614 | stream + PCM identical |
|  | all | 42880 of 59820 | 8505 | 6568 (6344) | 13140 | 31607 | 28213 | stream + PCM identical |
| cap-s2-jl1edu-220232Z | none | 22220 of 59580 | 4050 | 3626 (0) | 0 | 51904 | 7676 | stream + PCM identical |
|  | v1 | 22220 of 59580 | 4050 | 3626 (3581) | 5829 | 46075 | 13505 |  |
|  | v3 | 22220 of 59580 | 4050 | 3626 (3581) | 7119 | 44785 | 14795 | stream + PCM identical |
|  | all | 22220 of 59580 | 4050 | 3626 (3581) | 7255 | 44649 | 14931 | stream + PCM identical |
| cap-s4-edo-102501Z | none | 29860 of 58200 | 5955 | 4172 (0) | 0 | 48073 | 10127 | stream + PCM identical |
|  | v1 | 29860 of 58200 | 5955 | 4172 (4141) | 6283 | 41790 | 16410 |  |
|  | v3 | 29860 of 58200 | 5955 | 4172 (4141) | 8232 | 39841 | 18359 | stream + PCM identical |
|  | all | 29860 of 58200 | 5955 | 4172 (4141) | 8342 | 39731 | 18469 | stream + PCM identical |
| cap-s4-jl1edu-102501Z | none | 48920 of 55140 | 11070 | 7602 (0) | 0 | 36468 | 18672 | stream + PCM identical |
|  | v1 | 48920 of 55140 | 11070 | 7602 (7518) | 11054 | 25414 | 29726 |  |
|  | v3 | 48920 of 55140 | 11070 | 7602 (7518) | 14934 | 21534 | 33606 | stream + PCM identical |
|  | all | 48920 of 55140 | 11070 | 7602 (7518) | 15206 | 21262 | 33878 | stream + PCM identical |
| nov28 | none | 14840 of 14880 | 3435 | 2854 (0) | 0 | 8591 | 6289 | stream + PCM identical |
|  | v1 | 14840 of 14880 | 3435 | 2854 (2722) | 4011 | 4580 | 10300 |  |
|  | v3 | 14840 of 14880 | 3435 | 2854 (2722) | 5391 | 3200 | 11680 | stream + PCM identical |
|  | all | 14840 of 14880 | 3435 | 2854 (2722) | 5714 | 2877 | 12003 | stream + PCM identical |

Hidden roles (2-3) under each gate, from the decision logs (keyed groups):

| recording | keyed ACELP/inactive role-2/3 slots | live | solved (v1 / v3 / all) | v3 rejected | unsolved |
|---|---:|---:|---|---:|---:|
| dev1246 | 9398 | 9398 | 5621 / 8722 / 9398 | 676 | 0 |
| dev0448 | 6364 | 6364 | 3170 / 4935 / 6364 | 1429 | 0 |
| cap-s2-edo-220040Z | 9257 | 9257 | 7182 / 9086 / 9257 | 171 | 0 |
| cap-s2-edo-222046Z | 13140 | 13140 | 9165 / 12541 / 13140 | 599 | 0 |
| cap-s2-jl1edu-220232Z | 7255 | 7255 | 5829 / 7119 / 7255 | 136 | 0 |
| cap-s4-edo-102501Z | 8342 | 8342 | 6283 / 8232 / 8342 | 110 | 0 |
| cap-s4-jl1edu-102501Z | 15206 | 15206 | 11054 / 14934 / 15206 | 272 | 0 |
| nov28 | 5714 | 5714 | 4011 / 5391 / 5714 | 323 | 0 |

Words that every gate conceals by mode class: TCX20, HQ and other words in roles 1-3, counted over all received slots (keyed or not), with their share of all received slots. Role 0 of a keyed group is exact whatever its class.

| recording | received slots | TCX20, roles 1-3 | HQ, roles 1-3 | other, roles 1-3 | all three (share of received) |
|---|---:|---:|---:|---:|---:|
| dev1246 | 40740 | 7510 (18.4%) | 8212 (20.2%) | 207 (0.5%) | 15929 (39.1%) |
| dev0448 | 79140 | 29008 (36.7%) | 20486 (25.9%) | 0 (0.0%) | 49494 (62.5%) |
| cap-s2-edo-220040Z | 28060 | 45 (0.2%) | 19 (0.1%) | 1657 (5.9%) | 1721 (6.1%) |
| cap-s2-edo-222046Z | 42880 | 3657 (8.5%) | 3835 (8.9%) | 583 (1.4%) | 8075 (18.8%) |
| cap-s2-jl1edu-220232Z | 22220 | 10 (0.0%) | 17 (0.1%) | 1620 (7.3%) | 1647 (7.4%) |
| cap-s4-edo-102501Z | 29860 | 2619 (8.8%) | 4262 (14.3%) | 0 (0.0%) | 6881 (23.0%) |
| cap-s4-jl1edu-102501Z | 48920 | 5426 (11.1%) | 5846 (12.0%) | 0 (0.0%) | 11272 (23.0%) |
| nov28 | 14840 | 1185 (8.0%) | 664 (4.5%) | 0 (0.0%) | 1849 (12.5%) |

Model: every row's hidden_listen_v2.py run names re-ranker model SHA-256 33327126991e... (regress.py fails on any other).
Note: hidden_report.lsf_roles_v1_rule in results.json is hidden_listen_v2.py's count (v1 rule on the final v3 pick); gate v1 applies the rule to the v1 pick, so the two counts differ slightly.
