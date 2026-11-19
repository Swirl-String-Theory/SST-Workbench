// A080 native C++17 double-precision 3D periodic Galerkin-Euler solver.
// Standalone radix-2 FFT (no external FFTW/runtime/atlas dependency).
// Scientific execution is performed entirely in native code. Python is a thin
// pybind11 configuration/evidence/reporting transport, not the Euler integrator.
// No artificial viscosity, forcing or time-evolution core regularizer.
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstddef>
#include <iostream>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef _OPENMP
#include <omp.h>
#endif
namespace a080 {
namespace py = pybind11;
using C = std::complex<double>;
constexpr double pi=3.141592653589793238462643383279502884;
using V=std::array<double,3>;
inline V add(V a,V b){return {a[0]+b[0],a[1]+b[1],a[2]+b[2]};}
inline V sub(V a,V b){return {a[0]-b[0],a[1]-b[1],a[2]-b[2]};}
inline V mul(V a,double b){return {a[0]*b,a[1]*b,a[2]*b};}
inline double dot(V a,V b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
inline double norm(V a){return std::sqrt(dot(a,a));}
inline V cross(V a,V b){return {a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]};}
inline V torus(double t,int p,int q,double b){double r=1+b*std::sin(q*t);return {r*std::cos(p*t),r*std::sin(p*t),b*std::cos(q*t)};}
inline V tangent(double t,int p,int q,double b){double r=1+b*std::sin(q*t),rp=b*q*std::cos(q*t);V x={rp*std::cos(p*t)-p*r*std::sin(p*t),rp*std::sin(p*t)+p*r*std::cos(p*t),-b*q*std::sin(q*t)};return mul(x,1/norm(x));}
struct Point { V xyz,t; };
struct Node {int item=-1, left=-1,right=-1,axis=0;};
struct Tree {
  std::vector<Point> pts;std::vector<Node> nodes;int root=-1;
  explicit Tree(std::vector<Point> points):pts(std::move(points)){
    std::vector<int> ix(pts.size());std::iota(ix.begin(),ix.end(),0);root=make(ix,0,(int)ix.size(),0);
  }
  int make(std::vector<int>&ix,int a,int b,int depth){
    if(a>=b)return -1;
    int axis=depth%3,m=(a+b)/2;
    std::nth_element(ix.begin()+a,ix.begin()+m,ix.begin()+b,[&](int i,int j){return pts[i].xyz[axis]<pts[j].xyz[axis];});
    int here=(int)nodes.size();nodes.push_back(Node{ix[m],-1,-1,axis});
    int left=make(ix,a,m,depth+1),right=make(ix,m+1,b,depth+1);
    nodes[here].left=left;nodes[here].right=right;return here;
  }
  void walk(int nd,V x,int&best,double&d2) const {
    if(nd<0)return;const Node&nn=nodes[nd];V delta=sub(x,pts[nn.item].xyz);double dist=dot(delta,delta);
    if(dist<d2){best=nn.item;d2=dist;}
    double side=x[nn.axis]-pts[nn.item].xyz[nn.axis];int a=side<0?nn.left:nn.right,b=side<0?nn.right:nn.left;
    walk(a,x,best,d2);if(side*side<d2)walk(b,x,best,d2);
  }
  int nearest(V x) const {int best=-1;double dist=std::numeric_limits<double>::infinity();walk(root,x,best,dist);return best;}
};
inline std::pair<std::vector<Point>,double> centerline(int p,int q,double b,int samples){
  const int m=std::max(4096,samples*8);
  std::vector<double> lens(m+1,0.0);
  V prev=torus(0,p,q,b);
  for(int j=1;j<=m;j++){V next=torus(2*pi*j/m,p,q,b);lens[j]=lens[j-1]+norm(sub(next,prev));prev=next;}
  std::vector<Point> pts(samples);
  for(int j=0;j<samples;j++){
    double target=lens.back()*j/samples;
    auto it=std::lower_bound(lens.begin(),lens.end(),target);int k=(int)(it-lens.begin());if(k<=0)k=1;
    double frac=(target-lens[k-1])/std::max(lens[k]-lens[k-1],1e-30);
    double t=2*pi*((k-1)+frac)/m;
    pts[j]={torus(t,p,q,b),tangent(t,p,q,b)};
  }
  double len=0;for(int j=0;j<samples;j++)len+=norm(sub(pts[(j+1)%samples].xyz,pts[j].xyz));
  return {pts,len};
}
inline void fft1(C* x,int n,bool inverse){
  for(int i=1,j=0;i<n;i++){
    int bit=n>>1;for(;j&bit;bit>>=1)j^=bit;j^=bit;
    if(i<j)std::swap(x[i],x[j]);
  }
  for(int len=2;len<=n;len<<=1){
    double a=(inverse?2.0:-2.0)*pi/len;C wlen(std::cos(a),std::sin(a));
    for(int i=0;i<n;i+=len){C w(1,0);for(int j=0;j<len/2;j++){
      C u=x[i+j],v=x[i+j+len/2]*w;x[i+j]=u+v;x[i+j+len/2]=u-v;w*=wlen;
    }}
  }
  if(inverse)for(int i=0;i<n;i++)x[i]/=n;
}
struct Solver {
  int N;std::size_t Q;double box,dx;std::vector<double> kx,ky,kz,invk2;std::vector<char> mask;
  explicit Solver(int n,double b):N(n),Q((std::size_t)n*n*n),box(b),dx(b/n),kx(Q),ky(Q),kz(Q),invk2(Q),mask(Q){
    if(n<8||(n&(n-1)))throw std::runtime_error("Native radix-2 FFT requires N to be power of 2 >= 8; choose N=32,64,128,256...");
    if(!std::isfinite(b)||b<=0)throw std::runtime_error("Invalid box");
    for(int i=0;i<n;i++)for(int j=0;j<n;j++)for(int h=0;h<n;h++){
      std::size_t s=((std::size_t)i*n+j)*n+h;
      int x=(i<=n/2)?i:i-n,y=(j<=n/2)?j:j-n,z=(h<=n/2)?h:h-n;
      kx[s]=x*2*pi/box;ky[s]=y*2*pi/box;kz[s]=z*2*pi/box;
      double k2=kx[s]*kx[s]+ky[s]*ky[s]+kz[s]*kz[s];invk2[s]=k2?1/k2:0;
      mask[s]=(std::abs(x)<n/3.0&&std::abs(y)<n/3.0&&std::abs(z)<n/3.0)?1:0;
    }
  }
  // The three axis transforms operate on scalar contiguous Q-length component blocks.
  void fft3(C* a,bool inverse) const {
    const int n=N;
#ifdef _OPENMP
#pragma omp parallel if(Q>=32768)
#endif
    {
      std::vector<C> line(n);
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
      for(int i=0;i<n;i++)for(int j=0;j<n;j++)fft1(a+((std::size_t)i*n+j)*n,n,inverse);
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
      for(int i=0;i<n;i++)for(int h=0;h<n;h++){
        for(int j=0;j<n;j++)line[j]=a[((std::size_t)i*n+j)*n+h];
        fft1(line.data(),n,inverse);
        for(int j=0;j<n;j++)a[((std::size_t)i*n+j)*n+h]=line[j];
      }
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
      for(int j=0;j<n;j++)for(int h=0;h<n;h++){
        for(int i=0;i<n;i++)line[i]=a[((std::size_t)i*n+j)*n+h];
        fft1(line.data(),n,inverse);
        for(int i=0;i<n;i++)a[((std::size_t)i*n+j)*n+h]=line[i];
      }
    }
  }
  void fftvec(std::vector<C>&v,bool inv)const {for(int c=0;c<3;c++)fft3(v.data()+c*Q,inv);}
  void project(std::vector<C>&v)const{
    const std::size_t q=Q;
#ifdef _OPENMP
#pragma omp parallel for if(Q>=32768)
#endif
    for(std::ptrdiff_t s=0;s<(std::ptrdiff_t)q;s++){
      if(!mask[s]){v[s]=v[q+s]=v[2*q+s]=0;continue;}
      C longi=(kx[s]*v[s]+ky[s]*v[q+s]+kz[s]*v[2*q+s])*invk2[s];
      v[s]-=kx[s]*longi;v[q+s]-=ky[s]*longi;v[2*q+s]-=kz[s]*longi;
    }
  }
  std::vector<C> velocity_from_omega(std::vector<C> w)const{
    fftvec(w,false);project(w);const C I(0,1);const auto q=Q;
#ifdef _OPENMP
#pragma omp parallel for if(Q>=32768)
#endif
    for(std::ptrdiff_t s=0;s<(std::ptrdiff_t)q;s++){
      C x=w[s],y=w[q+s],z=w[2*q+s];double a=invk2[s];
      w[s]=I*(ky[s]*z-kz[s]*y)*a;
      w[q+s]=I*(kz[s]*x-kx[s]*z)*a;
      w[2*q+s]=I*(kx[s]*y-ky[s]*x)*a;
    }
    project(w);return w;
  }
  std::vector<C> rhs(const std::vector<C>&input)const{
    std::vector<C> v=input;project(v);
    std::vector<C> w(3*Q);const C I(0,1);const auto q=Q;
#ifdef _OPENMP
#pragma omp parallel for if(Q>=32768)
#endif
    for(std::ptrdiff_t s=0;s<(std::ptrdiff_t)q;s++){
      w[s]=I*(ky[s]*v[2*q+s]-kz[s]*v[q+s]);
      w[q+s]=I*(kz[s]*v[s]-kx[s]*v[2*q+s]);
      w[2*q+s]=I*(kx[s]*v[q+s]-ky[s]*v[s]);
    }
    fftvec(v,true);fftvec(w,true);
#ifdef _OPENMP
#pragma omp parallel for if(Q>=32768)
#endif
    for(std::ptrdiff_t s=0;s<(std::ptrdiff_t)q;s++){
      double x=v[s].real(),y=v[q+s].real(),z=v[2*q+s].real();
      double a=w[s].real(),b=w[q+s].real(),c=w[2*q+s].real();
      w[s]=C(y*c-z*b,0);w[q+s]=C(z*a-x*c,0);w[2*q+s]=C(x*b-y*a,0);
    }
    fftvec(w,false);project(w);return w;
  }
  void step(std::vector<C>&v,double dt)const{
    const auto k1=rhs(v);
    std::vector<C> tmp(v.size());for(std::size_t i=0;i<v.size();i++)tmp[i]=v[i]+dt*.5*k1[i];
    const auto k2=rhs(tmp);
    for(std::size_t i=0;i<v.size();i++)tmp[i]=v[i]+dt*.5*k2[i];
    const auto k3=rhs(tmp);
    for(std::size_t i=0;i<v.size();i++)tmp[i]=v[i]+dt*k3[i];
    const auto k4=rhs(tmp);
    for(std::size_t i=0;i<v.size();i++)v[i]+=dt/6.0*(k1[i]+2.0*k2[i]+2.0*k3[i]+k4[i]);
    project(v);
  }
  // By Parseval, root-mean-square physical separation (all three velocity components).
  double dist(const std::vector<C>&u,const std::vector<C>&v)const{
    double a=0;for(std::size_t i=0;i<u.size();i++)a+=std::norm(u[i]-v[i]);
    return std::sqrt(a)/Q;
  }
  struct State {double E,H,u_max,div;};
  State stats(const std::vector<C>&v,bool compute_max=false)const{
    double en=0,he=0,div2=0;const auto q=Q;const C I(0,1);
    for(std::size_t s=0;s<q;s++){
      C ux=v[s],uy=v[q+s],uz=v[2*q+s];
      en+=std::norm(ux)+std::norm(uy)+std::norm(uz);
      C wx=I*(ky[s]*uz-kz[s]*uy),wy=I*(kz[s]*ux-kx[s]*uz),wz=I*(kx[s]*uy-ky[s]*ux);
      he+=std::real(std::conj(ux)*wx+std::conj(uy)*wy+std::conj(uz)*wz);
      div2+=std::norm(I*(kx[s]*ux+ky[s]*uy+kz[s]*uz));
    }
    double mx=0;
    if(compute_max){std::vector<C> a=v;fftvec(a,true);
      for(std::size_t s=0;s<q;s++)mx=std::max(mx,std::sqrt(std::norm(a[s])+std::norm(a[q+s])+std::norm(a[2*q+s])));
    }
    double scale=std::pow(box,3)/((double)q*q);
    return {0.5*scale*en,scale*he,mx,std::sqrt(div2)/q};
  }
  struct Sample {std::vector<double> ts,ds;State first,last;int steps=0;};
  Sample run_case(std::vector<C> base,const std::vector<C>&kick,double t_end,double dt_max,double cfl,int cap,int n)const{
    std::vector<C> pert(base);for(std::size_t i=0;i<base.size();i++)pert[i]+=kick[i];
    State first=stats(base);double t=0;
    Sample sample;sample.first=first;
    bool done=false;
    for(int step=0;step<=cap;step++){
      sample.ts.push_back(t);sample.ds.push_back(dist(base,pert));
      if(t>=t_end-1e-13){done=true;break;}
      State ref=stats(base,true),per=stats(pert,true);
      double umax=std::max(ref.u_max,per.u_max);
      double dt=std::min({dt_max,cfl*dx/std::max(umax,1e-10),t_end-t});
      // A080-GROWTH-FIT-3: hit six actually integrated physical observation times.
      // The primary fit never uses interpolated or merely relabelled states.
      constexpr std::array<double,6> fractions={0.30,0.40,0.50,0.60,0.70,0.80};
      for(double f:fractions){const double target=f*t_end;
        if(target>t+1e-11*t_end){dt=std::min(dt,target-t);break;}}
      if(!std::isfinite(dt)||dt<1e-12)throw std::runtime_error("Euler timestep underflow");
      this->step(base,dt);this->step(pert,dt);t+=dt;
      for(double f:fractions){const double target=f*t_end;
        if(std::abs(t-target)<=2e-13*std::max(t_end,1.)){t=target;break;}}
      sample.steps++;
      if((step+1)%10==0){std::cout<<"[A080][CPP] n="<<n<<" step="<<(step+1)<<" t="<<t<<"/"<<t_end<<std::endl;}
      if(!std::isfinite(base[0].real())||!std::isfinite(pert[0].real()))throw std::runtime_error("Nonfinite Fourier state");
    }
    if(!done)throw std::runtime_error("steps_cap exceeded");
    sample.last=stats(base);return sample;
  }
};
inline py::dict case_dict(int n,const Solver::Sample&sample){
  py::dict d;d["n"]=n;d["t_end"]=sample.ts.back();d["steps"]=sample.steps;
  d["times"]=sample.ts;d["distance"]=sample.ds;
  d["separation_initial"]=sample.ds.front();d["separation_final"]=sample.ds.back();
  d["separation_factor"]=sample.ds.back()/sample.ds.front();
  d["time_step_mean"]=sample.ts.back()/std::max(1,sample.steps);
  d["energy_drift_relative"]=(sample.last.E-sample.first.E)/std::max(sample.first.E,1e-30);
  d["helicity_drift_relative"]=(sample.last.H-sample.first.H)/std::max(std::abs(sample.first.H),1e-10);
  py::dict init,fin;
  init["kinetic_energy"]=sample.first.E;init["helicity"]=sample.first.H;init["divergence_l2"]=sample.first.div;
  fin["kinetic_energy"]=sample.last.E;fin["helicity"]=sample.last.H;fin["divergence_l2"]=sample.last.div;
  d["invariants_initial"]=init;d["invariants_final"]=fin;
  return d;
}
inline py::dict simulate(py::dict cfg,py::object case_callback=py::none()){
  auto geti=[&](const char*k){return py::cast<int>(cfg[py::str(k)]);};
  auto getd=[&](const char*k){return py::cast<double>(cfg[py::str(k)]);};
  int N=geti("N"),p=geti("p"),q=geti("q"),samples=geti("samples"),cap=geti("steps_cap");
  double box=getd("box"),core=getd("core"),b=getd("b"),eps=getd("epsilon"),tend=getd("t_end"),dtmax=getd("dt_max"),cfl=getd("cfl");
  std::vector<int> twists=cfg["n_values"].cast<std::vector<int>>();
  std::string pertmode=cfg.contains("perturbation_mode")?py::cast<std::string>(cfg["perturbation_mode"]):"k1";
  if(pertmode!="k1"&&pertmode!="k2")throw std::runtime_error("Unsupported perturbation_mode");
  if(std::gcd(p,q)!=1||p<1||q<1||!(0<b&&b<1)||core<=0||eps<=0||tend<=0||dtmax<=0||cfl<=0||samples<24||twists.empty())throw std::runtime_error("Invalid A080 simulation configuration");
  if(std::find(twists.begin(),twists.end(),0)==twists.end())throw std::runtime_error("n=0 reference required");
  Solver s(N,box);auto [points,L]=centerline(p,q,b,samples);Tree tree(points);
  std::vector<C> w0(3*s.Q),w1(3*s.Q),kick(3*s.Q);
  double spacing=std::numeric_limits<double>::infinity();
  for(int i=0;i<samples;i++)spacing=std::min(spacing,norm(sub(points[(i+1)%samples].xyz,points[i].xyz)));
  double gap=std::numeric_limits<double>::infinity();
  for(int i=0;i<samples;i++)for(int j=i+1;j<samples;j++){
    int d=std::min(j-i,samples-(j-i));
    if(d>std::max(2,samples/25))gap=std::min(gap,norm(sub(points[i].xyz,points[j].xyz)));
  }
  const double fac=2*pi/L;
#ifdef _OPENMP
#pragma omp parallel for if(s.Q>=32768)
#endif
  for(std::ptrdiff_t idx=0;idx<(std::ptrdiff_t)s.Q;idx++){
    int k=(int)(idx%N),j=(int)((idx/N)%N),i=(int)(idx/(N*N));
    V x={(i-N/2)*s.dx,(j-N/2)*s.dx,(k-N/2)*s.dx};
    auto&pt=points[tree.nearest(x)];
    V d=sub(x,pt.xyz);d=sub(d,mul(pt.t,dot(d,pt.t)));
    double r=norm(d),amp=std::exp(-(r/core)*(r/core))/(pi*core*core);
    V e2=r>1e-14?cross(pt.t,mul(d,1/r)):V{0,0,0};
    for(int c=0;c<3;c++){
      w0[(std::size_t)c*s.Q+idx]=C(amp*pt.t[c],0);
      w1[(std::size_t)c*s.Q+idx]=C(amp*r*fac*e2[c],0);
    }
    if(pertmode=="k1"){
      kick[s.Q+idx]=C(std::sin(2*pi*x[0]/box),0);
      kick[2*s.Q+idx]=C(std::cos(2*pi*x[1]/box),0);
    }else{
      kick[idx]=C(std::sin(4*pi*x[1]/box),0);
      kick[2*s.Q+idx]=C(std::cos(4*pi*x[0]/box),0);
    }
  }
  auto u0=s.velocity_from_omega(std::move(w0));auto u1=s.velocity_from_omega(std::move(w1));
  s.fftvec(kick,false);s.project(kick);
  // Match original physical-grid normalization of the common perturbation.
  double en=0;for(const auto &v:kick)en+=std::norm(v);
  double kn=std::sqrt(en)/s.Q;if(kn<1e-20)throw std::runtime_error("Invalid zero perturbation norm");
  for(auto &v:kick)v*=eps/kn;
  struct Result{int n;Solver::Sample sample;};std::vector<Result> all;
  {
    py::gil_scoped_release release;
    std::cout<<"[A080][CPP] native Euler N="<<N<<" n_cases="<<twists.size()<<" t_end="<<tend<<std::endl;
    for(int n:twists){std::vector<C> base=u0;for(std::size_t j=0;j<base.size();j++)base[j]+=double(n)*u1[j];
      s.project(base);
      std::cout<<"[A080][CPP] START n="<<n<<std::endl;
      auto sample=s.run_case(std::move(base),kick,tend,dtmax,cfl,cap,n);
      std::cout<<"[A080][CPP] DONE n="<<n<<" steps="<<sample.steps<<std::endl;
      if(!case_callback.is_none()){
        py::gil_scoped_acquire gil;
        case_callback(case_dict(n,sample));
      }
      all.push_back({n,std::move(sample)});
    }
  }
  py::list results;
  for(auto &r:all)results.append(case_dict(r.n,r.sample));
  py::dict geom;
  geom["centerline_length"]=L;geom["tube_core"]=core;geom["core_cells"]=core/s.dx;
  geom["min_nonlocal_centerline_gap"]=gap;geom["nominal_core_overlap"]=(2*core>=gap);
  geom["min_centerline_spacing"]=spacing;
  geom["source_type"]="native_cpp_analytic_nearest_centerline_gaussian_projected_RESEARCH_ONLY";
  geom["projection"]="orthogonal_fourier_divergence_free_2_3_dealias";
  py::dict out;out["results"]=results;out["geometry"]=geom;out["backend"]="native-cpp17-fp64-radix2-fft";
  out["scientific_status"]="UNRESOLVED_DIAGNOSTIC_ONLY";
  return out;
}
} // namespace a080

#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <cmath>
#include <stdexcept>
#include <string>
#ifdef _OPENMP
#include <omp.h>
#endif
namespace py = pybind11;
namespace { constexpr double PI=3.141592653589793238462643383279502884;
std::string backend_name(){
#ifdef _OPENMP
return "openmp";
#else
return "serial";
#endif
}
}
py::array_t<double> biot_savart(py::array_t<double,py::array::c_style|py::array::forcecast> points,py::array_t<double,py::array::c_style|py::array::forcecast> queries,double gamma,double core){
    if(!(std::isfinite(gamma)&&std::isfinite(core))||core<=0.0) throw std::runtime_error("gamma/core invalid; core must be >0");
    auto bp=points.request(), bq=queries.request();
    if(bp.ndim!=2||bp.shape[1]!=3||bq.ndim!=2||bq.shape[1]!=3) throw std::runtime_error("points/queries must be Nx3");
    const py::ssize_t n=bp.shape[0],m=bq.shape[0]; if(n<3) throw std::runtime_error("need >=3 closed filament points");
    const double* p=static_cast<const double*>(bp.ptr); const double* q=static_cast<const double*>(bq.ptr);
    py::array_t<double> out({m,py::ssize_t(3)}); auto bo=out.request(); double* v=static_cast<double*>(bo.ptr);
    const double scale=gamma/(4.0*PI),a2=core*core;
    { py::gil_scoped_release rel;
#ifdef _OPENMP
#pragma omp parallel for schedule(static) if(m>64)
#endif
      for(long long j=0;j<m;++j){ double vx=0,vy=0,vz=0; const double* x=q+3*j;
        for(py::ssize_t s=0;s<n;++s){ py::ssize_t t=(s+1)%n; const double* a=p+3*s; const double* b=p+3*t;
          double dlx=b[0]-a[0],dly=b[1]-a[1],dlz=b[2]-a[2]; double mx=.5*(a[0]+b[0]),my=.5*(a[1]+b[1]),mz=.5*(a[2]+b[2]);
          double rx=x[0]-mx,ry=x[1]-my,rz=x[2]-mz,D=rx*rx+ry*ry+rz*rz+a2,inv3=1.0/(D*std::sqrt(D));
          vx+=scale*(dly*rz-dlz*ry)*inv3; vy+=scale*(dlz*rx-dlx*rz)*inv3; vz+=scale*(dlx*ry-dly*rx)*inv3; }
        v[3*j]=vx;v[3*j+1]=vy;v[3*j+2]=vz; }
    }
    return out;
}
py::dict backend_info(){py::dict d;d["backend"]=backend_name();d["precision"]="float64";
#ifdef _OPENMP
d["openmp_compiled"]=true;d["openmp_max_threads"]=omp_get_max_threads();
#else
d["openmp_compiled"]=false;d["openmp_max_threads"]=1;
#endif
return d;}
PYBIND11_MODULE(_sst_native,m){m.doc()="Instance-local C++17/OpenMP reference kernel; extend per falsifier";m.def("biot_savart",&biot_savart,py::arg("points"),py::arg("queries"),py::arg("gamma")=1.0,py::arg("core")=.04);m.def("backend_info",&backend_info);m.def("euler_twist_simulate",&a080::simulate,py::arg("config"),py::arg("case_callback")=py::none());}
