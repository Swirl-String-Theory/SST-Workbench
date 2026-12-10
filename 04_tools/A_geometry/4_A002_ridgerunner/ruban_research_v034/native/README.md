# Native binaries for Ruban R0154 v0.3.4

Frozen SHA-256 (do not overwrite production `ridge-prefix` ridgerunner):

| Binary | SHA-256 |
|---|---|
| `ridgerunner_multithread_sst_eqmult_v033.exe` | `0c5d042ae75c36978a35d1eb876252709578d5936ba8d8577fb84f5b92fedef7` |
| `octrope_thickness.exe` | `ddeb9085bd07e1c6f7e1ede2757b7c5721f836dec409887914b74dbbacef1622` |

Rebuild EqMultiplier patch from `rr_src_patch/ridgerunner_main.c` against the
ridgerunner MinGW tree (`librrcore.a` + ridge-prefix libs). The patch applies
`--EqMultiplier` **after** the production wipe so intermediate β is honoured.
Rebuild thickness with `octrope_thickness.c` linked to plCurve/octrope.
