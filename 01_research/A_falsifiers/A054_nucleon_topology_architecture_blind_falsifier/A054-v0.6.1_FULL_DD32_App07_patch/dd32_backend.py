"""A054 GPU energy kernel, with the verified v1.1.2 DD32 arithmetic and build helpers."""
from pathlib import Path
import hashlib, json, os, struct, subprocess, threading, queue, time
from contextlib import contextmanager
import numpy as np
MAGIC=0x41303534; VERSION=1
FLAGS=['-fsycl','-fsycl-device-code-split=per_kernel','-O3','-std=c++17','-fp-model=precise']
HERE=Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
class Worker:
    def __init__(self,out):
        self.out=Path(out);self.proc=None;self.log=None;self.calls=0;self.kernel_ns=0;self.ipc_seconds=0.;self.serial=0
    def __enter__(self):
        from sst_falsifier import sycl_worker as fw
        cxx=fw._icpx()
        if not cxx:raise RuntimeError('oneAPI icpx not found')
        env,oneapi,msvc=fw._with_oneapi_environment(cxx)
        exe=self.out/('a054_dd32.exe' if os.name=='nt' else 'a054_dd32')
        try:
            cv=subprocess.run([cxx,'--version'],env=env,capture_output=True,text=True,timeout=30,check=True).stdout
            cp=subprocess.run([cxx,*FLAGS,str(HERE/'energy_worker.cpp'),'-o',str(exe)],env=env,capture_output=True,text=True,timeout=600)
            (self.out/'DD32_BUILD.log').write_text(cp.stdout+'\n'+cp.stderr,encoding='utf-8')
            if cp.returncode or not exe.is_file():raise RuntimeError('DD32 build failed; see DD32_BUILD.log')
            self.build={'compiler':str(cxx),'compiler_version':cv,'flags':FLAGS,'oneapi_script':oneapi,'msvc_script':msvc,'worker_sha256':sha(exe),'source_sha256':sha(HERE/'energy_worker.cpp'),'arithmetic_sha256':sha(HERE/'framework_dd32.hpp')}
            (self.out/'DD32_BUILD.json').write_text(json.dumps(self.build,indent=2),encoding='utf-8')
            self.log=(self.out/'DD32_WORKER.log').open('wb')
            self.proc=subprocess.Popen([str(exe)],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,bufsize=0)
            magic,version,n=struct.unpack('<III',self.read(12,60))
            if magic!=MAGIC or version!=VERSION or not 0<n<4096:raise RuntimeError('invalid GPU hello')
            self.device=self.read(n,10).decode('utf-8')
            if 'A770' not in self.device:raise RuntimeError('wrong GPU device')
            return self
        except BaseException:
            self.close();raise
    def read(self,n,timeout=120):
        result=queue.Queue(1)
        def read_exact():
            try:
                data=bytearray()
                while len(data)<n:
                    b=self.proc.stdout.read(n-len(data))
                    if not b:raise RuntimeError('GPU worker terminated')
                    data.extend(b)
                result.put(bytes(data))
            except BaseException as e:result.put(e)
        threading.Thread(target=read_exact,daemon=True).start()
        try:r=result.get(timeout=timeout)
        except queue.Empty:self.proc.kill();raise TimeoutError('GPU response timeout')
        if isinstance(r,BaseException):raise r
        return r
    def close(self):
        if self.proc is not None:
            if self.proc.poll() is None:
                try:self.proc.stdin.close()
                except OSError:pass
                try:self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
            self.proc.stdout.close()
        if self.log:self.log.close()
    def __exit__(self,*args):self.close()
    def energy_matrix(self,components,core=1.0,dtype=np.float64):
        from a054_state.energy import segment_data
        if not np.isfinite(core) or core<=0:raise ValueError('invalid core')
        data=[np.ascontiguousarray(np.column_stack(segment_data(c)),dtype='<f8') for c in components];E=np.zeros((len(data),len(data)))
        for i,a in enumerate(data):
            for j in range(i,len(data)):
                b=data[j];self.serial+=1; t=time.perf_counter()
                payload=struct.pack('<IIQIId',MAGIC,VERSION,self.serial,len(a),len(b),float(core))+a.tobytes()+b.tobytes()
                view=memoryview(payload)
                while view:
                    count=self.proc.stdin.write(view)
                    if not count:raise RuntimeError('GPU pipe write failed')
                    view=view[count:]
                self.proc.stdin.flush()
                magic,version,req,ns,val=struct.unpack('<IIQQd',self.read(32))
                if (magic,version,req)!=(MAGIC,VERSION,self.serial) or not np.isfinite(val):raise RuntimeError('invalid DD32 reply')
                self.calls+=1;self.kernel_ns+=ns;self.ipc_seconds+=time.perf_counter()-t;E[i,j]=E[j,i]=val
        return E

@contextmanager
def use_gpu_energy(worker):
    # Separate diagnostic lane: only the energy evaluations are on GPU. No reference fallback.
    from a054_state import selector,dynamics
    old=(selector.energy_matrix,dynamics.energy_matrix)
    selector.energy_matrix=dynamics.energy_matrix=worker.energy_matrix
    try:yield
    finally:selector.energy_matrix,dynamics.energy_matrix=old
