# Executed Cost Experiments

Serialized-cost simulation of identical valid histories; bytes include the explicitly specified packet model. These are not deployed network or throughput measurements. A = frozen full-state snapshots; B = explicit arrays; C0 = verified pre-optimization delta design; C1 = intermediate reminder/certificate optimizations; C2 = final design with safe earlier deleted-payload release.

| Workload | M | Extra calls | A total bytes | B total bytes | C0 total bytes | C1 total bytes | C2 total bytes | C2 record bytes | C2 metadata/protocol bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| growth/batch1 | 128 | 0 | 4,979,672 | 180,000 | 180,000 | 180,000 | 180,000 | 69,634 | 110,366 |
| growth/batch1 | 512 | 0 | 287,110,136 | 1,519,392 | 1,519,392 | 1,519,392 | 1,519,392 | 1,065,730 | 453,662 |
| growth/batch32 | 512 | 0 | 9,514,494 | 1,519,392 | 1,519,392 | 1,519,392 | 1,519,392 | 1,065,730 | 453,662 |
| growth/batch64 | 2048 | 0 | 73,913,224 | 6,090,528 | 6,090,528 | 6,090,528 | 6,090,528 | 4,263,682 | 1,826,846 |
| open | 256 | 100 | 15,537,436 | 506,920 | 453,004 | 453,004 | 453,004 | 139,522 | 313,482 |
| open | 4096 | 100 | 248,637,558 | 7,599,320 | 6,444,106 | 6,444,106 | 6,444,106 | 2,236,162 | 4,207,944 |
| clear | 2048 | 500 | 39,322,672 | 3,498,352 | 3,838,052 | 3,595,558 | 3,595,558 | 1,117,954 | 2,477,604 |
| clear_offline | 2048 | 100 | 5,154,148 | 3,075,030 | 3,416,326 | 3,368,926 | 3,368,926 | 1,117,954 | 2,250,972 |
| delete_offline | 2048 | 2 | 69,586,612 | 71,222,700 | 71,564,396 | 71,564,396 | 71,564,396 | 67,182,338 | 4,382,058 |
| duplicates | 1 | 1000 | 9,122,068 | 597,074 | 597,074 | 597,074 | 597,074 | 8,224 | 588,850 |
| offline | 512 | 2000 | 308,045,367 | 3,144,240 | 1,961,260 | 1,961,260 | 1,961,260 | 279,298 | 1,681,962 |
| loss | 128 | 20 | 11,756,136 | 789,776 | 806,728 | 806,728 | 806,728 | 532,484 | 274,244 |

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

## Disconnection and reconnection

| Workload | Candidate | Reconnect wire bytes | Pending source header bytes before reconnect | Deleted record bytes retained | Source target-node bytes | All peers cached target-node bytes |
|---|---|---:|---:|---:|---:|---:|
| clear_offline | A | 38,092 | 0 | 0 | 0 | 0 |
| clear_offline | B | 76,100 | 5,000 | 0 | 0 | 0 |
| clear_offline | C0 | 75,800 | 4,900 | 0 | 70,368 | 140,736 |
| clear_offline | C1 | 28,400 | 4,900 | 0 | 0 | 70,368 |
| clear_offline | C2 | 28,400 | 4,900 | 0 | 0 | 70,368 |
| delete_offline | A | 38,092 | 0 | 0 | 0 | 0 |
| delete_offline | B | 19,487 | 6,128 | 33,591,169 | 0 | 0 |
| delete_offline | C0 | 184,208 | 122 | 33,591,169 | 70,368 | 70,368 |
| delete_offline | C1 | 184,208 | 122 | 33,591,169 | 70,368 | 70,368 |
| delete_offline | C2 | 184,208 | 122 | 0 | 70,368 | 70,368 |
| offline | A | 153,792 | 0 | 0 | 0 | 0 |
| offline | B | 1,205,640 | 734,973 | 0 | 0 | 0 |
| offline | C0 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |
| offline | C1 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |
| offline | C2 | 614,150 | 113,996 | 0 | 26,718 | 11,437 |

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

## Reminder query microbenchmarks

Medians of five samples after warm-up. Raw nanosecond samples and environment are preserved. No recorded TLC run was active.

| N | K | Reminder state | Baseline median ms | Cached median ms | Baseline/cached ratio |
|---:|---:|---|---:|---:|---:|
| 2 | 100 | inactive | 0.0419 | 0.0053 | 7.91 |
| 2 | 100 | early | 0.0334 | 0.0051 | 6.55 |
| 2 | 100 | last | 0.0390 | 0.0051 | 7.65 |
| 8 | 1000 | inactive | 0.7034 | 0.0525 | 13.40 |
| 8 | 1000 | early | 0.3316 | 0.0523 | 6.34 |
| 8 | 1000 | last | 0.7004 | 0.0528 | 13.27 |
| 32 | 1000 | inactive | 2.0365 | 0.0530 | 38.42 |
| 32 | 1000 | early | 0.4086 | 0.0534 | 7.65 |
| 32 | 1000 | last | 1.8699 | 0.0545 | 34.31 |
| 128 | 1000 | inactive | 7.4418 | 0.0370 | 201.13 |
| 128 | 1000 | early | 0.2655 | 0.0391 | 6.79 |
| 128 | 1000 | last | 9.2786 | 0.0362 | 256.31 |
| 128 | 10000 | inactive | 66.6578 | 0.6663 | 100.04 |
| 128 | 10000 | early | 4.3344 | 0.6013 | 7.21 |
| 128 | 10000 | last | 59.4776 | 0.5151 | 115.47 |

## Reminder mutation trade-off

Measured kernel work for 1,000 valid set/clear pairs; not complete operation latency.

| N | Baseline median ms | Cached median ms | Cached/baseline ratio |
|---:|---:|---:|---:|
| 2 | 0.1936 | 0.3700 | 1.91 |
| 8 | 0.4667 | 0.8391 | 1.80 |
| 32 | 1.3472 | 3.1002 | 2.30 |
| 128 | 5.8173 | 11.1086 | 1.91 |
