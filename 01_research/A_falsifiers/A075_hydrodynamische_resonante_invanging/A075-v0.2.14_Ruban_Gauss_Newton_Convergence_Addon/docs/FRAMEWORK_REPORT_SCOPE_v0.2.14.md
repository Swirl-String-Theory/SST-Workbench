# Framework v1.1.0 report scope and non-certification boundary

The original `report/FALSIFIER_REPORT.tex` of the Framework v1.1.0 was inspected. This v0.2.14 addon explicitly follows its scientific section markers (IDENTIFICATION, QUESTION, HYPOTHESES, ASSUMPTIONS, SYMBOLS, EQUATIONS, ALGORITHM, SOURCES, GATES, NUMERICS, BACKENDS, BLINDNESS, STATISTICS, RESULTS, INTERPRETATION, REPRODUCIBILITY). It generates `AUTO_RESULTS.tex` from measured run CSV/JSON, plus four vector plots and an editable LaTeX PDF source.

**NOT a Framework-certified artifact.** The standalone addon does not embed or run official `_sst_runtime/`; no frozen preregistration; no standard Framework FREEZE/BASIC/FULL/CERTIFY, no native two-of-three scientific backend certification. G0..G8 are local A075 add-on gates, not the Framework's general gates with the same numbers. Auto-results do not mutate the scientific protocol. The known outcomes and plots are post-run artifacts, not prospective hypotheses.

The FALSIFIER_REPORT.tex and AUTO_RESULTS.tex are included in run outputs, and a PDF is automatically built if matplotlib and pdflatex are installed. The relative-equilibrium and linear-spectrum scientific statuses remain open.
