#!/usr/bin/env python3
"""One acceptance stage: stream output + independent heartbeat + immutable receipt."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

def utc():
    return datetime.now(timezone.utc).isoformat()

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()

def execute(name,log,command,heartbeat_seconds=15):
    log=Path(log).resolve()
    log.parent.mkdir(parents=True,exist_ok=True)
    receipt=log.with_suffix('.receipt.json')
    if log.exists() or receipt.exists():
        raise FileExistsError('Refusing to overwrite acceptance evidence: '+str(log))
    begin=time.monotonic()
    start_time=utc()
    stop=threading.Event()
    output_lock=threading.Lock()
    last_output=[0.0]
    def emit(message,stream=None):
        with output_lock:
            print(message,flush=True)
            if stream:
                stream.write(message+'\n');stream.flush()
    result=99
    exception=None
    with log.open('x',encoding='utf-8',errors='replace',newline='\n') as f:
        emit('[SST][ACCEPTANCE] '+name+' START '+start_time, f)
        def beat():
            while not stop.wait(heartbeat_seconds):
                elapsed=time.monotonic()-begin
                emit('[SST][ACCEPTANCE][HEARTBEAT] '+name+' running elapsed=%.1fs last_output=%.1fs ago' % (elapsed,elapsed-last_output[0]),f)
        watcher=threading.Thread(target=beat,daemon=True)
        watcher.start()
        try:
            # Windows cmd.exe built-ins are explicit argv passed by the parent .cmd.
            proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                  text=True,encoding='utf-8',errors='replace',bufsize=1)
            assert proc.stdout is not None
            for line in proc.stdout:
                last_output[0]=time.monotonic()-begin
                emit(line.rstrip('\r\n'),f)
            result=proc.wait()
        except Exception as e:
            exception=type(e).__name__+': '+str(e)
            emit('[SST][ACCEPTANCE] '+name+' ERROR '+exception,f)
        finally:
            stop.set();watcher.join(timeout=2)
        emit('[SST][ACCEPTANCE] '+name+' '+('PASS' if result==0 else 'FAIL')+' exit_code='+str(result)+' elapsed=%.1fs' % (time.monotonic()-begin),f)
    data={'schema':'SST-WINDOWS-ACCEPTANCE-STAGE-1','stage':name,'start_utc':start_time,'end_utc':utc(),
          'elapsed_seconds':round(time.monotonic()-begin,3),'exit_code':result,
          'status':'PASS' if result==0 else 'FAIL','command':command,
          'log_file':str(log),'log_sha256':digest(log),'exception':exception}
    receipt.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return result

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name',required=True)
    parser.add_argument('--log',required=True)
    parser.add_argument('--heartbeat',type=float,default=15)
    parser.add_argument('command',nargs=argparse.REMAINDER)
    args=parser.parse_args(argv)
    command=args.command
    if command and command[0]=='--':command=command[1:]
    if not command or args.heartbeat<=0:
        parser.error('expected -- executable [arguments] and positive heartbeat')
    try:return execute(args.name,args.log,command,args.heartbeat)
    except Exception as exc:
        print('[SST][ACCEPTANCE] FAILED to write stage evidence: '+str(exc),file=sys.stderr)
        return 98
if __name__=='__main__':raise SystemExit(main())
