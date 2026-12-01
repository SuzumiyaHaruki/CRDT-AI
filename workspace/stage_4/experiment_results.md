# Executed Cost Experiments

Serialized-cost simulation of identical valid histories; bytes include the explicitly specified packet model. These are not deployed network or throughput measurements. A = frozen snapshots; B = explicit arrays; C0 = original delta design; C1 = reminder/certificate optimizations; C2 = reviewed design with safe earlier payload release; C3 = final eager local-clear index reset. Separate C2/C3 source instances must generate equal semantic-history digests.

| Workload | M | Extra calls | A total bytes | B total bytes | C0 total bytes | C1 total bytes | C2 total bytes | C3 total bytes | C3 record bytes | C3 metadata/protocol bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| growth/batch1 | 128 | 0 | 4,979,672 | 180,000 | 180,000 | 180,000 | 180,000 | 180,000 | 69,634 | 110,366 |
| growth/batch1 | 512 | 0 | 287,110,136 | 1,519,392 | 1,519,392 | 1,519,392 | 1,519,392 | 1,519,392 | 1,065,730 | 453,662 |
| growth/batch32 | 512 | 0 | 9,514,494 | 1,519,392 | 1,519,392 | 1,519,392 | 1,519,392 | 1,519,392 | 1,065,730 | 453,662 |
| growth/batch64 | 2048 | 0 | 73,913,224 | 6,090,528 | 6,090,528 | 6,090,528 | 6,090,528 | 6,090,528 | 4,263,682 | 1,826,846 |
| open | 256 | 100 | 15,537,436 | 506,920 | 453,004 | 453,004 | 453,004 | 453,004 | 139,522 | 313,482 |
| open | 4096 | 100 | 248,637,558 | 7,599,320 | 6,444,106 | 6,444,106 | 6,444,106 | 6,444,106 | 2,236,162 | 4,207,944 |
| clear | 2048 | 500 | 39,322,672 | 3,498,352 | 3,838,052 | 3,595,558 | 3,595,558 | 3,595,558 | 1,117,954 | 2,477,604 |
| clear_offline | 2048 | 100 | 5,154,148 | 3,075,030 | 3,416,326 | 3,368,926 | 3,368,926 | 3,368,926 | 1,117,954 | 2,250,972 |
| delete_offline | 2048 | 2 | 69,586,612 | 71,222,700 | 71,564,396 | 71,564,396 | 71,564,396 | 71,564,396 | 67,182,338 | 4,382,058 |
| duplicates | 1 | 1000 | 9,122,068 | 597,074 | 597,074 | 597,074 | 597,074 | 597,074 | 8,224 | 588,850 |
| offline | 512 | 2000 | 308,045,367 | 3,144,240 | 1,961,260 | 1,961,260 | 1,961,260 | 1,961,260 | 279,298 | 1,681,962 |
| loss | 128 | 20 | 11,756,136 | 789,776 | 806,728 | 806,728 | 806,728 | 806,728 | 532,484 | 274,244 |
| clear_regrow | 256 | 32 | 761,244 | 1,042,964 | 1,226,258 | 1,226,258 | 1,226,258 | 1,226,258 | 122,626 | 1,103,632 |

## Incremental phases

| Workload | M | A phase bytes | B phase bytes | C0 phase bytes | C2 phase bytes | C0 certificates in phase | C2 certificates in phase |
|---|---:|---:|---:|---:|---:|---:|---:|
| open | 256 | 15,383,600 | 142,600 | 88,684 | 88,684 | 0 | 0 |
| open | 4096 | 246,175,800 | 1,705,400 | 550,186 | 550,186 | 0 | 0 |
| clear | 2048 | 38,092,000 | 553,552 | 893,252 | 650,758 | 500 | 1 |
| clear_offline | 2048 | 3,847,292 | 104,600 | 104,200 | 56,800 | 100 | 0 |
| delete_offline | 2048 | 114,276 | 26,220 | 367,916 | 367,916 | 1 | 1 |
| duplicates | 1 | 9,112,976 | 587,730 | 587,730 | 587,730 | 0 | 0 |
| offline | 512 | 307,737,787 | 2,411,280 | 1,228,300 | 1,228,300 | 0 | 0 |
| loss | 128 | 11,196,320 | 36,560 | 53,512 | 53,512 | 0 | 0 |
| clear_regrow | 256 | 709,392 | 777,972 | 961,266 | 961,266 | 32 | 32 |

## Disconnection and reconnection

| Workload | Candidate | Reconnect wire bytes | Pending source header bytes before reconnect | Deleted record bytes retained | Source target-node bytes | All peers cached target-node bytes |
|---|---|---:|---:|---:|---:|---:|
| clear_offline | A | 38,092 | 0 | 0 | 0 | 0 |
| clear_offline | B | 76,100 | 5,000 | 0 | 0 | 0 |
| clear_offline | C0 | 75,800 | 4,900 | 0 | 70,368 | 140,736 |
| clear_offline | C1 | 28,400 | 4,900 | 0 | 0 | 70,368 |
| clear_offline | C2 | 28,400 | 4,900 | 0 | 0 | 70,368 |
| clear_offline | C3 | 28,400 | 4,900 | 0 | 0 | 70,368 |
| delete_offline | A | 38,092 | 0 | 0 | 0 | 0 |
| delete_offline | B | 19,487 | 6,128 | 33,591,169 | 0 | 0 |
| delete_offline | C0 | 184,208 | 122 | 33,591,169 | 70,368 | 70,368 |
| delete_offline | C1 | 184,208 | 122 | 33,591,169 | 70,368 | 70,368 |
| delete_offline | C2 | 184,208 | 122 | 0 | 70,368 | 70,368 |
| delete_offline | C3 | 184,208 | 122 | 0 | 70,368 | 70,368 |
| offline | A | 153,792 | 0 | 0 | 0 | 0 |
| offline | B | 1,205,640 | 734,973 | 0 | 0 | 0 |
| offline | C0 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |
| offline | C1 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |
| offline | C2 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |
| offline | C3 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |

## Causal-context encoding probe

An isolated encoding comparison, not an enabled protocol change. Own-origin context can be reconstructed from dot n-1 in the sparse candidate.

| N | Context | Dense bytes | Sparse bytes | Adaptive tag plus smaller representation |
|---:|---|---:|---:|---:|
| 2 | own_only | 7 | 2 | 3 |
| 2 | two_known | 8 | 9 | 9 |
| 2 | dense | 8 | 9 | 9 |
| 3 | own_only | 9 | 2 | 3 |
| 3 | two_known | 10 | 9 | 10 |
| 3 | dense | 11 | 16 | 12 |
| 8 | own_only | 19 | 2 | 3 |
| 8 | two_known | 20 | 9 | 10 |
| 8 | dense | 26 | 51 | 27 |
| 32 | own_only | 67 | 2 | 3 |
| 32 | two_known | 68 | 9 | 10 |
| 32 | dense | 98 | 219 | 99 |
| 128 | own_only | 260 | 2 | 3 |
| 128 | two_known | 261 | 9 | 10 |
| 128 | dense | 387 | 891 | 388 |

## Local clear target-node allocation

These are cumulative newly allocated immutable target nodes, not retained bytes, RSS, or operation timings. History/data facts and original targets are still processed.

| Workload | M | C2 clear allocations | C3 clear allocations | Equal semantic history |
|---|---:|---:|---:|---|
| clear | 2048 | 23,965 | 0 | True |
| clear_offline | 2048 | 23,965 | 0 | True |
| delete_offline | 2048 | 23,965 | 0 | True |
| clear_regrow | 256 | 3,392 | 0 | True |

## Reminder query microbenchmarks

Medians of five samples after warm-up. Raw nanosecond samples and environment are preserved. No recorded TLC run was active.

| N | K | Reminder state | Baseline median ms | Cached median ms | Baseline/cached ratio |
|---:|---:|---|---:|---:|---:|
| 2 | 100 | inactive | 0.0315 | 0.0036 | 8.75 |
| 2 | 100 | early | 0.0223 | 0.0045 | 4.96 |
| 2 | 100 | last | 0.0354 | 0.0045 | 7.87 |
| 8 | 1000 | inactive | 0.5156 | 0.0368 | 14.01 |
| 8 | 1000 | early | 0.2011 | 0.0346 | 5.81 |
| 8 | 1000 | last | 0.5500 | 0.0367 | 14.99 |
| 32 | 1000 | inactive | 1.5131 | 0.0356 | 42.50 |
| 32 | 1000 | early | 0.2057 | 0.0346 | 5.95 |
| 32 | 1000 | last | 1.6170 | 0.0367 | 44.06 |
| 128 | 1000 | inactive | 5.9608 | 0.0467 | 127.64 |
| 128 | 1000 | early | 0.2607 | 0.0435 | 5.99 |
| 128 | 1000 | last | 7.2928 | 0.0379 | 192.42 |
| 128 | 10000 | inactive | 64.0456 | 0.5629 | 113.78 |
| 128 | 10000 | early | 3.4394 | 0.8391 | 4.10 |
| 128 | 10000 | last | 70.4996 | 1.2326 | 57.20 |

## Reminder mutation trade-off

Measured kernel work for 1,000 valid set/clear pairs; not complete operation latency.

| N | Baseline median ms | Cached median ms | Cached/baseline ratio |
|---:|---:|---:|---:|
| 2 | 0.1940 | 0.3385 | 1.74 |
| 8 | 0.4421 | 0.8357 | 1.89 |
| 32 | 1.4539 | 2.8279 | 1.95 |
| 128 | 6.1225 | 11.6896 | 1.91 |
