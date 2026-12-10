#pragma once
#include <sycl/sycl.hpp>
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

