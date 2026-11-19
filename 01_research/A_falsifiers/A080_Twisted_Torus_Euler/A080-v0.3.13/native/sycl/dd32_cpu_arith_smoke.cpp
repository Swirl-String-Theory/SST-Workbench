#define A080_CPU_ARITH_TEST 1
#include "dd32_math.hpp"
#include <iostream>
#include <cmath>
#include <cassert>
int main(){
  const double vals[][2]={{1e-5,3.125},{3.141592653589793,2.718281828459045},{2e7,1e-12},{1.0000001192,-3.23456}};
  for(auto p:vals){
    DS a=hds(p[0]),b=hds(p[1]);
    double add=hval(dsum(a,b)),sub=hval(dsub(a,b)),mul=hval(dmul(a,b));
    double atol=5e-13*std::max(1.0,std::abs(p[0]*p[1]));
    if(std::abs(add-(p[0]+p[1]))>atol||std::abs(sub-(p[0]-p[1]))>atol||std::abs(mul-(p[0]*p[1]))>atol){std::cerr<<"DD32_ARITH_PARITY_FAILURE\n";return 1;}
  }
  DC a={hds(1.25),hds(.3456789)},b={hds(-2.342342345),hds(.8)};
  DC c=zmul(a,b);double rr=1.25*(-2.342342345)-.3456789*.8;
  double ii=1.25*.8+.3456789*(-2.342342345);
  if(std::abs(hval(c.r)-rr)>1e-12||std::abs(hval(c.i)-ii)>1e-12){std::cerr<<"DD32_COMPLEX_FAILURE\n";return 2;}
  std::cout<<"DD32_CPU_ARITH_SMOKE_PASS (does not certify SYCL hardware)\n";return 0;
}
