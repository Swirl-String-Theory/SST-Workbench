#include "ring_integrator.hpp"
#include <iostream>
#include <iomanip>
#include <vector>
// Input text on stdin: nrings nseg core T dt; then nrings rows (R z Gamma).
// Output one row per ring: R(T) z(T); implementation never invokes Python.
int main(){
 try{
   int n,seg;double core,T,dt;
   if(!(std::cin>>n>>seg>>core>>T>>dt) || n<2 || n>1000) throw std::runtime_error("bad header");
   std::vector<double> x(2*n),g(n);
   for(int i=0;i<n;++i)if(!(std::cin>>x[2*i]>>x[2*i+1]>>g[i]))throw std::runtime_error("bad state");
   auto v=a078_ring::evolve(x,g,T,dt,seg,core);
   std::cout<<std::setprecision(17);
   for(int i=0;i<n;++i)std::cout<<v[2*i]<<' '<<v[2*i+1]<<'\n';
   return 0;
 }catch(const std::exception& e){std::cerr<<"A078_cpp_error: "<<e.what()<<'\n';return 2;}
}
