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

PYBIND11_MODULE(_sst_native,m){m.doc()="Instance-local C++17/OpenMP reference kernel; extend per falsifier";m.def("biot_savart",&biot_savart,py::arg("points"),py::arg("queries"),py::arg("gamma")=1.0,py::arg("core")=.04);m.def("backend_info",&backend_info);m.def("magnet_field",&magnet_field,py::arg("sources"),py::arg("queries"),py::arg("scale"));}
