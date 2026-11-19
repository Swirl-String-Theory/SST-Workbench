# A083-v0.3.1 local validation (2026-11-12)

- Inherited A083-v0.3.0 numerical implementation and strict same-specimen experimental calibrate/predict/score paths are retained. Parent SOURCE archive is stored byte-identically under `provenance/parent_v0.3.0/`.
- Five external literature families in `experimental/literature/sources.json` with distinct specimen IDs and explicit admission status. Seven published SQUID excerpt rows bundled, with CGS-to-SI inferential conversion, unreported uncertainties and unverified orientation marked.
- Dryad .lvm summary parser, optional original Horta thesis PDF text/table import using pypdf, source-download registry, SHA-256 raw-data receipts and external diagnostics included. Actual 490-row thesis PDF, ~253 MB Dryad data, ACS videos and author-request-only 2021 force measurements are NOT bundled.
- Local pytest: 48/48 PASS. Official Framework v1.1.2 FREEZE: PASS. FULL offline: exit code 3 (expected: no qualified Arc backend). Framework G0/G1/G2 PASS, G3/G8/G5/G6/G10 UNRESOLVED. No experimental SST claims.
- 15/15 source-contract locations resolved in the staged Workbench. The 165/165 embedded runtime snapshot hashes must also pass on target Windows.
- Native Intel Arc and real same-specimen experiment not executed on this build host. Prior v0.2.0/v0.1.4 GPU passes are NOT transferred to v0.3.1.
- Raw-publication URLs and metadata verified, but links may later require user download or access. External-source eligibility stays strictly non-G3.
