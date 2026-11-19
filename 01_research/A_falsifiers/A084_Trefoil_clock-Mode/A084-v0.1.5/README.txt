A084 v0.1.5 | Native Intel DD32 probe diagnostic patch
===================================================
Purpose: capture complete native device-probe stdout, stderr and Windows exit
status without changing scientific code or the vendored A080 native worker.

Install:
  1. Open this ZIP and copy run_dd32_probe_diagnostic.cmd + scripts\diagnose_dd32_probe.py
     into your existing A084-v0.1.5 directory. These are NEW filenames only.
  2. Open Intel oneAPI Developer Command Prompt for x64 + MSVC, not a plain cmd.exe.
  3. Run: run_dd32_probe_diagnostic.cmd
  4. Check a NEW directory:
     ..\A084-v0.1.5-outputs\probe_diagnostic_<timestamp>\
     PROBE_DIAGNOSTIC.json, probe_1_stdout.txt, probe_1_stderr.txt
  5. If probe exits zero, run existing run_dd32_n256_try.cmd under the SAME prompt.

The device probe does NOT allocate N256 Euler fields or run GPU science. It is
not evidence that N256 will fit. No memory-estimate preflight is imposed.

Interpreting nonzero exits:
  0xC0000135: DLL dependency not found, often PATH/oneAPI runtime.
  0xC0000142: DLL initialization failed.
  0xC0000005: access violation (not proof of out of memory).
  0xC0000017: Windows insufficient memory.
  Native exit 3: SYCL C++ error caught, inspect stderr for exact message.
  Native exit 4: selected GPU name lacks "Intel".

The previous report showed: --probe process failure, empty stderr in Python
wrapper, unknown returncode, no N256 field allocation reached. The build receipt
recorded a previously successful probe on Intel Arc A770 Graphics.

Do not overwrite the old output ZIP, source pins, or pinned DD32 C++ files.
Status: DIAGNOSTIC_ONLY. G3=UNRESOLVED, G4=BLOCKED.
