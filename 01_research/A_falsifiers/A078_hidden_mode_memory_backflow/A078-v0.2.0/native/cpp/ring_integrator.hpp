#pragma once
// A078 v0.2.0: independent C++17 finite-core coaxial-ring integrator.
// Mathematical class: reduced axisymmetric ring approximation, NOT full Euler.
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <vector>
#include <algorithm>
namespace a078_ring {
constexpr double pi=3.141592653589793238462643383279502884;
inline std::vector<double> deriv(const std::vector<double>& rz, const std::vector<double>& gamma,
                                int seg, double core) {
    const std::size_t k=gamma.size();
    if (rz.size()!=2*k || seg<12 || !(core>0)) throw std::invalid_argument("invalid ring shape, segments or core");
    std::vector<double> v(2*k,0.0);
    for (std::size_t i=0; i<k; ++i) {
      if (!(rz[2*i]>0)) throw std::invalid_argument("nonpositive radius");
      double vr=0.,vz=0.;
      for (std::size_t j=0; j<k; ++j) {
        double R=rz[2*j], zj=rz[2*j+1], dtheta=2*pi/seg;
        for(int s=0;s<seg;++s){
          double t0=s*dtheta,t1=(s+1)*dtheta;
          double x0=R*std::cos(t0), y0=R*std::sin(t0);
          double x1=R*std::cos(t1), y1=R*std::sin(t1);
          double dlx=x1-x0,dly=y1-y0;
          double dx=rz[2*i]-.5*(x0+x1),dy=-.5*(y0+y1),dz=rz[2*i+1]-zj;
          double D=dx*dx+dy*dy+dz*dz+core*core;
          double c=(gamma[j]/(4*pi))/(D*std::sqrt(D));
          vr += c*(dly*dz);
          vz += c*(dlx*dy-dly*dx);
        }
      }
      v[2*i]=vr;v[2*i+1]=vz;
    }
    return v;
}
inline std::vector<double> step(const std::vector<double>& s,const std::vector<double>& g,
                                double dt,int seg,double core){
    auto k1=deriv(s,g,seg,core);
    auto shifted=[&](const std::vector<double>& k,double a){
      auto x=s; for(std::size_t i=0;i<x.size();++i)x[i]+=a*k[i];return x;};
    auto k2=deriv(shifted(k1,dt/2),g,seg,core);
    auto k3=deriv(shifted(k2,dt/2),g,seg,core);
    auto k4=deriv(shifted(k3,dt),g,seg,core);
    auto o=s;for(std::size_t i=0;i<o.size();++i)o[i]+=dt/6*(k1[i]+2*k2[i]+2*k3[i]+k4[i]);
    return o;
}
inline std::vector<double> evolve(const std::vector<double>& x,const std::vector<double>& g,
                                  double T,double dt,int seg,double core){
    if(!(std::isfinite(T)&&std::isfinite(dt)&&dt>0)) throw std::invalid_argument("invalid T, dt");
    int n=static_cast<int>(std::round(std::abs(T)/dt));
    if(n<1 || std::abs(n*dt-std::abs(T))>1e-12) throw std::invalid_argument("noninteger timestep count");
    auto s=x;double step_dt=T/n;
    for(int k=0;k<n;++k)s=step(s,g,step_dt,seg,core);
    return s;
}
}
