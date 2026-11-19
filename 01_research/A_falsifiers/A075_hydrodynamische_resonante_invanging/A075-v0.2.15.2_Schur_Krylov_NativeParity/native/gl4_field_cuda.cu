// A075-v0.2.15.2 NVIDIA CUDA NATIVE FP64 GPU rectangular GL4 Biot-Savart.
// Same binary contract as gl4_field_cpp.cpp. Requires real NVIDIA device.
#include <cuda_runtime.h>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>
#include <array>
using Vec=std::array<double,3>;
__global__ void kernel(const double *target,const double *src,const double *dl,
                      double *out,int nt,int ns,double delta){
 int i=blockIdx.x*blockDim.x+threadIdx.x;if(i>=nt)return;
 double x0=target[3*i],x1=target[3*i+1],x2=target[3*i+2];
 double a=0,b=0,c=0;
 for(int j=0;j<ns;j++){
  double rx=x0-src[3*j],ry=x1-src[3*j+1],rz=x2-src[3*j+2];
  double den=rx*rx+ry*ry+rz*rz+delta*delta;
  double w=.5/(den*sqrt(den));
  a+=(dl[3*j+1]*rz-dl[3*j+2]*ry)*w;
  b+=(dl[3*j+2]*rx-dl[3*j]*rz)*w;
  c+=(dl[3*j]*ry-dl[3*j+1]*rx)*w;
 }
 out[3*i]=a;out[3*i+1]=b;out[3*i+2]=c;
}
static bool ck(cudaError_t e,const char* s){if(e!=cudaSuccess){std::cerr<<s<<":"<<cudaGetErrorString(e)<<"\n";return false;}return true;}
int main(int argc,char**argv){
 if(argc!=3){std::cerr<<"usage: cuda_gl4 input.bin output.bin\n";return 2;}
 int devs=0;if(!ck(cudaGetDeviceCount(&devs),"device_count")||devs<1){std::cerr<<"NVIDIA_GPU_REQUIRED_NO_FALLBACK\n";return 3;}
 cudaDeviceProp prop{};if(!ck(cudaGetDeviceProperties(&prop,0),"device_props"))return 3;
 if(prop.major<2){std::cerr<<"NATIVE_FP64_UNSUPPORTED\n";return 3;}
 std::ifstream is(argv[1],std::ios::binary);int32_t nt=0,ns=0;double delta=0;
 if(!is){std::cerr<<"NO_INPUT\n";return 2;}
 is.read((char*)&nt,4);is.read((char*)&ns,4);is.read((char*)&delta,8);
 if(!is||nt<1||ns<1||nt>131072||ns>1048576||!std::isfinite(delta)||delta<=0)return 2;
 std::vector<Vec> target(nt),src(ns),dl(ns),out(nt);
 is.read((char*)target.data(),sizeof(Vec)*nt);is.read((char*)src.data(),sizeof(Vec)*ns);is.read((char*)dl.data(),sizeof(Vec)*ns);
 if(!is || is.peek()!=EOF){std::cerr<<"INPUT_INCOMPLETE_OR_TRAILING\n";return 2;}
 double *dt=nullptr,*ds=nullptr,*dlp=nullptr,*dout=nullptr;
 size_t tn=nt*sizeof(Vec),sn=ns*sizeof(Vec);
 if(!ck(cudaMalloc((void**)&dt,tn),"malloc_t")||!ck(cudaMalloc((void**)&ds,sn),"malloc_s")||!ck(cudaMalloc((void**)&dlp,sn),"malloc_dl")||!ck(cudaMalloc((void**)&dout,tn),"malloc_out"))return 3;
 if(!ck(cudaMemcpy(dt,target.data(),tn,cudaMemcpyHostToDevice),"copy_t")||
    !ck(cudaMemcpy(ds,src.data(),sn,cudaMemcpyHostToDevice),"copy_s")||
    !ck(cudaMemcpy(dlp,dl.data(),sn,cudaMemcpyHostToDevice),"copy_dl"))return 3;
 kernel<<<(nt+127)/128,128>>>(dt,ds,dlp,dout,nt,ns,delta);
 if(!ck(cudaGetLastError(),"launch")||!ck(cudaDeviceSynchronize(),"sync"))return 3;
 if(!ck(cudaMemcpy(out.data(),dout,tn,cudaMemcpyDeviceToHost),"copy_out"))return 3;
 std::ofstream os(argv[2],std::ios::binary|std::ios::trunc);os.write((char*)out.data(),tn);
 if(!os){std::cerr<<"WRITE_ERROR\n";return 2;}
 std::cout<<"A075_CUDA_FP64_REAL_EXECUTION device="<<prop.name<<" cc="<<prop.major<<"."<<prop.minor<<" nt="<<nt<<" ns="<<ns<<"\n";
 cudaFree(dt);cudaFree(ds);cudaFree(dlp);cudaFree(dout);return 0;
}
