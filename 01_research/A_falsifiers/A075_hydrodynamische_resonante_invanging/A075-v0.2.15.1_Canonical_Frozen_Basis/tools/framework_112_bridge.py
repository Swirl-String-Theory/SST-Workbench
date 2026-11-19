"""Compatibility redirect; canonical implementation is tools/canonical_basis.py."""
from pathlib import Path
import subprocess,sys
if __name__=='__main__':
    args=sys.argv[1:]
    # Original --framework-root is no longer needed; embedded canonical source is authoritative.
    if '--framework-root' in args:
        i=args.index('--framework-root');del args[i:i+2]
    op='FRAMEWORK_STAGE' if args and args[0].upper()=='STAGE' else 'FRAMEWORK_VERIFY'
    if args and args[0].upper() in ('STAGE','PREFLIGHT'):args=args[1:]
    raise SystemExit(subprocess.call([sys.executable,str(Path(__file__).with_name('canonical_basis.py')),op]+args))
