# A083-v0.3.0 Windows launcher fix

Observed: `Invalid argument: ...A083-v0.1.1" --activation ...cmd\falsifier.toml`.

Cause: `"%~dp0"` ends with a backslash; forwarding through the Windows native command-line parser can swallow its closing quote.

Fix: `"%~dp0."` avoids a trailing backslash and resolves to the same instance directory.

The original framework is retained byte-exact under `_sst_runtime/`; source manifest hashes remain unchanged. The version-specific scientific protocol is regenerated with new commitments.

FREEZE and BACKEND_PREFLIGHT now select local `.venv` and do not auto-install GPU packages. FULL still requires a GPU environment and does not claim GPU when kernels have not executed.
