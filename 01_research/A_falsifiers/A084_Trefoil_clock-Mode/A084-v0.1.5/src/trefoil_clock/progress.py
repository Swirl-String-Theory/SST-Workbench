"""Reusable heartbeat for CPU/GPU falsifiers, not scientific validation.

Progress messages and machine-readable receipts are flushed synchronously.  The
heartbeat remains after successful completion or failure.  Never equate a
heartbeat or a software PASS with evidence of an intrinsic vortex eigenmode.
"""
from __future__ import annotations
import datetime, json, os, time, threading
from pathlib import Path

class Heartbeat:
    def __init__(self, directory, backend, every_seconds=5.0, run_id=None):
        self.directory=Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.backend=str(backend)
        self.every_seconds=float(every_seconds)
        self.started=time.monotonic()
        self.last_emit=-float('inf')
        self.run_id=run_id or self.directory.name
        self.jsonl=self.directory/'PROGRESS.jsonl'
        self.current=self.directory/'HEARTBEAT.json'
        self.last=None
        self._mutex=threading.RLock()
        self._watchdog_stop=None
        self._watchdog_thread=None
    def start_watchdog(self, interval_seconds=8.0):
        """Write an ALIVE signal even during long GPU/FFT calls. Never fake % complete."""
        if self._watchdog_thread is not None:return
        self._watchdog_stop=threading.Event()
        def tick():
            while not self._watchdog_stop.wait(interval_seconds):
                old=self.last
                if old and old.get('state') in ('RUNNING',):
                    self.emit(phase=old.get('phase','calculating'),fraction=old.get('fraction_completed'),
                              step=old.get('step'),steps=old.get('steps'),cfl=old.get('cfl'),
                              state='RUNNING',force=True,detail='ALIVE; no new solver step confirmed')
        self._watchdog_thread=threading.Thread(target=tick,daemon=True,name='a084-heartbeat')
        self._watchdog_thread.start()
    def stop_watchdog(self):
        if self._watchdog_stop is not None:self._watchdog_stop.set()
        self._watchdog_thread=None
    def emit(self, *, phase, fraction=None, step=None, steps=None, cfl=None,
             energy_drift=None, div_rms=None, state='RUNNING', force=False, detail=None):
        with self._mutex:
            return self._emit_locked(phase=phase,fraction=fraction,step=step,steps=steps,cfl=cfl,energy_drift=energy_drift,div_rms=div_rms,state=state,force=force,detail=detail)
    def _emit_locked(self,*,phase,fraction,step,steps,cfl,energy_drift,div_rms,state,force,detail):
        now=time.monotonic()
        if not force and now-self.last_emit < self.every_seconds:return None
        elapsed=now-self.started
        frac=None if fraction is None else min(1.0,max(0.0,float(fraction)))
        remaining=elapsed*(1.0-frac)/frac if frac is not None and frac>0 else None
        obj={'schema':'SST-FALSIFIER-HEARTBEAT-1','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'run_id':self.run_id,'backend':self.backend,'phase':str(phase),'state':str(state),
             'fraction_completed':frac,'step':step,'steps':steps,
             'elapsed_seconds':round(elapsed,3),'eta_seconds_estimate':round(remaining,1) if remaining is not None else None,
             'cfl':cfl,'energy_drift_relative':energy_drift,'divergence_rms':div_rms,
             'detail':detail,'is_scientific_certification':False}
        with self.jsonl.open('a',encoding='utf-8') as f:
            f.write(json.dumps(obj,allow_nan=False,ensure_ascii=False)+'\n');f.flush()
        tmp=self.current.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(obj,indent=2,allow_nan=False,ensure_ascii=False)+'\n',encoding='utf-8')
        os.replace(tmp,self.current)
        pc='?' if frac is None else f'{frac*100:5.1f}%'
        eta='unknown' if remaining is None else f'{remaining/60:.1f} min'
        suffix='' if not detail else ' '+str(detail)[:120]
        print(f'[A084 HEARTBEAT] {self.backend} {phase} {pc} step={step} CFL={cfl} elapsed={elapsed/60:.1f} min ETA={eta}{suffix}',flush=True)
        self.last=obj;self.last_emit=now
        return obj
