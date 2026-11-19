// A083 independent native C++17 finite-face quadrature (no pybind11).
// Scientific authority: CPU parity diagnostic only; NOT official Framework G10 native worker.
#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>
using std::array;
constexpr double PI=3.1415926535897932384626433832795;
struct Node{double x,y,z,w;};
void gauss(int n,std::vector<double>&p,std::vector<double>&w){
  p.resize(n);w.resize(n);
  for(int i=0;i<(n+1)/2;i++){
    double z=std::cos(PI*(i+0.75)/(n+0.5)),zprev=0,pp=0;
    for(int it=0;it<100;++it){
      double p0=1.,p1=z;
      for(int k=2;k<=n;k++){double t=((2*k-1)*z*p1-(k-1)*p0)/k;p0=p1;p1=t;}
      double pn=(n==1)?z:p1,pm=(n==1)?1.:p0;
      pp=n*(z*pn-pm)/(z*z-1);
      zprev=z;z=zprev-pn/pp;
      if(std::abs(z-zprev)<1e-15) break;
      if(it==99)throw std::runtime_error("Gauss root did not converge");
    }
    double wt=2.0/((1-z*z)*pp*pp);
    p[i]=-z;p[n-1-i]=z;w[i]=wt;w[n-1-i]=wt;
  }
}
std::vector<Node> faces(int order,bool invert=false){
  std::vector<double> x,w;gauss(order,x,w);std::vector<Node>nodes;
  const double a=.003,g=.00010,thick=.002,Br=1.2; (void)Br;
  for(int i=0;i<2;i++)for(int j=0;j<2;j++){
    double cx=(i-.5)*(a+g),cy=(j-.5)*(a+g);
    double s=((i+j)%2 ? -1.0 : 1.0)*(invert?-1.:1.);
    for(int face=0;face<2;face++){
      double zz=face? -thick:0.0,sign=face?-1.:1.;
      for(int k=0;k<order;k++)for(int l=0;l<order;l++)
        nodes.push_back({cx+a*x[k]/2,cy+a*x[l]/2,zz,s*sign*w[k]*w[l]*a*a/4});
    }
  }
  return nodes;
}
array<double,3> field(const array<double,3>&q,const std::vector<Node>&src){
  array<double,3>b={0.,0.,0.};
  for(const auto&v:src){
    double dx=q[0]-v.x,dy=q[1]-v.y,dz=q[2]-v.z;
    double rr=dx*dx+dy*dy+dz*dz;
    if(rr<=0)throw std::runtime_error("source node singularity");
    double f=v.w/(rr*std::sqrt(rr));
    b[0]+=dx*f;b[1]+=dy*f;b[2]+=dz*f;
  }
  for(auto&el:b)el*=1.2/(4*PI);
  return b;
}
// Thickness midpoint and plate Gauss order 19, as preregistered in Python.
double potential(const std::vector<Node>&src,double z,int plateOrder=19){
  std::vector<double>x,w;gauss(plateOrder,x,w);
  const double chp=-8.5e-5,chz=-4.5e-4,mu0=1.25663706127e-6;
  double u=0.;
  for(int i=0;i<plateOrder;i++)for(int j=0;j<plateOrder;j++){
     array<double,3>r={x[i]*.001,x[j]*.001,z};
     auto b=field(r,src);
     double v=chp*(b[0]*b[0]+b[1]*b[1])+chz*b[2]*b[2];
     double dvol=w[i]*w[j]*(.001*.001)*.00005;
     u+=v*dvol;
  }
  return -u/(2*mu0);
}
double lift(const std::vector<Node>&src,double z){
  constexpr double dz=1e-6;
  return -(potential(src,z+dz)-potential(src,z-dz))/(2*dz);
}
int main(){
  try{
    auto src=faces(24);const double mg=.002*.002*.00005*2200*9.80665;
    double a=.00035,b=.0015;
    if((lift(src,a)-mg)*(lift(src,b)-mg)>0)throw std::runtime_error("root not bracketed");
    for(int it=0;it<60;it++){
      double c=(a+b)/2;
      if(lift(src,c)>mg)a=c;else b=c;
    }
    double z=(a+b)/2;
    auto v=field({.001,-.00045,.0007},src);
    std::cout<<std::setprecision(17)<<"{\"z_eq_m\":"<<z<<",\"weight_N\":"<<mg
       <<",\"sample_B_T\":["<<v[0]<<","<<v[1]<<","<<v[2]<<"],"
       <<"\"backend\":\"native-cpp17\",\"executed\":true," 
       <<"\"authority\":\"CPU_NUMERICAL_PARITY_ONLY\"}"<<std::endl;
    return 0;
  }catch(const std::exception&e){std::cerr<<"A083_CPP_FAIL: "<<e.what()<<'\n';return 2;}
}
