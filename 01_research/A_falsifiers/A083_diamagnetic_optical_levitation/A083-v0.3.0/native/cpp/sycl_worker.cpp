#include <sycl/sycl.hpp>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <iomanip>
#include <vector>
#include <string>
#include <stdexcept>
#include <cmath>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

constexpr uint32_t MAGIC_REQ=0x32545353,MAGIC_RES=0x32525353,VERSION=3,
                   CMD_F32=2,CMD_F64=3,CMD_DD32=4,CMD_MAG_DD32=10,CMD_THERMAL_DD32=11,CMD_QUIT=9;
constexpr uint64_t MAX_INTERACTIONS=250000000ULL;
constexpr double INV4PI_D=0.079577471545947667884441881686257181;

template<class T> bool read_exact(std::istream& s,T* p,size_t n=1){s.read(reinterpret_cast<char*>(p),sizeof(T)*n);return size_t(s.gcount())==sizeof(T)*n;}
template<class T> void write_exact(std::ostream& s,const T* p,size_t n=1){s.write(reinterpret_cast<const char*>(p),sizeof(T)*n);}
std::string esc(const std::string& s){std::string o;for(char c:s){if(c=='"'||c=='\\')o+='\\';if(c=='\n')o+="\\n";else o+=c;}return o;}
void err(uint64_t rid,uint32_t code,const std::string& msg){uint32_t m=MAGIC_RES,v=VERSION,dt=0;uint64_t n=msg.size(),kns=0;write_exact(std::cout,&m);write_exact(std::cout,&v);write_exact(std::cout,&code);write_exact(std::cout,&dt);write_exact(std::cout,&rid);write_exact(std::cout,&n);write_exact(std::cout,&kns);std::cout.write(msg.data(),msg.size());std::cout.flush();}

// DD32 / FP32x2 double-single arithmetic. This is not IEEE binary64: the
// exponent range remains binary32 and the nominal significand capacity is ~48 bits.
struct DS{float hi,lo;};
inline DS ds_from_float(float a){return DS{a,0.0f};}
inline DS ds_neg(DS a){return DS{-a.hi,-a.lo};}
inline DS ds_split_host(double x){float h=static_cast<float>(x);float l=static_cast<float>(x-static_cast<double>(h));return DS{h,l};}
inline DS ds_quick_two_sum(float a,float b){float s=a+b;float e=b-(s-a);return DS{s,e};}
inline DS ds_two_sum(float a,float b){float s=a+b;float bb=s-a;float e=(a-(s-bb))+(b-bb);return DS{s,e};}
inline DS ds_add(DS a,DS b){DS t=ds_two_sum(a.hi,b.hi);float e=t.lo+(a.lo+b.lo);return ds_quick_two_sum(t.hi,e);}
inline DS ds_sub(DS a,DS b){return ds_add(a,ds_neg(b));}
inline DS ds_mul(DS a,DS b){
    float p=a.hi*b.hi;
    float e=sycl::fma(a.hi,b.hi,-p);
    e += a.hi*b.lo + a.lo*b.hi;
    e += a.lo*b.lo;
    return ds_quick_two_sum(p,e);
}
inline DS ds_div(DS a,DS b){
    DS q=ds_from_float(a.hi/b.hi);
    for(int k=0;k<3;++k){DS r=ds_sub(a,ds_mul(b,q));float qi=(r.hi+r.lo)/b.hi;q=ds_add(q,ds_from_float(qi));}
    return q;
}
inline DS ds_sqrt(DS a){
    float seed=sycl::sqrt(a.hi+a.lo);DS y=ds_from_float(seed);DS two=ds_from_float(2.0f);
    for(int k=0;k<2;++k){DS r=ds_sub(a,ds_mul(y,y));DS corr=ds_div(r,ds_mul(two,y));y=ds_add(y,corr);}
    return y;
}

template<typename T,class K> uint64_t biot(sycl::queue& q,const std::vector<T>& p,uint64_t n,const std::vector<T>& x,uint64_t m,double gamma,double core,std::vector<T>& v){
  sycl::buffer<T,1> bp(p.data(),sycl::range<1>(p.size())),bx(x.data(),sycl::range<1>(x.size())),bv(v.data(),sycl::range<1>(v.size()));
  T scale=T(gamma*INV4PI_D),a2=T(core*core);
  auto e=q.submit([&](sycl::handler& h){auto P=bp.template get_access<sycl::access::mode::read>(h);auto X=bx.template get_access<sycl::access::mode::read>(h);auto V=bv.template get_access<sycl::access::mode::write>(h);h.parallel_for<K>(sycl::range<1>(m),[=](sycl::id<1> id){uint64_t j=id[0];T vx=0,vy=0,vz=0;for(uint64_t s=0;s<n;++s){uint64_t t=(s+1)%n;T ax=P[3*s],ay=P[3*s+1],az=P[3*s+2],bx=P[3*t],by=P[3*t+1],bz=P[3*t+2];T dlx=bx-ax,dly=by-ay,dlz=bz-az,mx=T(.5)*(ax+bx),my=T(.5)*(ay+by),mz=T(.5)*(az+bz),rx=X[3*j]-mx,ry=X[3*j+1]-my,rz=X[3*j+2]-mz,D=rx*rx+ry*ry+rz*rz+a2,inv=T(1)/(D*sycl::sqrt(D));vx+=scale*(dly*rz-dlz*ry)*inv;vy+=scale*(dlz*rx-dlx*rz)*inv;vz+=scale*(dlx*ry-dly*rx)*inv;}V[3*j]=vx;V[3*j+1]=vy;V[3*j+2]=vz;});}); e.wait();
  uint64_t start=e.template get_profiling_info<sycl::info::event_profiling::command_start>(),end=e.template get_profiling_info<sycl::info::event_profiling::command_end>(); return end>start?end-start:0;
}

class KDD32;
uint64_t biot_dd32(sycl::queue& q,const std::vector<double>& p64,uint64_t n,const std::vector<double>& x64,uint64_t m,double gamma,double core,std::vector<double>& out){
  std::vector<DS> p(p64.size()),x(x64.size()),v(3*m);
  for(size_t i=0;i<p64.size();++i)p[i]=ds_split_host(p64[i]);
  for(size_t i=0;i<x64.size();++i)x[i]=ds_split_host(x64[i]);
  DS g=ds_split_host(gamma),inv4pi=ds_split_host(INV4PI_D),scale=ds_mul(g,inv4pi),c=ds_split_host(core),a2=ds_mul(c,c),half=ds_from_float(0.5f),one=ds_from_float(1.0f);
  uint64_t start=0,end=0;
  {
    sycl::buffer<DS,1> bp(p.data(),sycl::range<1>(p.size())),bx(x.data(),sycl::range<1>(x.size())),bv(v.data(),sycl::range<1>(v.size()));
    auto e=q.submit([&](sycl::handler& h){
      auto P=bp.template get_access<sycl::access::mode::read>(h);auto X=bx.template get_access<sycl::access::mode::read>(h);auto V=bv.template get_access<sycl::access::mode::write>(h);
      h.parallel_for<KDD32>(sycl::range<1>(m),[=](sycl::id<1> id){
        uint64_t j=id[0];DS vx=ds_from_float(0.0f),vy=ds_from_float(0.0f),vz=ds_from_float(0.0f);
        for(uint64_t s=0;s<n;++s){
          uint64_t t=(s+1)%n;
          DS ax=P[3*s],ay=P[3*s+1],az=P[3*s+2],bbx=P[3*t],bby=P[3*t+1],bbz=P[3*t+2];
          DS dlx=ds_sub(bbx,ax),dly=ds_sub(bby,ay),dlz=ds_sub(bbz,az);
          DS mx=ds_mul(half,ds_add(ax,bbx)),my=ds_mul(half,ds_add(ay,bby)),mz=ds_mul(half,ds_add(az,bbz));
          DS rx=ds_sub(X[3*j],mx),ry=ds_sub(X[3*j+1],my),rz=ds_sub(X[3*j+2],mz);
          DS D=ds_add(ds_add(ds_mul(rx,rx),ds_mul(ry,ry)),ds_add(ds_mul(rz,rz),a2));
          DS inv=ds_div(one,ds_mul(D,ds_sqrt(D)));
          DS cx=ds_sub(ds_mul(dly,rz),ds_mul(dlz,ry));
          DS cy=ds_sub(ds_mul(dlz,rx),ds_mul(dlx,rz));
          DS cz=ds_sub(ds_mul(dlx,ry),ds_mul(dly,rx));
          DS f=ds_mul(scale,inv);
          vx=ds_add(vx,ds_mul(f,cx));vy=ds_add(vy,ds_mul(f,cy));vz=ds_add(vz,ds_mul(f,cz));
        }
        V[3*j]=vx;V[3*j+1]=vy;V[3*j+2]=vz;
      });
    });
    e.wait();
    start=e.get_profiling_info<sycl::info::event_profiling::command_start>();
    end=e.get_profiling_info<sycl::info::event_profiling::command_end>();
  } // buffer destructors copy DD32 results back to host vector v
  out.resize(3*m);for(size_t i=0;i<v.size();++i)out[i]=static_cast<double>(v[i].hi)+static_cast<double>(v[i].lo);
  return end>start?end-start:0;
}


// --- A083-v0.1.4 scientific magnetic-field kernel ---
// New command uses the same wire header, but n sources have [x,y,z,weighted_charge]
// and m queries have [x,y,z]; scale is Br/(4*pi), 'core' is 1.0 (not used).
// This code runs only in SYCL GPU device kernels using true FP32x2 (DS) operations.
// DD32 is NOT IEEE FP64. No host scalar computation of the magnetic field.
class KA083MagnetDD32;
uint64_t a083_magnet_dd32(sycl::queue& q,const std::vector<double>& source,uint64_t n,
                         const std::vector<double>& query,uint64_t m,double scale,
                         std::vector<double>& output){
    std::vector<DS> src(4*n),pts(3*m),vec(3*m);
    for(size_t i=0;i<src.size();++i)src[i]=ds_split_host(source[i]);
    for(size_t i=0;i<pts.size();++i)pts[i]=ds_split_host(query[i]);
    DS k=ds_split_host(scale),one=ds_from_float(1.0f);
    uint64_t begin=0,end=0;
    {
      sycl::buffer<DS,1> BS(src.data(),sycl::range<1>(src.size()));
      sycl::buffer<DS,1> BP(pts.data(),sycl::range<1>(pts.size()));
      sycl::buffer<DS,1> BO(vec.data(),sycl::range<1>(vec.size()));
      auto ev=q.submit([&](sycl::handler& h){
        auto S=BS.template get_access<sycl::access::mode::read>(h);
        auto P=BP.template get_access<sycl::access::mode::read>(h);
        auto O=BO.template get_access<sycl::access::mode::write>(h);
        h.parallel_for<KA083MagnetDD32>(sycl::range<1>(m),[=](sycl::id<1> idx){
          uint64_t j=idx[0];
          DS bx=ds_from_float(0.0f),by=ds_from_float(0.0f),bz=ds_from_float(0.0f);
          for(uint64_t i=0;i<n;++i){
            DS dx=ds_sub(P[3*j],S[4*i]);
            DS dy=ds_sub(P[3*j+1],S[4*i+1]);
            DS dz=ds_sub(P[3*j+2],S[4*i+2]);
            DS rr=ds_add(ds_add(ds_mul(dx,dx),ds_mul(dy,dy)),ds_mul(dz,dz));
            DS inv=ds_div(one,ds_mul(rr,ds_sqrt(rr)));
            DS f=ds_mul(ds_mul(k,S[4*i+3]),inv);
            bx=ds_add(bx,ds_mul(dx,f));
            by=ds_add(by,ds_mul(dy,f));
            bz=ds_add(bz,ds_mul(dz,f));
          }
          O[3*j]=bx;O[3*j+1]=by;O[3*j+2]=bz;
        });
      });
      ev.wait();
      begin=ev.get_profiling_info<sycl::info::event_profiling::command_start>();
      end=ev.get_profiling_info<sycl::info::event_profiling::command_end>();
    }
    output.resize(3*m);
    for(size_t i=0;i<vec.size();++i)output[i]=double(vec[i].hi)+double(vec[i].lo);
    return end>begin?end-begin:0;
}
// --- End of A083 scientific extension ---

class K32; class K64;

// A083-v0.2.0: a real GPU workgroup advances one thermal cell per lane.
// All heat, chi-response force-density and six-DOF updates run in this kernel.
// DD32 is compensated FP32x2, not IEEE FP64. Input coefficients have the
// registered SI units and are computed by the frozen magnetostatic baseline.
class A083ThermalDD32;
uint64_t a083_thermal_dd32(sycl::queue& q,uint64_t cells,uint64_t nc,
    const std::vector<double>& meta,const std::vector<double>& heat,
    const std::vector<double>& sense,const std::vector<double>& K,
    const std::vector<double>& inertia,const std::vector<double>& damping,
    const std::vector<double>& residual,const std::vector<double>& checkpoints,
    std::vector<double>& out){
  uint64_t n=uint64_t(std::llround(std::sqrt(double(cells))));
  if(n*n!=cells||n<3||n>32||nc<1||nc>16)throw std::runtime_error("thermal grid must be square n<=32");
  int steps=int(meta[5]),on_step=int(meta[6]),off_step=int(meta[7]);
  double dt=meta[4],diff=meta[0],loss=meta[1],dx=meta[2],dy=meta[3];
  if(!(steps>0&&dt>0&&dx>0&&dy>0&&diff>=0&&loss>=0 &&
     dt*(2*diff/(dx*dx)+2*diff/(dy*dy)+loss)<=1.0))throw std::runtime_error("unstable thermal input");
  std::vector<DS> H(cells),S(cells*6),stiff(36),mass(6),damp(6),bias(6),cp(nc),result(nc*(cells+12));
  for(size_t i=0;i<cells;i++)H[i]=ds_split_host(heat[i]);
  for(size_t i=0;i<cells*6;i++)S[i]=ds_split_host(sense[i]);
  for(int i=0;i<36;i++)stiff[i]=ds_split_host(K[i]);
  for(int i=0;i<6;i++){if(!(inertia[i]>0))throw std::runtime_error("nonpositive inertia");
      mass[i]=ds_split_host(inertia[i]);damp[i]=ds_split_host(damping[i]);bias[i]=ds_split_host(residual[i]);}
  for(size_t i=0;i<nc;i++)cp[i]=ds_split_host(checkpoints[i]);
  DS dtv=ds_split_host(dt),ax=ds_split_host(diff/(dx*dx)),ay=ds_split_host(diff/(dy*dy)),lv=ds_split_host(loss);
  uint64_t start=0,end=0;
  {
    sycl::buffer<DS,1> bH(H.data(),sycl::range<1>(cells)),bS(S.data(),sycl::range<1>(cells*6));
    sycl::buffer<DS,1> bK(stiff.data(),sycl::range<1>(36)),bM(mass.data(),sycl::range<1>(6));
    sycl::buffer<DS,1> bD(damp.data(),sycl::range<1>(6)),bR(bias.data(),sycl::range<1>(6));
    sycl::buffer<DS,1> bC(cp.data(),sycl::range<1>(nc)),bO(result.data(),sycl::range<1>(result.size()));
    auto e=q.submit([&](sycl::handler& handler){
      auto h=bH.get_access<sycl::access::mode::read>(handler);
      auto ss=bS.get_access<sycl::access::mode::read>(handler);
      auto kk=bK.get_access<sycl::access::mode::read>(handler);
      auto mm=bM.get_access<sycl::access::mode::read>(handler);
      auto dd=bD.get_access<sycl::access::mode::read>(handler);
      auto rr=bR.get_access<sycl::access::mode::read>(handler);
      auto cc=bC.get_access<sycl::access::mode::read>(handler);
      auto oo=bO.get_access<sycl::access::mode::write>(handler);
      sycl::local_accessor<DS,1> T(sycl::range<1>(cells),handler),Tnew(sycl::range<1>(cells),handler);
      sycl::local_accessor<DS,1> localF(sycl::range<1>(cells*6),handler);
      sycl::local_accessor<DS,1> Q(sycl::range<1>(6),handler),V(sycl::range<1>(6),handler),F(sycl::range<1>(6),handler);
      handler.parallel_for<A083ThermalDD32>(sycl::nd_range<1>(sycl::range<1>(cells),sycl::range<1>(cells)),[=](sycl::nd_item<1> item){
        int i=int(item.get_local_id(0)), x=i/int(n),y=i%int(n);
        T[i]=ds_from_float(0.0f);if(i==0)for(int j=0;j<6;j++){Q[j]=ds_from_float(0.0f);V[j]=ds_from_float(0.0f);F[j]=ds_from_float(0.0f);}
        item.barrier(sycl::access::fence_space::local_space);
        for(int step=0;step<steps;step++){
          DS t=T[i],lap=ds_from_float(0.0f);
          if(x>0)lap=ds_add(lap,ds_mul(ax,ds_sub(T[i-int(n)],t)));
          if(x+1<int(n))lap=ds_add(lap,ds_mul(ax,ds_sub(T[i+int(n)],t)));
          if(y>0)lap=ds_add(lap,ds_mul(ay,ds_sub(T[i-1],t)));
          if(y+1<int(n))lap=ds_add(lap,ds_mul(ay,ds_sub(T[i+1],t)));
          DS rhs=ds_sub(lap,ds_mul(lv,t));
          if(step>=on_step&&step<off_step)rhs=ds_add(rhs,h[i]);
          Tnew[i]=ds_add(t,ds_mul(dtv,rhs));
          item.barrier(sycl::access::fence_space::local_space);
          T[i]=Tnew[i];
          for(int j=0;j<6;j++)localF[i*6+j]=ds_mul(ss[i*6+j],T[i]);
          item.barrier(sycl::access::fence_space::local_space);
          if(i==0){
            for(int j=0;j<6;j++){
              DS force=ds_from_float(0.0f);
              for(int k=0;k<int(cells);k++)force=ds_add(force,localF[k*6+j]);
              F[j]=force;
            }
            for(int j=0;j<6;j++){
              DS coupling=ds_from_float(0.0f);
              for(int k=0;k<6;k++)coupling=ds_add(coupling,ds_mul(kk[6*j+k],Q[k]));
              DS acc=ds_div(ds_sub(ds_sub(ds_add(F[j],rr[j]),coupling),ds_mul(dd[j],V[j])),mm[j]);
              V[j]=ds_add(V[j],ds_mul(dtv,acc));
            }
            for(int j=0;j<6;j++)Q[j]=ds_add(Q[j],ds_mul(dtv,V[j]));
          }
          item.barrier(sycl::access::fence_space::local_space);
          for(int z=0;z<int(nc);z++)if(int(cc[z].hi)==step+1){
            oo[z*(cells+12)+i]=T[i];
            if(i==0)for(int j=0;j<6;j++){
              oo[z*(cells+12)+cells+j]=Q[j];
              oo[z*(cells+12)+cells+6+j]=F[j];
            }
          }
          item.barrier(sycl::access::fence_space::local_space);
        }
      });
    });e.wait();
    start=e.get_profiling_info<sycl::info::event_profiling::command_start>();
    end=e.get_profiling_info<sycl::info::event_profiling::command_end>();
  }
  out.resize(result.size());for(size_t i=0;i<result.size();i++)out[i]=double(result[i].hi)+double(result[i].lo);
  return end>start?end-start:0;
}

int main(int argc,char** argv){try{
  sycl::device dev(sycl::gpu_selector_v);sycl::queue q(dev,sycl::property_list{sycl::property::queue::enable_profiling{}});auto name=dev.get_info<sycl::info::device::name>();bool fp64=dev.has(sycl::aspect::fp64);
  std::string info=std::string("{\"protocol_version\":3,\"device_name\":\"")+esc(name)+"\",\"is_gpu\":"+(dev.is_gpu()?"true":"false")+",\"fp64\":"+(fp64?"true":"false")+",\"dd32\":true,\"dd32_nominal_significand_bits\":48}";
  if(argc>1&&std::string(argv[1])=="--probe"){std::cout<<info<<std::endl;return dev.is_gpu()?0:2;}
#ifdef _WIN32
  _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
  std::cerr<<"SST_WORKER_READY "<<info<<std::endl;std::cerr.flush();
  for(;;){
    uint32_t magic=0,ver=0,cmd=0,res=0;uint64_t rid=0,n=0,m=0;double gamma=0,core=0;
    if(!read_exact(std::cin,&magic))break;if(!read_exact(std::cin,&ver)||!read_exact(std::cin,&cmd)||!read_exact(std::cin,&res)||!read_exact(std::cin,&rid))break;
    if(magic!=MAGIC_REQ||ver!=VERSION){err(rid,100,"bad magic/version");break;}if(cmd==CMD_QUIT)break;
    if(!read_exact(std::cin,&n)||!read_exact(std::cin,&m)||!read_exact(std::cin,&gamma)||!read_exact(std::cin,&core))break;
    if(n<3||m<1||n>100000||m>100000||n*m>MAX_INTERACTIONS||!std::isfinite(gamma)||!std::isfinite(core)||core<=0){err(rid,101,"invalid shape/work/core");continue;}
    try{
      if(cmd==CMD_THERMAL_DD32){
        std::vector<double> meta(8),heat(n),sensitivity(n*6),stiffness(36),mass(6),damping(6),residual(6),checkpoints(m),out;
        if(!read_exact(std::cin,meta.data(),meta.size()) ||
           !read_exact(std::cin,heat.data(),heat.size()) ||
           !read_exact(std::cin,sensitivity.data(),sensitivity.size()) ||
           !read_exact(std::cin,stiffness.data(),stiffness.size()) ||
           !read_exact(std::cin,mass.data(),mass.size()) ||
           !read_exact(std::cin,damping.data(),damping.size()) ||
           !read_exact(std::cin,residual.data(),residual.size()) ||
           !read_exact(std::cin,checkpoints.data(),checkpoints.size()))break;
        uint64_t kns=a083_thermal_dd32(q,n,m,meta,heat,sensitivity,stiffness,mass,damping,residual,checkpoints,out);
        uint32_t om=MAGIC_RES,ov=VERSION,st=0,dt=3;uint64_t bytes=sizeof(double)*out.size();
        write_exact(std::cout,&om);write_exact(std::cout,&ov);write_exact(std::cout,&st);write_exact(std::cout,&dt);write_exact(std::cout,&rid);write_exact(std::cout,&bytes);write_exact(std::cout,&kns);write_exact(std::cout,out.data(),out.size());std::cout.flush();
      }else if(cmd==CMD_MAG_DD32){
        std::vector<double> source(4*n),query(3*m),out;
        if(!read_exact(std::cin,source.data(),source.size())||!read_exact(std::cin,query.data(),query.size()))break;
        uint64_t kns=a083_magnet_dd32(q,source,n,query,m,gamma,out);
        uint32_t om=MAGIC_RES,ov=VERSION,st=0,dt=3;
        uint64_t bytes=sizeof(double)*out.size();
        write_exact(std::cout,&om);write_exact(std::cout,&ov);
        write_exact(std::cout,&st);write_exact(std::cout,&dt);write_exact(std::cout,&rid);
        write_exact(std::cout,&bytes);write_exact(std::cout,&kns);
        write_exact(std::cout,out.data(),out.size());std::cout.flush();
      }else if(cmd==CMD_F32){
        std::vector<float> p(3*n),x(3*m),v(3*m);if(!read_exact(std::cin,p.data(),p.size())||!read_exact(std::cin,x.data(),x.size()))break;
        uint64_t kns=biot<float,K32>(q,p,n,x,m,gamma,core,v);uint32_t om=MAGIC_RES,ov=VERSION,st=0,dt=1;uint64_t bytes=sizeof(float)*v.size();write_exact(std::cout,&om);write_exact(std::cout,&ov);write_exact(std::cout,&st);write_exact(std::cout,&dt);write_exact(std::cout,&rid);write_exact(std::cout,&bytes);write_exact(std::cout,&kns);write_exact(std::cout,v.data(),v.size());std::cout.flush();
      }else if(cmd==CMD_F64){
        if(!fp64){err(rid,102,"device has no native fp64");continue;}std::vector<double> p(3*n),x(3*m),v(3*m);if(!read_exact(std::cin,p.data(),p.size())||!read_exact(std::cin,x.data(),x.size()))break;
        uint64_t kns=biot<double,K64>(q,p,n,x,m,gamma,core,v);uint32_t om=MAGIC_RES,ov=VERSION,st=0,dt=2;uint64_t bytes=sizeof(double)*v.size();write_exact(std::cout,&om);write_exact(std::cout,&ov);write_exact(std::cout,&st);write_exact(std::cout,&dt);write_exact(std::cout,&rid);write_exact(std::cout,&bytes);write_exact(std::cout,&kns);write_exact(std::cout,v.data(),v.size());std::cout.flush();
      }else if(cmd==CMD_DD32){
        std::vector<double> p(3*n),x(3*m),v;if(!read_exact(std::cin,p.data(),p.size())||!read_exact(std::cin,x.data(),x.size()))break;
        uint64_t kns=biot_dd32(q,p,n,x,m,gamma,core,v);uint32_t om=MAGIC_RES,ov=VERSION,st=0,dt=3;uint64_t bytes=sizeof(double)*v.size();write_exact(std::cout,&om);write_exact(std::cout,&ov);write_exact(std::cout,&st);write_exact(std::cout,&dt);write_exact(std::cout,&rid);write_exact(std::cout,&bytes);write_exact(std::cout,&kns);write_exact(std::cout,v.data(),v.size());std::cout.flush();
      }else err(rid,103,"unknown command");
    }catch(const std::exception&e){err(rid,200,e.what());}
  }
  return 0;
}catch(const std::exception&e){std::cerr<<"SST_WORKER_FATAL "<<e.what()<<std::endl;return 3;}}
