// A075-v0.2.15.2: independent C++17 FP64 rectangular GL4 Biot-Savart sum.
// Binary interface v1 (little endian): int32 nt,ns; float64 delta;
// float64[nt][3] target; float64[ns][3] source; float64[ns][3] dl.
// Output = float64[nt][3], integral only. No GPU or Euler claim.
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>
#include <string>
using Vec = std::array<double,3>;
int main(int argc, char** argv){
 if(argc!=3){std::cerr<<"usage: gl4_cpp input.bin output.bin\n";return 2;}
 std::ifstream is(argv[1],std::ios::binary);if(!is){std::cerr<<"NO_INPUT\n";return 2;}
 int32_t nt=0,ns=0;double delta=0;
 is.read((char*)&nt,4);is.read((char*)&ns,4);is.read((char*)&delta,8);
 if(!is||nt<1||ns<1||nt>131072||ns>1048576||!std::isfinite(delta)||delta<=0){std::cerr<<"BAD_HEADER\n";return 2;}
 std::vector<Vec> target(nt),src(ns),dl(ns),out(nt);
 is.read((char*)target.data(),sizeof(Vec)*nt);
 is.read((char*)src.data(),sizeof(Vec)*ns);
 is.read((char*)dl.data(),sizeof(Vec)*ns);
 if(!is){std::cerr<<"TRUNCATED_INPUT\n";return 2;}
 // Reject trailing bytes: one file and one immutable array contract.
 if(is.peek()!=EOF){std::cerr<<"TRAILING_INPUT\n";return 2;}
 for(int i=0;i<nt;i++){
  double a=0,b=0,c=0;
  for(int j=0;j<ns;j++){
   double x=target[i][0]-src[j][0],y=target[i][1]-src[j][1],z=target[i][2]-src[j][2];
   double d=x*x+y*y+z*z+delta*delta;
   double v=.5/(d*std::sqrt(d));
   a+=(dl[j][1]*z-dl[j][2]*y)*v;
   b+=(dl[j][2]*x-dl[j][0]*z)*v;
   c+=(dl[j][0]*y-dl[j][1]*x)*v;
  }
  out[i]={a,b,c};
 }
 std::ofstream os(argv[2],std::ios::binary|std::ios::trunc);
 os.write((char*)out.data(),sizeof(Vec)*nt);
 if(!os){std::cerr<<"WRITE_FAILED\n";return 2;}
 std::cout<<"A075_CPP_FP64_REAL_EXECUTION targets="<<nt<<" sources="<<ns<<"\n";
 return 0;
}
