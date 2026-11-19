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

py::array_t<double> magnet_field(py::array_t<double,py::array::c_style|py::array::forcecast> source,
                                 py::array_t<double,py::array::c_style|py::array::forcecast> queries,double scale){
  auto bs=source.request(),bq=queries.request();
  if(bs.ndim!=2||bs.shape[1]!=4||bq.ndim!=2||bq.shape[1]!=3||!std::isfinite(scale))
    throw std::runtime_error("magnetic surface sources must be Nx4, queries Mx3, and scale finite");
  const py::ssize_t n=bs.shape[0],m=bq.shape[0];
  if(n<3||m<1)throw std::runtime_error("empty scientific field kernel");
  const double* p=static_cast<const double*>(bs.ptr);
  const double* q=static_cast<const double*>(bq.ptr);
  py::array_t<double> result({m,py::ssize_t(3)});
  double* out=static_cast<double*>(result.request().ptr);
  {py::gil_scoped_release rel;
#ifdef _OPENMP
#pragma omp parallel for schedule(static) if(m>16)
#endif
  for(long long j=0;j<m;++j){
    double b0=0,b1=0,b2=0;
    for(py::ssize_t i=0;i<n;++i){
      double dx=q[3*j]-p[4*i],dy=q[3*j+1]-p[4*i+1],dz=q[3*j+2]-p[4*i+2];
      double rr=dx*dx+dy*dy+dz*dz;
      if(!(rr>0))continue;
      double f=scale*p[4*i+3]/(rr*std::sqrt(rr));
      b0+=dx*f;b1+=dy*f;b2+=dz*f;
    }
    out[3*j]=b0;out[3*j+1]=b1;out[3*j+2]=b2;
  }}
  return result;
}


// A083-v0.2.0 independently evaluated explicit finite-volume heat + 6DOF
// linearized rigid-body control. All transport coefficients and magnetic energy
// sensitivities come from the same preregistered synthetic geometry input.
py::array_t<double> photothermal_dynamics(
    py::array_t<double,py::array::c_style|py::array::forcecast> heat,
    py::array_t<double,py::array::c_style|py::array::forcecast> sensitivity,
    py::array_t<double,py::array::c_style|py::array::forcecast> stiffness,
    py::array_t<double,py::array::c_style|py::array::forcecast> inertia,
    py::array_t<double,py::array::c_style|py::array::forcecast> damping,
    py::array_t<double,py::array::c_style|py::array::forcecast> residual,
    int n,double dt,int steps,int on_step,int off_step,double alpha,double loss,double dx,double dy,
    py::array_t<int,py::array::c_style|py::array::forcecast> checkpoints){
  auto H=heat.request(), S=sensitivity.request(), K=stiffness.request();
  auto I=inertia.request(),D=damping.request(),R=residual.request(),C=checkpoints.request();
  if(n<3||n>40||steps<1||H.ndim!=1||H.shape[0]!=n*n||S.ndim!=2||S.shape[0]!=n*n||S.shape[1]!=6||
     K.ndim!=2||K.shape[0]!=6||K.shape[1]!=6||I.ndim!=1||I.shape[0]!=6||
     D.ndim!=1||D.shape[0]!=6||R.ndim!=1||R.shape[0]!=6||C.ndim!=1)
    throw std::runtime_error("invalid photothermal dimensions");
  if(!(dt>0&&dx>0&&dy>0&&alpha>=0&&loss>=0&&dt*(2*alpha/(dx*dx)+2*alpha/(dy*dy)+loss)<=1.0))
    throw std::runtime_error("invalid/stability-violating heat parameters");
  const double *h=(double*)H.ptr,*sens=(double*)S.ptr,*k=(double*)K.ptr,*mass=(double*)I.ptr;
  const double *dampingv=(double*)D.ptr,*force0=(double*)R.ptr;
  const int *cp=(int*)C.ptr;int m=(int)C.shape[0];
  for(int j=0;j<6;j++) if(!(mass[j]>0))throw std::runtime_error("inertia must be positive");
  py::array_t<double> out(std::vector<py::ssize_t>{m,py::ssize_t(n*n+12)});
  double*dest=(double*)out.request().ptr;
  std::vector<double> t(n*n,0.),next(n*n,0.);double q[6]={},v[6]={};int ci=0;
  for(int step=0;step<steps;step++){
    bool active=step>=on_step&&step<off_step;
    for(int x=0;x<n;x++)for(int y=0;y<n;y++){
      int ix=x*n+y;double t0=t[ix],lap=0.;
      if(x)lap+=(t[(x-1)*n+y]-t0)/(dx*dx);
      if(x+1<n)lap+=(t[(x+1)*n+y]-t0)/(dx*dx);
      if(y)lap+=(t[x*n+y-1]-t0)/(dy*dy);
      if(y+1<n)lap+=(t[x*n+y+1]-t0)/(dy*dy);
      next[ix]=t0+dt*(alpha*lap-loss*t0+(active?h[ix]:0.));
    }
    t.swap(next);
    double ft[6]={};
    for(int ix=0;ix<n*n;ix++)for(int j=0;j<6;j++)ft[j]+=sens[ix*6+j]*t[ix];
    for(int j=0;j<6;j++){
      double coupled=0.;for(int a=0;a<6;a++)coupled+=k[j*6+a]*q[a];
      double force=ft[j]+force0[j]-coupled-dampingv[j]*v[j];
      v[j]+=dt*force/mass[j];
    }
    for(int j=0;j<6;j++)q[j]+=dt*v[j];
    if(ci<m&&cp[ci]==step+1){
      int row=ci*(n*n+12);for(int a=0;a<n*n;a++)dest[row+a]=t[a];
      for(int j=0;j<6;j++){dest[row+n*n+j]=q[j];dest[row+n*n+6+j]=ft[j];}
      ++ci;
    }
  }
  if(ci!=m)throw std::runtime_error("missing photothermal checkpoints");
  return out;
}

PYBIND11_MODULE(_sst_native,m){m.doc()="Instance-local C++17/OpenMP reference kernel; extend per falsifier";m.def("biot_savart",&biot_savart,py::arg("points"),py::arg("queries"),py::arg("gamma")=1.0,py::arg("core")=.04);m.def("backend_info",&backend_info);m.def("magnet_field",&magnet_field,py::arg("sources"),py::arg("queries"),py::arg("scale"));m.def("photothermal_dynamics",&photothermal_dynamics);}
