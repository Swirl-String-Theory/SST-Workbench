# Framework 1.1.2 integratie

De bron is integraal bevroren onder `_sst_runtime/` en getoetst aan `FRAMEWORK_CANONICAL_FREEZE.json` en `PACKAGE_MANIFEST.json` (163 bestanden). De PDF-structuur is gebaseerd op de Canonical Framework Report Contract; bestaande v0.3.0-runs worden retrospectief geanalyseerd, zonder nieuwe officiële Framework-run.

De GPU-Eulerkernel behoudt FP32/complex64; DD32 is beperkt tot tracerposities. De officiële Framework-backendmatrix wordt **niet** kunstmatig aangeroepen. Per nieuwe XPU-run wordt het PDF-rapport binnen de uitvoermap gegenereerd en vóór ZIP/manifest-afsluiting gehasht.
