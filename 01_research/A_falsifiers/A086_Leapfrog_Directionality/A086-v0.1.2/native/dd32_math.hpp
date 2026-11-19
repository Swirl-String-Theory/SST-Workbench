// Shared, explicit DD32 arithmetic for A080 native SYCL; also CPU-testable.
#pragma once
#include <cmath>
#ifdef A080_CPU_ARITH_TEST
#define A080_FMA std::fma
#else
#include <sycl/sycl.hpp>
#define A080_FMA sycl::fma
#endif
struct DS{float h,l;};
struct DC{DS r,i;};
inline DS fds(float a){return {a,0.f};}
inline DS hds(double x){float h=static_cast<float>(x);return {h,static_cast<float>(x-static_cast<double>(h))};}
inline DS dneg(DS a){return {-a.h,-a.l};}
inline DS dsum(DS a,DS b){float s=a.h+b.h, bb=s-a.h;float e=(a.h-(s-bb))+(b.h-bb);float lo=e+(a.l+b.l);float hi=s+lo;return {hi,lo-(hi-s)};}
inline DS dsub(DS a,DS b){return dsum(a,dneg(b));}
inline DS dmul(DS a,DS b){float p=a.h*b.h;float e=A080_FMA(a.h,b.h,-p);e+=(a.h*b.l+a.l*b.h);e+=a.l*b.l;float s=p+e;return {s,e-(s-p)};}
inline double hval(DS a){return static_cast<double>(a.h)+static_cast<double>(a.l);}
inline DC zadd(DC a,DC b){return {dsum(a.r,b.r),dsum(a.i,b.i)};}
inline DC zsub(DC a,DC b){return {dsub(a.r,b.r),dsub(a.i,b.i)};}
inline DC zmul(DC a,DC b){return {dsub(dmul(a.r,b.r),dmul(a.i,b.i)),dsum(dmul(a.r,b.i),dmul(a.i,b.r))};}
inline DC zmulr(DC a,DS b){return {dmul(a.r,b),dmul(a.i,b)};}
inline DC zimul(DC a){return {dneg(a.i),a.r};}
inline DC zzero(){return {fds(0),fds(0)};}

#undef A080_FMA
