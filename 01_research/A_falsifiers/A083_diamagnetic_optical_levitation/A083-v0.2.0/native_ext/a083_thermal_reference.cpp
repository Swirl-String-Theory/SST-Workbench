// A083 v0.2.0 independent standard C++17 transient photothermal reference.
// Binary little-endian I/O, no external libraries, no GPU claim.
#include <iostream>
#include <fstream>
#include <vector>
#include <cstdint>
#include <cmath>
#include <stdexcept>
#include <string>
#include <algorithm>

template<typename T>void read_vec(std::ifstream& f,std::vector<T>& x){f.read((char*)x.data(),x.size()*sizeof(T));if(!f)throw std::runtime_error("short input file");}
int main(int argc,char **argv){try{
 if(argc!=3)throw std::runtime_error("usage: exe input.bin output.bin");
 std::ifstream input(argv[1],std::ios::binary);if(!input)throw std::runtime_error("missing input");
 int32_t hdr[5];input.read((char*)hdr,sizeof(hdr));if(!input)throw std::runtime_error("bad header");
 int n=hdr[0],steps=hdr[1],on=hdr[2],off=hdr[3],nc=hdr[4],cells=n*n;
 if(n<3||n>32||steps<=0||nc<1||nc>16)throw std::runtime_error("invalid shape");
 std::vector<double> meta(5),heat(cells),S(cells*6),K(36),M(6),D(6),R(6);
 std::vector<int32_t> cp(nc);read_vec(input,meta);read_vec(input,heat);read_vec(input,S);
 read_vec(input,K);read_vec(input,M);read_vec(input,D);read_vec(input,R);read_vec(input,cp);
 const double dt=meta[0],alpha=meta[1],loss=meta[2],dx=meta[3],dy=meta[4];
 if(!(dt>0&&alpha>=0&&loss>=0&&dx>0&&dy>0&&dt*(2*alpha/(dx*dx)+2*alpha/(dy*dy)+loss)<=1))throw std::runtime_error("unstable explicit finite volume");
 std::vector<double>T(cells,0),next(cells,0),out(nc*(cells+12));double q[6]={},v[6]={};int saved=0;
 for(int i=0;i<6;i++)if(!(M[i]>0))throw std::runtime_error("nonpositive inertia");
 for(int t=0;t<steps;t++){
  bool active=(t>=on&&t<off);
  for(int x=0;x<n;x++)for(int y=0;y<n;y++){
   int a=x*n+y;double tt=T[a],lap=0.;
   if(x>0)lap+=(T[(x-1)*n+y]-tt)/(dx*dx);
   if(x+1<n)lap+=(T[(x+1)*n+y]-tt)/(dx*dx);
   if(y>0)lap+=(T[x*n+y-1]-tt)/(dy*dy);
   if(y+1<n)lap+=(T[x*n+y+1]-tt)/(dy*dy);
   next[a]=tt+dt*(alpha*lap-loss*tt+(active?heat[a]:0));
  }
  T.swap(next);
  double force[6]={};
  for(int a=0;a<cells;a++)for(int j=0;j<6;j++)force[j]+=S[6*a+j]*T[a];
  for(int j=0;j<6;j++){
   double restoring=0;for(int k=0;k<6;k++)restoring+=K[j*6+k]*q[k];
   v[j]+=dt*(force[j]+R[j]-restoring-D[j]*v[j])/M[j];
  }
  for(int j=0;j<6;j++)q[j]+=dt*v[j];
  if(saved<nc&&cp[saved]==t+1){
   size_t off0=(size_t)saved*(cells+12);
   std::copy(T.begin(),T.end(),out.begin()+off0);
   for(int j=0;j<6;j++){out[off0+cells+j]=q[j];out[off0+cells+6+j]=force[j];}
   saved++;
  }
 }
 if(saved!=nc)throw std::runtime_error("missing checkpoint");
 std::ofstream f(argv[2],std::ios::binary);if(!f)throw std::runtime_error("output not writable");
 f.write((char*)out.data(),out.size()*sizeof(double));if(!f)throw std::runtime_error("incomplete output");
 std::cout<<"A083_CPP_PHOTOTHERMAL_EXECUTED checkpoints="<<nc<<" cells="<<cells<<"\n";
 return 0;
}catch(std::exception const&e){std::cerr<<"A083_CPP_NOT_EXECUTED "<<e.what()<<"\n";return 4;}}
