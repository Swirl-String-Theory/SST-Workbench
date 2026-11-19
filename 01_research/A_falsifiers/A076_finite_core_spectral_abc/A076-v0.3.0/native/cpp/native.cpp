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
// A076 v0.3.0: independent native Ruban filament RHS and full Heun evolution.
// Append before PYBIND11_MODULE and register ruban_velocity/ruban_evolve there.
// Numerical model: periodic-midpoint regularized Biot-Savart + centered-angle
// curvature-binormal; this is not the incompressible 3-D Euler PDE.
#include <vector>
#include <algorithm>
#include <limits>
#include <utility>
static std::vector<double> ruban_rhs_cpp(const std::vector<double>& p,
                                         double gamma,double delta,double lambda){
    const py::ssize_t n=static_cast<py::ssize_t>(p.size()/3);
    const double h=2.0*PI/double(n);
    const double alpha=gamma/(4.0*PI),tilde=lambda-std::log(1.0/delta);
    std::vector<double> v(p.size(),0.0);
#ifdef _OPENMP
#pragma omp parallel for schedule(static) if(n>=96)
#endif
    for(py::ssize_t i=0;i<n;++i){
        const double* x=&p[3*i];
        double vx=0.0,vy=0.0,vz=0.0;
        for(py::ssize_t j=0;j<n;++j){
            const py::ssize_t k=(j+1)%n;
            const double* a=&p[3*j],*b=&p[3*k];
            const double dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2];
            const double rx=x[0]-0.5*(a[0]+b[0]);
            const double ry=x[1]-0.5*(a[1]+b[1]);
            const double rz=x[2]-0.5*(a[2]+b[2]);
            const double D=rx*rx+ry*ry+rz*rz+delta*delta;
            const double w=1.0/(D*std::sqrt(D));
            vx+=(dy*rz-dz*ry)*w;
            vy+=(dz*rx-dx*rz)*w;
            vz+=(dx*ry-dy*rx)*w;
        }
        const double* pm=&p[3*((i+n-1)%n)];
        const double* pp=&p[3*((i+1)%n)];
        double d1[3],d2[3];double speed2=0.0;
        for(int j=0;j<3;++j){
            d1[j]=(pp[j]-pm[j])/(2.0*h);
            d2[j]=(pp[j]-2.0*x[j]+pm[j])/(h*h);
            speed2+=d1[j]*d1[j];
        }
        if(speed2<1e-26){v[3*i]=v[3*i+1]=v[3*i+2]=std::numeric_limits<double>::quiet_NaN();continue;}
        double cc=tilde/(speed2*std::sqrt(speed2));
        v[3*i]=alpha*(vx+cc*(d1[1]*d2[2]-d1[2]*d2[1]));
        v[3*i+1]=alpha*(vy+cc*(d1[2]*d2[0]-d1[0]*d2[2]));
        v[3*i+2]=alpha*(vz+cc*(d1[0]*d2[1]-d1[1]*d2[0]));
    }
    return v;
}
static std::vector<double> ruban_check_input(py::array_t<double,py::array::c_style|py::array::forcecast> x,
                                              double gamma,double delta,double lambda){
    auto b=x.request();
    if(b.ndim!=2 || b.shape[1]!=3 || b.shape[0]<32 || b.shape[0]>4096)
        throw std::runtime_error("Ruban vertices require N between 32 and 4096, Nx3");
    if(!std::isfinite(gamma)||!std::isfinite(delta)||!std::isfinite(lambda)||delta<=0)
        throw std::runtime_error("Invalid Ruban coefficients");
    const double *data=static_cast<const double*>(b.ptr);
    std::vector<double> p(data,data+3*b.shape[0]);
    for(double t:p)if(!std::isfinite(t))throw std::runtime_error("nonfinite input");
    return p;
}
static py::array_t<double> ruban_wrap(std::vector<double>&& x){
    const py::ssize_t n=static_cast<py::ssize_t>(x.size()/3);
    py::array_t<double> o({n,py::ssize_t(3)});
    std::copy(x.begin(),x.end(),static_cast<double*>(o.request().ptr));
    return o;
}
py::array_t<double> ruban_velocity_native(py::array_t<double,py::array::c_style|py::array::forcecast> x,
                                          double gamma,double delta,double lambda){
    auto p=ruban_check_input(x,gamma,delta,lambda);
    {py::gil_scoped_release release;p=ruban_rhs_cpp(p,gamma,delta,lambda);}
    for(double t:p)if(!std::isfinite(t))throw std::runtime_error("nonfinite Ruban velocity");
    return ruban_wrap(std::move(p));
}
py::array_t<double> ruban_evolve_native(py::array_t<double,py::array::c_style|py::array::forcecast> x,
                                        double gamma,double delta,double lambda,double t_final,double dt){
    auto p=ruban_check_input(x,gamma,delta,lambda);
    if(!(std::isfinite(t_final)&&std::isfinite(dt)&&dt>0&&t_final>0))throw std::runtime_error("bad time values");
    const long long steps=std::llround(t_final/dt);
    if(steps<1||steps>100000||std::abs(steps*dt-t_final)>1e-12)throw std::runtime_error("fixed-final-time violated");
    {
        py::gil_scoped_release release;
        for(long long i=0;i<steps;++i){
            auto f=ruban_rhs_cpp(p,gamma,delta,lambda);
            std::vector<double> pred(p.size());
            for(size_t k=0;k<p.size();++k) pred[k]=p[k]+dt*f[k];
            auto fp=ruban_rhs_cpp(pred,gamma,delta,lambda);
            for(size_t k=0;k<p.size();++k) p[k]+=.5*dt*(f[k]+fp[k]);
        }
    }
    for(double t:p)if(!std::isfinite(t))throw std::runtime_error("nonfinite Ruban trajectory");
    return ruban_wrap(std::move(p));
}

PYBIND11_MODULE(_sst_native,m){m.doc()="Instance-local C++17/OpenMP reference kernel; extend per falsifier";m.def("biot_savart",&biot_savart,py::arg("points"),py::arg("queries"),py::arg("gamma")=1.0,py::arg("core")=.04);m.def("backend_info",&backend_info);m.def("ruban_velocity",&ruban_velocity_native,py::arg("points"),py::arg("gamma"),py::arg("delta"),py::arg("lambda"));m.def("ruban_evolve",&ruban_evolve_native,py::arg("points"),py::arg("gamma"),py::arg("delta"),py::arg("lambda"),py::arg("t_final"),py::arg("dt"));}
