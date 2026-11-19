# Literature ingestion / raw-source validation

1. `install_requirements.cmd` installs pypdf and existing dependencies.
2. `run_a083_literature.cmd` runs the offline, five-source audit from seven printed SQUID values.
3. `run_a083_fetch_source.cmd HORTA_REIS_2016_SQUID` optionally downloads the original source PDF (network required).
4. `run_a083_literature_ingest.cmd HORTA_REIS_2016_SQUID "C:\data\source_thesis.pdf"` parses candidate four-column table rows using pypdf, generating a source-specific SHA receipt. A full 490-row import is not assumed: inspect every extracted row against the paper.
5. `run_a083_literature_ingest.cmd DRYAD_JOSHI_2025 "C:\data\sample.lvm"` audits individual six-thermocouple raw time series. Source archive download is ~253 MB and must be requested with `run_a083_fetch_source.cmd DRYAD_JOSHI_2025 --allow-large`.
6. Yee experimental force measurements are author-request-only. ACS supplementary videos are not calibrated 6DOF measurements. Cronin/Bowtell room-temperature published tensor *model values* are separated from measured chi(T).

**Never relabel these different samples as the same `specimen_id` in the unchanged strict experimental intake.** G3 remains unresolved and G8 not evaluable.
