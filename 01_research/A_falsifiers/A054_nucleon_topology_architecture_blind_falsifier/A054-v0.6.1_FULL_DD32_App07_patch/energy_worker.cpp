// A054 midpoint line-energy worker, distinct from framework Biot-Savart worker.
#include "framework_dd32.hpp"
#include <vector>
#include <iostream>
#include <cstdint>
#include <cmath>
#include <string>
#include <stdexcept>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
static constexpr uint32_t MAGIC=0x41303534, VERSION=1;
template<class T> bool rd(T* p,size_t n=1){std::cin.read(reinterpret_cast<char*>(p),sizeof(T)*n);return size_t(std::cin.gcount())==sizeof(T)*n;}
template<class T> void wr(const T* p,size_t n=1){std::cout.write(reinterpret_cast<const char*>(p),sizeof(T)*n);}
class EnergyRows; class EnergyReduce;
int main(){try{
#ifdef _WIN32
_setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
// Explicit Intel Arc A770 only: do not select CPU, iGPU or CUDA.
std::vector<sycl::device> devices; for(auto d:sycl::device::get_devices(sycl::info::device_type::gpu)){
 auto name=d.get_info<sycl::info::device::name>(); if(d.get_info<sycl::info::device::vendor_id>()==0x8086 && name.find("A770")!=std::string::npos && d.get_backend()==sycl::backend::ext_oneapi_level_zero)devices.push_back(d);
}
if(devices.size()!=1)throw std::runtime_error("Expected exactly one Intel Arc A770 Level Zero GPU");
auto dev=devices.front();sycl::queue q(dev,sycl::property_list{sycl::property::queue::enable_profiling{}});
std::cerr<<"A054_DD32_READY "<<dev.get_info<sycl::info::device::name>()<<" | "<<dev.get_info<sycl::info::device::driver_version>()<<std::endl;
// Reply hello includes real selected device name / driver, never CPU fallback.
std::string info=dev.get_info<sycl::info::device::name>()+" | "+dev.get_info<sycl::info::device::driver_version>();uint32_t len=uint32_t(info.size());wr(&MAGIC);wr(&VERSION);wr(&len);std::cout.write(info.data(),len);std::cout.flush();
for(;;){uint32_t magic=0,ver=0,n=0,m=0;uint64_t id=0;double core=0;
 if(!rd(&magic))break;if(!rd(&ver)||!rd(&id)||!rd(&n)||!rd(&m)||!rd(&core))throw std::runtime_error("truncated header");
 if(magic!=MAGIC||ver!=VERSION||n==0||m==0||uint64_t(n)*m>250000000ULL||n>100000||m>100000||!std::isfinite(core)||core<=0)throw std::runtime_error("invalid request");
 std::vector<double> a64(6ull*n),b64(6ull*m);if(!rd(a64.data(),a64.size())||!rd(b64.data(),b64.size()))throw std::runtime_error("truncated payload");
 std::vector<DS> a(a64.size()),b(b64.size()),rows(n);for(size_t i=0;i<a.size();++i){if(!std::isfinite(a64[i]))throw std::runtime_error("nonfinite input");a[i]=ds_split_host(a64[i]);}for(size_t i=0;i<b.size();++i){if(!std::isfinite(b64[i]))throw std::runtime_error("nonfinite input");b[i]=ds_split_host(b64[i]);}
 DS c=ds_split_host(core),a2=ds_mul(c,c),answer{};uint64_t ns=0;
 {sycl::buffer<DS,1> A(a.data(),sycl::range<1>(a.size())),B(b.data(),sycl::range<1>(b.size())),R(rows.data(),sycl::range<1>(n)),S(&answer,sycl::range<1>(1));
 auto e=q.submit([&](sycl::handler& h){auto x=A.get_access<sycl::access::mode::read>(h);auto y=B.get_access<sycl::access::mode::read>(h);auto r=R.get_access<sycl::access::mode::write>(h);h.parallel_for<EnergyRows>(sycl::range<1>(n),[=](sycl::id<1> id0){size_t i=id0[0];DS acc=ds_from_float(0.0f);for(size_t j=0;j<m;++j){DS d2=a2,dot=ds_from_float(0.0f);for(int k=0;k<3;++k){DS d=ds_sub(x[6*i+k],y[6*j+k]);d2=ds_add(d2,ds_mul(d,d));dot=ds_add(dot,ds_mul(x[6*i+3+k],y[6*j+3+k]));}acc=ds_add(acc,ds_div(dot,ds_sqrt(d2)));}r[i]=acc;});});
 auto f=q.submit([&](sycl::handler& h){auto r=R.get_access<sycl::access::mode::read>(h);auto s=S.get_access<sycl::access::mode::write>(h);h.single_task<EnergyReduce>([=](){DS acc=ds_from_float(0.0f);for(size_t i=0;i<n;++i)acc=ds_add(acc,r[i]);s[0]=acc;});});q.wait_and_throw();
 for(auto ev:{e,f}){auto start=ev.get_profiling_info<sycl::info::event_profiling::command_start>();auto end=ev.get_profiling_info<sycl::info::event_profiling::command_end>();if(end<start)throw std::runtime_error("bad profiling");ns+=end-start;}}
 double val=double(answer.hi)+double(answer.lo);if(!std::isfinite(val))throw std::runtime_error("nonfinite result");wr(&MAGIC);wr(&VERSION);wr(&id);wr(&ns);wr(&val);std::cout.flush();
}return 0;}catch(const std::exception& e){std::cerr<<"A054_DD32_FATAL "<<e.what()<<std::endl;return 3;}}
