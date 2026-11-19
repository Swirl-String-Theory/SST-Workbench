// A075-v0.2.15.2: genuine Intel Arc SYCL GPU float-float (DD32) interaction sum.
// NEVER float64 GPU, NEVER CPU fallback, NEVER count as full Euler/NK backend.
// Input/Output is identical to gl4_field_cpp.cpp.
#include <sycl/sycl.hpp>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>
#include <string>
using Vec=std::array<double,3>;
struct DS {float hi,lo;};
static DS from_double(double x){float h=(float)x;return {h,(float)(x-(double)h)};}
static double to_double(DS x){return (double)x.hi+(double)x.lo;}
static inline DS add(DS a,DS b){
 float s=a.hi+b.hi;float v=s-a.hi;
 float t=((b.hi-v)+(a.hi-(s-v)))+a.lo+b.lo;
 float h=s+t;return {h,t-(h-s)};
}
static inline DS neg(DS a){return {-a.hi,-a.lo};}
static inline DS sub(DS a,DS b){return add(a,neg(b));}
static inline DS mul(DS a,DS b){
 float p=a.hi*b.hi;
 float e=sycl::fma(a.hi,b.hi,-p)+a.hi*b.lo+a.lo*b.hi;
 float h=p+e;return {h,e-(h-p)};
}
static inline DS div(DS a, DS b){
 float q1=a.hi/b.hi;DS q={q1,0.f};
 DS rem=sub(a,mul(b,q));
 float q2=rem.hi/b.hi;
 return add(q,{q2,0.f});
}
static inline DS sqroot(DS a){
 float s=sycl::sqrt(a.hi);DS root={s,0.f};
 DS rem=sub(a,mul(root,root));
 return add(root,{rem.hi/(2.f*s),0.f});
}
int main(int argc,char**argv){
 if(argc!=3){std::cerr<<"usage: intel_dd32 input.bin output.bin\n";return 2;}
 int32_t nt=0,ns=0;double delta=0;
 std::ifstream is(argv[1],std::ios::binary);if(!is)return 2;
 is.read((char*)&nt,4);is.read((char*)&ns,4);is.read((char*)&delta,8);
 if(!is||nt<1||ns<1||nt>131072||ns>1048576||!std::isfinite(delta)||delta<=0)return 2;
 std::vector<Vec> t(nt),s(ns),d(ns),o(nt);
 is.read((char*)t.data(),nt*sizeof(Vec));is.read((char*)s.data(),ns*sizeof(Vec));is.read((char*)d.data(),ns*sizeof(Vec));
 if(!is||is.peek()!=EOF)return 2;
 try{
  sycl::device dev=sycl::device(sycl::gpu_selector_v);
  if(dev.get_info<sycl::info::device::vendor_id>()!=0x8086){
   std::cerr<<"INTEL_ARC_GPU_REQUIRED_NO_FALLBACK\n";return 3;
  }
  sycl::queue q(dev);
  std::vector<DS> ht(nt*3),hs(ns*3),hd(ns*3),ho(nt*3);
  for(int i=0;i<nt;i++)for(int j=0;j<3;j++)ht[3*i+j]=from_double(t[i][j]);
  for(int i=0;i<ns;i++)for(int j=0;j<3;j++){
   hs[3*i+j]=from_double(s[i][j]);hd[3*i+j]=from_double(d[i][j]);
  }
  // Buffers ensure output transfer after q.wait_and_throw().
  {
   sycl::buffer<DS,1> bt(ht.data(),sycl::range<1>(ht.size()));
   sycl::buffer<DS,1> bs(hs.data(),sycl::range<1>(hs.size()));
   sycl::buffer<DS,1> bd(hd.data(),sycl::range<1>(hd.size()));
   sycl::buffer<DS,1> bo(ho.data(),sycl::range<1>(ho.size()));
   DS dd=from_double(delta); DS dd2=mul(dd,dd);DS half={0.5f,0.f};
   q.submit([&](sycl::handler& h){
    auto a=bt.get_access<sycl::access::mode::read>(h);
    auto b=bs.get_access<sycl::access::mode::read>(h);
    auto c=bd.get_access<sycl::access::mode::read>(h);
    auto out=bo.get_access<sycl::access::mode::write>(h);
    h.parallel_for(sycl::range<1>(nt),[=](sycl::id<1> idx){
     int i=(int)idx[0];DS x=a[3*i],y=a[3*i+1],z=a[3*i+2];
     DS u={0,0},v={0,0},w={0,0};
     for(int j=0;j<ns;j++){
      DS rx=sub(x,b[3*j]),ry=sub(y,b[3*j+1]),rz=sub(z,b[3*j+2]);
      DS den=add(add(add(mul(rx,rx),mul(ry,ry)),mul(rz,rz)),dd2);
      DS scale=div(half,mul(den,sqroot(den)));
      u=add(u,mul(sub(mul(c[3*j+1],rz),mul(c[3*j+2],ry)),scale));
      v=add(v,mul(sub(mul(c[3*j+2],rx),mul(c[3*j],rz)),scale));
      w=add(w,mul(sub(mul(c[3*j],ry),mul(c[3*j+1],rx)),scale));
     }
     out[3*i]=u;out[3*i+1]=v;out[3*i+2]=w;
    });
   });q.wait_and_throw();
  }
  for(int i=0;i<nt;i++)for(int j=0;j<3;j++)o[i][j]=to_double(ho[3*i+j]);
  std::ofstream os(argv[2],std::ios::binary|std::ios::trunc);os.write((char*)o.data(),nt*sizeof(Vec));
  if(!os)return 2;
  std::cout<<"A075_INTEL_ARC_DD32_REAL_EXECUTION device="<<dev.get_info<sycl::info::device::name>()<<" nt="<<nt<<" ns="<<ns<<"\n";
  return 0;
 }catch(const sycl::exception&e){std::cerr<<"SYCL_EXECUTION_FAILED: "<<e.what()<<"\n";return 3;}
}
