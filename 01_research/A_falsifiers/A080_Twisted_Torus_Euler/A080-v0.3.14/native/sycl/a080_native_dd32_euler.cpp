// A080 v0.3.10 EXPERIMENTAL Intel Arc native SYCL DD32 pseudo-spectral Euler.
// C++17 + oneAPI DPC++; GPU-resident fields and fused one-workgroup-per-line FFT.
// No FP64 device arithmetic, no PyTorch execution, no CPU science fallback.
// The A080 Framework v1.1.2 native worker attestation is NOT claimed.
#include <sycl/sycl.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <complex>
#include <cstring>
#include <cstdio>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <numeric>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

static constexpr double PI=3.141592653589793238462643383279502884;
#include "dd32_math.hpp"
inline uint32_t bitrev(uint32_t n,uint32_t bits){uint32_t r=0;for(uint32_t i=0;i<bits;i++){r=(r<<1)|(n&1);n>>=1;}return r;}
struct Buf {sycl::queue* q;DC* p;std::size_t n;Buf(sycl::queue& qq,std::size_t nn):q(&qq),p(sycl::malloc_device<DC>(nn,qq)),n(nn){if(!p)throw std::bad_alloc();}~Buf(){if(p)sycl::free(p,*q);}Buf(const Buf&)=delete;Buf&operator=(const Buf&)=delete;};
struct FBuf {sycl::queue* q;float* p;std::size_t n;FBuf(sycl::queue& qq,std::size_t nn):q(&qq),p(sycl::malloc_device<float>(nn,qq)),n(nn){if(!p)throw std::bad_alloc();}~FBuf(){if(p)sycl::free(p,*q);}};
struct DBuf {sycl::queue* q;DS* p;std::size_t n;DBuf(sycl::queue& qq,std::size_t nn):q(&qq),p(sycl::malloc_device<DS>(nn,qq)),n(nn){if(!p)throw std::bad_alloc();}~DBuf(){if(p)sycl::free(p,*q);}};

struct Solver {
 sycl::queue q;int N;std::size_t Q,V;double box,dx;
 DBuf freq,invk; Buf a,b,cv,cw,rv,rw,nl,work,stage,k1,k2,k3,k4,ref0,per0,ref1,per1,kickhat,input;
 DBuf partial; FBuf maxpartial;
 static constexpr int GROUP=256;
 Solver(int n,double L):q(sycl::gpu_selector_v,sycl::property::queue::in_order{}),N(n),Q(size_t(n)*n*n),V(3*Q),box(L),dx(L/n),
  freq(q,n),invk(q,Q),a(q,V),b(q,V),cv(q,V),cw(q,V),rv(q,V),rw(q,V),nl(q,V),work(q,V),stage(q,V),k1(q,V),k2(q,V),k3(q,V),k4(q,V),ref0(q,V),per0(q,V),ref1(q,V),per1(q,V),kickhat(q,V),input(q,V),
  partial(q,(Q+GROUP-1)/GROUP),maxpartial(q,(Q+GROUP-1)/GROUP)
 {
   if(n<16 || (n&(n-1)) || n>256)throw std::runtime_error("N must be 16,32,64,128,256");
   auto device=q.get_device();if(!device.is_gpu())throw std::runtime_error("REQUIRES_REAL_SYCL_GPU");
   std::string vendor=device.get_info<sycl::info::device::vendor>();
   if(vendor.find("Intel")==std::string::npos)throw std::runtime_error("NOT_INTEL_SYCL_GPU");
   std::vector<DS> fk(N),ik(Q);
   for(int j=0;j<N;j++)fk[j]=hds(2*PI*((j<=N/2)?j:j-N)/box);
   for(std::size_t j=0;j<Q;j++){
     std::size_t x=j/(N*N),y=(j/N)%N,z=j%N;
     double xx=hval(fk[x]),yy=hval(fk[y]),zz=hval(fk[z]);double k2=xx*xx+yy*yy+zz*zz;
     ik[j]=hds(k2?1.0/k2:0.0);
   }
   q.memcpy(freq.p,fk.data(),N*sizeof(DS));q.memcpy(invk.p,ik.data(),Q*sizeof(DS));
   // DD32 twiddles are generated as exact host double split, no device trigonometric precision truncation.
   std::vector<DC> roots(N/2);
   for(int j=0;j<N/2;j++){roots[j]={hds(std::cos(-2*PI*j/N)),hds(std::sin(-2*PI*j/N))};}
   rootsDevice=sycl::malloc_device<DC>(N/2,q);if(!rootsDevice)throw std::bad_alloc();
   q.memcpy(rootsDevice,roots.data(),roots.size()*sizeof(DC)).wait_and_throw();
 }
 DC* rootsDevice=nullptr;
 ~Solver(){if(rootsDevice)sycl::free(rootsDevice,q);}
 void copy(DC*dst,const DC*src){q.memcpy(dst,src,V*sizeof(DC));}
 void upload_real(const std::vector<double>& x){if(x.size()!=V)throw std::runtime_error("wrong input length");std::vector<DC> data(V);for(size_t j=0;j<V;j++)data[j]={hds(x[j]),fds(0)};q.memcpy(input.p,data.data(),V*sizeof(DC)).wait_and_throw();}
 void fft3(const DC*src,DC*dst,DC*temp,bool inverse){
   fft_axis(src,dst,2,inverse);fft_axis(dst,temp,1,inverse);fft_axis(temp,dst,0,inverse);
 }
 void fft_axis(const DC*in, DC*out,int axis,bool inverse){
   const int n=N;const auto qsize=Q;const DC*rt=rootsDevice;unsigned bits=0;for(int m=n;m>1;m>>=1)++bits; const DS invn=hds(1.0/n);
   std::size_t groups=size_t(3)*n*n;std::size_t threads=n/2;
   q.submit([&](sycl::handler& h){
     sycl::local_accessor<DC,1> loc(sycl::range<1>(n),h);
     h.parallel_for(sycl::nd_range<1>(sycl::range<1>(groups*threads),sycl::range<1>(threads)),
     [=](sycl::nd_item<1> id){
       int tid=int(id.get_local_id(0));std::size_t g=id.get_group(0);
       std::size_t comp=g/(n*n),line=g%(n*n);
       std::size_t base=0,stride=0;
       if(axis==2){base=comp*qsize+line*n;stride=1;}
       else if(axis==1){base=comp*qsize+(line/n)*n*n+(line%n);stride=n;}
       else{base=comp*qsize+(line/n)*n+(line%n);stride=n*n;}
       loc[tid*2]=in[base+stride*bitrev(tid*2,bits)];
       loc[tid*2+1]=in[base+stride*bitrev(tid*2+1,bits)];
       id.barrier(sycl::access::fence_space::local_space);
       for(int m=2;m<=n;m*=2){int half=m/2;int j=tid%half;int block=tid/half;
         int l=block*m+j,r=l+half;
         DC w=rt[j*(n/m)];if(inverse)w.i=dneg(w.i);
         DC u=loc[l],v=zmul(w,loc[r]);
         loc[l]=zadd(u,v);loc[r]=zsub(u,v);
         id.barrier(sycl::access::fence_space::local_space);
       }
       DC vl=loc[tid*2],vr=loc[tid*2+1];
       if(inverse){vl=zmulr(vl,invn);vr=zmulr(vr,invn);}
       out[base+stride*(tid*2)]=vl;out[base+stride*(tid*2+1)]=vr;
     });
   });
 }
 void project(DC*dst,const DC*src){int n=N;size_t Q0=Q;const DS* fk=freq.p,*ik=invk.p;
   q.parallel_for(sycl::range<1>(Q),[=](sycl::id<1> id){size_t j=id[0];int x=int(j/(n*n)),y=int((j/n)%n),z=int(j%n);
     int xi=(x<=n/2?x:x-n),yi=(y<=n/2?y:y-n),zi=(z<=n/2?z:z-n);
     bool m=((xi<0?-xi:xi)*3<n && (yi<0?-yi:yi)*3<n && (zi<0?-zi:zi)*3<n);
     if(!m){dst[j]=dst[Q0+j]=dst[2*Q0+j]=zzero();return;}
     DS kx=fk[x],ky=fk[y],kz=fk[z];
     DC sum=zadd(zadd(zmulr(src[j],kx),zmulr(src[Q0+j],ky)),zmulr(src[2*Q0+j],kz));
     DC longitudinal=zmulr(sum,ik[j]);
     DC vx=zsub(src[j],zmulr(longitudinal,kx));
     DC vy=zsub(src[Q0+j],zmulr(longitudinal,ky));
     DC vz=zsub(src[2*Q0+j],zmulr(longitudinal,kz));
     dst[j]=vx;dst[Q0+j]=vy;dst[2*Q0+j]=vz;
   });
 }
 void curl(DC*dst,const DC*src){int n=N;size_t Q0=Q;const DS*fk=freq.p;
   q.parallel_for(sycl::range<1>(Q),[=](sycl::id<1> id){size_t j=id[0];int x=int(j/(n*n)),y=int((j/n)%n),z=int(j%n);
     DS kx=fk[x],ky=fk[y],kz=fk[z];
     DC ux=src[j],uy=src[Q0+j],uz=src[2*Q0+j];
     dst[j]=zimul(zsub(zmulr(uz,ky),zmulr(uy,kz)));
     dst[Q0+j]=zimul(zsub(zmulr(ux,kz),zmulr(uz,kx)));
     dst[2*Q0+j]=zimul(zsub(zmulr(uy,kx),zmulr(ux,ky)));
   });
 }
 void crossreal(DC*dst,const DC*v,const DC*w){size_t Q0=Q;
   q.parallel_for(sycl::range<1>(Q),[=](sycl::id<1> id){size_t j=id[0];
     DS vx=v[j].r,vy=v[Q0+j].r,vz=v[2*Q0+j].r;
     DS wx=w[j].r,wy=w[Q0+j].r,wz=w[2*Q0+j].r;
     dst[j]={dsub(dmul(vy,wz),dmul(vz,wy)),fds(0)};
     dst[Q0+j]={dsub(dmul(vz,wx),dmul(vx,wz)),fds(0)};
     dst[2*Q0+j]={dsub(dmul(vx,wy),dmul(vy,wx)),fds(0)};
   });
 }
 void sum2(DC*dst,const DC*x,const DC*y,DS factor){q.parallel_for(sycl::range<1>(V),[=](sycl::id<1>id){size_t j=id[0];dst[j]=zadd(x[j],zmulr(y[j],factor));});}
 void sum4(DC*dst,const DC*x,const DC*kA,const DC*kB,const DC*kC,const DC*kD,DS step){
   q.parallel_for(sycl::range<1>(V),[=](sycl::id<1>id){size_t j=id[0];
    DC v=zadd(zadd(kA[j],zmulr(kB[j],fds(2))),zadd(zmulr(kC[j],fds(2)),kD[j]));dst[j]=zadd(x[j],zmulr(v,step));
   });
 }
 void rhs(const DC*src,DC*dst){
   project(cv.p,src);curl(cw.p,cv.p);fft3(cv.p,rv.p,work.p,true);fft3(cw.p,rw.p,work.p,true);
   crossreal(nl.p,rv.p,rw.p);fft3(nl.p,dst,work.p,false);project(dst,dst);
 }
 void rk4(const DC*src,DC*dst,double dt){DS half=hds(0.5*dt),full=hds(dt);
   rhs(src,k1.p);sum2(stage.p,src,k1.p,half);rhs(stage.p,k2.p);
   sum2(stage.p,src,k2.p,half);rhs(stage.p,k3.p);
   sum2(stage.p,src,k3.p,full);rhs(stage.p,k4.p);
   sum4(dst,src,k1.p,k2.p,k3.p,k4.p,hds(dt/6));project(dst,dst);
 }
 void init_from_real(const std::vector<double>& r,DC* dst){upload_real(r);fft3(input.p,dst,work.p,false);project(dst,dst);}
 double distance(const DC*x,const DC*y){const size_t Q0=Q;auto parts=partial.p;int G=GROUP;const DC* vreal=rv.p;
   q.submit([&](sycl::handler& h){sycl::local_accessor<DS,1> loc(sycl::range<1>(G),h);
     h.parallel_for(sycl::nd_range<1>(sycl::range<1>(((Q+G-1)/G)*G),sycl::range<1>(G)),[=](sycl::nd_item<1>it){
      size_t j=it.get_global_id(0);size_t g=it.get_group(0);int tid=int(it.get_local_id(0));DS total=fds(0);
      if(j<Q0)for(int c=0;c<3;c++){DC d=zsub(x[c*Q0+j],y[c*Q0+j]);total=dsum(total,dsum(dmul(d.r,d.r),dmul(d.i,d.i)));}
      loc[tid]=total;it.barrier(sycl::access::fence_space::local_space);
      for(int span=G/2;span>0;span/=2){if(tid<span)loc[tid]=dsum(loc[tid],loc[tid+span]);it.barrier(sycl::access::fence_space::local_space);}
      if(tid==0)parts[g]=loc[0];
     });
   });
   std::vector<DS> vals(partial.n);q.memcpy(vals.data(),partial.p,vals.size()*sizeof(DS)).wait_and_throw();
   long double total=0;for(auto z:vals)total+=hval(z);
   return std::sqrt(std::max(static_cast<double>(total),0.0))/Q;
 }
 double maximum(const DC*x){fft3(x,rv.p,work.p,true);size_t Q0=Q;auto parts=maxpartial.p;int G=GROUP;const DC* vreal=rv.p;
   q.submit([&](sycl::handler& h){sycl::local_accessor<float,1> loc(sycl::range<1>(G),h);
     h.parallel_for(sycl::nd_range<1>(sycl::range<1>(((Q+G-1)/G)*G),sycl::range<1>(G)),[=](sycl::nd_item<1>it){
       size_t j=it.get_global_id(0);int tid=int(it.get_local_id(0));float v=0;
       if(j<Q0){for(int c=0;c<3;c++){DS z=vreal[c*Q0+j].r;float val=z.h+z.l;v+=val*val;}}
       loc[tid]=v;it.barrier(sycl::access::fence_space::local_space);
       for(int span=G/2;span>0;span/=2){if(tid<span)loc[tid]=sycl::fmax(loc[tid],loc[tid+span]);it.barrier(sycl::access::fence_space::local_space);}
       if(tid==0)parts[it.get_group(0)]=loc[0];
     });
   });
   std::vector<float> vals(maxpartial.n);q.memcpy(vals.data(),parts,vals.size()*sizeof(float)).wait_and_throw();
   return std::sqrt(std::max(0.f,*std::max_element(vals.begin(),vals.end())));
 }
 struct Stats{double E,H,div;};
 Stats stats(const DC*x){std::vector<DC> vals(V);q.memcpy(vals.data(),x,V*sizeof(DC)).wait_and_throw();
    double en=0,he=0,dv=0;
    for(size_t j=0;j<Q;j++){
      int a=int(j/(N*N)),b=int((j/N)%N),c=int(j%N);
      double kx=(a<=N/2?a:a-N)*2*PI/box,ky=(b<=N/2?b:b-N)*2*PI/box,kz=(c<=N/2?c:c-N)*2*PI/box;
      std::array<std::complex<double>,3> u;
      for(int l=0;l<3;l++){DC v=vals[size_t(l)*Q+j];u[l]={hval(v.r),hval(v.i)};en+=std::norm(u[l]);}
      std::array<std::complex<double>,3> w={{std::complex<double>(0,1)*(ky*u[2]-kz*u[1]),std::complex<double>(0,1)*(kz*u[0]-kx*u[2]),std::complex<double>(0,1)*(kx*u[1]-ky*u[0])}};
      he+=std::real(std::conj(u[0])*w[0]+std::conj(u[1])*w[1]+std::conj(u[2])*w[2]);
      dv+=std::norm(kx*u[0]+ky*u[1]+kz*u[2]);
    }
    double sc=box*box*box/(double(Q)*double(Q));return {0.5*sc*en,sc*he,std::sqrt(dv)/double(Q)};
 }
 // Export the actual evolved UNPERTURBED spectral Euler state to physical-space velocity.
 // Inverse DD32 FFT runs on Intel GPU. Only the resulting real values are copied
 // to CPU as IEEE-754 binary64 containers; no GPU FP64 arithmetic or CPU evolution.
 double save_velocity_snapshot(const DC* state, const std::string& path) {
   if(!std::numeric_limits<double>::is_iec559 || sizeof(double)!=8)
     throw std::runtime_error("SNAPSHOT_REQUIRES_IEEE754_FLOAT64_HOST");
   fft3(state,rv.p,work.p,true);
   std::vector<DC> spectral_real(V);
   q.memcpy(spectral_real.data(),rv.p,V*sizeof(DC)).wait_and_throw();
   std::vector<double> host(V);
   double max_imag=0;
   for(std::size_t j=0;j<V;++j){
     host[j]=hval(spectral_real[j].r);
     max_imag=std::max(max_imag,std::abs(hval(spectral_real[j].i)));
     if(!std::isfinite(host[j]))throw std::runtime_error("SNAPSHOT_NONFINITE_VELOCITY");
   }
   const std::string partial=path+".partial";
   {std::ofstream out(partial,std::ios::binary|std::ios::trunc);
    if(!out)throw std::runtime_error("SNAPSHOT_OPEN_FAILED");
    out.write(reinterpret_cast<const char*>(host.data()),std::streamsize(V*sizeof(double)));
    out.flush();if(!out)throw std::runtime_error("SNAPSHOT_WRITE_FAILED");}
   if(std::rename(partial.c_str(),path.c_str())!=0)
     throw std::runtime_error("SNAPSHOT_ATOMIC_RENAME_FAILED");
   return max_imag;
 }
 std::string device_name()const{return q.get_device().get_info<sycl::info::device::name>();}
};
struct Args{int N=16,samples=256,steps_cap=3000;double box=5.0,core=0.25,t_end=0.035,dt_max=0.0035,cfl=0.12,epsilon=1e-4;std::string input,output,snapshot_dir;std::vector<int>ns={0,2};std::vector<double>snapshot_times;};
std::string esc(const std::string&s){std::string x;for(char c:s){if(c=='\\'||c=='\"')x+='\\';if(c=='\n')x+="\\n";else x+=c;}return x;}
Args args_parse(int argc,char**argv){Args a;for(int i=1;i<argc;i++){std::string k=argv[i];if(k=="--probe")continue;
  if(i+1>=argc)throw std::runtime_error("MISSING_ARG_VALUE "+k);std::string v=argv[++i];
  if(k=="--N")a.N=std::stoi(v);else if(k=="--box")a.box=std::stod(v);else if(k=="--core")a.core=std::stod(v);
  else if(k=="--t-end")a.t_end=std::stod(v);else if(k=="--dt-max")a.dt_max=std::stod(v);else if(k=="--cfl")a.cfl=std::stod(v);
  else if(k=="--epsilon")a.epsilon=std::stod(v);else if(k=="--steps-cap")a.steps_cap=std::stoi(v);
  else if(k=="--input")a.input=v;else if(k=="--output")a.output=v;
  else if(k=="--snapshot-dir")a.snapshot_dir=v;
  else if(k=="--snapshot-times"){
    a.snapshot_times.clear();std::istringstream st(v);std::string item;
    while(std::getline(st,item,',')){if(item.empty())throw std::runtime_error("SNAPSHOT_EMPTY_TIME");
      a.snapshot_times.push_back(std::stod(item));}
  }
  else if(k=="--n-values"){a.ns.clear();std::istringstream st(v);std::string part;while(std::getline(st,part,','))a.ns.push_back(std::stoi(part));}
  else throw std::runtime_error("UNKNOWN_ARG "+k);
 }
 if(a.input.empty()||a.output.empty())throw std::runtime_error("NEED_INPUT_AND_OUTPUT");
 if(a.N<16||(a.N&(a.N-1))||a.N>256||a.box<=0||a.t_end<=0||a.dt_max<=0||a.cfl<=0||a.core<=0||a.steps_cap<1||a.ns.empty())throw std::runtime_error("BAD_CONFIG");
 if(a.ns.front()!=0 || a.ns.size()>7)throw std::runtime_error("REQUIRE_ZERO_FIRST_AND_AT_MOST_SEVEN_TWISTS");
 for(int n:a.ns)if(n < -3 || n>3)throw std::runtime_error("TWIST_OUT_OF_RANGE");
 if(a.snapshot_times.empty()!=a.snapshot_dir.empty())throw std::runtime_error("SNAPSHOT_TIMES_AND_DIR_REQUIRED_TOGETHER");
 if(a.snapshot_times.size()>16)throw std::runtime_error("SNAPSHOT_AT_MOST_16_TIMES");
 double prev=-1;
 for(double t:a.snapshot_times){
   if(!std::isfinite(t) || t<0 || t>a.t_end || t<=prev)
     throw std::runtime_error("SNAPSHOT_TIMES_MUST_ASCEND_AND_LIE_IN_0_TO_TEND");
   prev=t;
 }
 return a;
}
void output_array(std::ostream&os,const std::vector<double>&a){os<<'[';for(size_t i=0;i<a.size();i++){if(i)os<<',';os<<a[i];}os<<']';}
std::vector<double> read_input(const std::string&name,std::size_t count){std::ifstream f(name,std::ios::binary|std::ios::ate);if(!f)throw std::runtime_error("INPUT_NOT_FOUND");auto n=f.tellg();if(n!=std::streamoff(count*sizeof(double)))throw std::runtime_error("INPUT_LENGTH_MISMATCH");f.seekg(0);std::vector<double>v(count);f.read(reinterpret_cast<char*>(v.data()),std::streamsize(count*sizeof(double)));if(!f)throw std::runtime_error("INPUT_READ_FAIL");return v;}
int main(int argc,char**argv){try{
 bool probe=argc==2&&std::string(argv[1])=="--probe";
 if(probe){sycl::device dev(sycl::gpu_selector_v);std::string name=dev.get_info<sycl::info::device::name>();
   std::cout<<"{\"device\":\""<<esc(name)<<"\",\"provider\":\"intel\",\"native_sycl\":true,\"science_executed\":false,\"device_fp64\":"<<(dev.has(sycl::aspect::fp64)?"true":"false")<<"}\n";return name.find("Intel")!=std::string::npos?0:4;}
 Args a=args_parse(argc,argv);Solver s(a.N,a.box);
 const std::size_t V=3*std::size_t(a.N)*a.N*a.N;
 std::vector<double>fields=read_input(a.input,3*V),base(fields.begin(),fields.begin()+V),twist(fields.begin()+V,fields.begin()+2*V),kick(fields.begin()+2*V,fields.end());
 s.init_from_real(kick,s.kickhat.p);
 std::ostringstream result;result<<std::setprecision(17);
 result<<"{\"schema\":\"A080-NATIVE-SYCL-DD32-1\",\"device_name\":\""<<esc(s.device_name())<<"\",\"precision\":\"dd32-fp32x2\",\"native_full_euler\":true,\"framework_native_worker_attested\":false,\"results\":[";
 for(size_t ni=0;ni<a.ns.size();ni++){
   int n=a.ns[ni];std::vector<double>raw(V);for(size_t j=0;j<V;j++)raw[j]=base[j]+n*twist[j];
   s.init_from_real(raw,s.ref0.p);s.sum2(s.per0.p,s.ref0.p,s.kickhat.p,fds(1));s.project(s.per0.p,s.per0.p);
   auto initial=s.stats(s.ref0.p);std::vector<double>ts,ds;
   DC*ref=s.ref0.p;DC*per=s.per0.p;DC*rn=s.ref1.p;DC*pn=s.per1.p;
   double t=0;int steps=0;std::size_t next_snapshot=0;
   std::ostringstream snapshot_json;snapshot_json<<std::setprecision(17)<<'[';
   auto emit_snapshot=[&](){
     const std::string label=(n>=0?"+":"")+std::to_string(n);
     const std::string filename="n_"+label+"_snapshot_"+std::to_string(next_snapshot)+".bin";
     const double max_imag=s.save_velocity_snapshot(ref,a.snapshot_dir+"/"+filename);
     if(next_snapshot)snapshot_json<<',';
     snapshot_json<<"{\"time\":"<<t<<",\"step\":"<<steps
       <<",\"file\":\""<<filename<<"\",\"max_inverse_fft_imaginary\":"<<max_imag<<'}';
     ++next_snapshot;
   };
   for(;steps<=a.steps_cap;){
     ts.push_back(t);ds.push_back(s.distance(ref,per));
     if(next_snapshot<a.snapshot_times.size() &&
         std::abs(t-a.snapshot_times[next_snapshot])<=2e-13*std::max(1.,a.t_end))
       emit_snapshot();
     if(t>=a.t_end-1e-13)break;
     double umax=std::max(s.maximum(ref),s.maximum(per));
     double dt=std::min({a.dt_max,a.cfl*s.dx/std::max(umax,1e-10),a.t_end-t});
     for(double frac:{0.30,0.40,0.50,0.60,0.70,0.80}){double target=frac*a.t_end;if(target>t+1e-12*a.t_end){dt=std::min(dt,target-t);break;}}
     if(next_snapshot<a.snapshot_times.size()){
       const double target=a.snapshot_times[next_snapshot];
       if(target>t+1e-12*std::max(1.,a.t_end))dt=std::min(dt,target-t);
     }
     if(!(std::isfinite(dt)&&dt>1e-12))throw std::runtime_error("CFL_DT_UNDERFLOW");
     s.rk4(ref,rn,dt);s.rk4(per,pn,dt);std::swap(ref,rn);std::swap(per,pn);t+=dt;
     for(double frac:{0.30,0.40,0.50,0.60,0.70,0.80})if(std::abs(t-frac*a.t_end)<2e-13*std::max(a.t_end,1.))t=frac*a.t_end;
     if(next_snapshot<a.snapshot_times.size() &&
        std::abs(t-a.snapshot_times[next_snapshot])<2e-13*std::max(1.,a.t_end))
       t=a.snapshot_times[next_snapshot];
     steps++;
     if(steps%10==0)std::cerr<<"[A080][NATIVE-SYCL-DD32] n="<<n<<" step="<<steps<<" t="<<t<<'/'<<a.t_end<<'\n';
   }
   if(steps>a.steps_cap)throw std::runtime_error("STEPS_CAP_EXCEEDED");
   if(next_snapshot!=a.snapshot_times.size())throw std::runtime_error("SNAPSHOTS_MISSING_AT_REQUESTED_TIMES");
   snapshot_json<<']';
   auto last=s.stats(ref);
   if(ni)result<<',';result<<"{\"n\":"<<n<<",\"t_end\":"<<t<<",\"steps\":"<<steps<<",\"times\":";
   output_array(result,ts);result<<",\"distance\":";output_array(result,ds);
   result<<",\"snapshots\":"<<snapshot_json.str();
   result<<",\"separation_initial\":"<<ds.front()<<",\"separation_final\":"<<ds.back()
      <<",\"energy_drift_relative\":"<<(last.E-initial.E)/std::max(initial.E,1e-30)
      <<",\"helicity_drift_relative\":"<<(last.H-initial.H)/std::max(std::abs(initial.H),1e-10)
      <<",\"invariants_initial\":{\"kinetic_energy\":"<<initial.E<<",\"helicity\":"<<initial.H<<",\"divergence_l2\":"<<initial.div<<"}"
      <<",\"invariants_final\":{\"kinetic_energy\":"<<last.E<<",\"helicity\":"<<last.H<<",\"divergence_l2\":"<<last.div<<"}}";
 }
 result<<"]}\n";std::ofstream o(a.output,std::ios::binary|std::ios::trunc);if(!o)throw std::runtime_error("OUTPUT_CREATE_FAIL");o<<result.str();if(!o)throw std::runtime_error("OUTPUT_WRITE_FAIL");
 std::cout<<"NATIVE_SYCL_DD32_EXECUTED "<<a.ns.size()<<" twist cases\n";return 0;
}catch(const std::exception&e){std::cerr<<"A080_NATIVE_SYCL_FAILED "<<e.what()<<'\n';return 3;}}
