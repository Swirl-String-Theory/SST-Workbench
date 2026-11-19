# A075-v0.2.15 - Release changes

- Completely additive A075 version. Immutable A007 and A075 parent source hashes enforced.
- Actual v0.2.14 N1280 candidate SHA-256-pinned as initial state.
- Independent central finite-difference Jv validation, measured phase rank and restricted JQ SVD.
- Matched GMRES unpreconditioned control and right-preconditioned run with original-space linear stopping criterion; no false use of internal callback as certification.
- Expanded restart/cycle/Newton options, soft Krylov callback runtime stop, checkpoint state per accepted Newton step.
- Three-grid execution **blocked** until N1280 linear and nonlinear root qualification. Complete physical spectrum **blocked**.
- Genuine v1.1.2 RC2 Framework source preflight/staging bridge. Source status RC2 not canonical, and framework runtime not executed on this host.
- Genuine app_07 v0.2.0 report contract 1.0.0 from real measurements and reporting-only PDF. Source-compliant plots and raw JSON printed verbatim.
- Real Python FP64/Numba scientific computations; C++ and GPU science backends NOT_EXECUTED.
