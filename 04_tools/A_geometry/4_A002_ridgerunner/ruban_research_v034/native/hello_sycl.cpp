#include <sycl/sycl.hpp>
#include <cstdio>
#include <vector>

int main() {
  try {
    sycl::queue q{sycl::gpu_selector_v};
    auto name = q.get_device().get_info<sycl::info::device::name>();
    std::printf("device=%s\n", name.c_str());
    std::vector<int> data(16, 1);
    {
      sycl::buffer<int, 1> buf(data.data(), sycl::range<1>(data.size()));
      q.submit([&](sycl::handler& h) {
        auto acc = buf.get_access<sycl::access::mode::read_write>(h);
        h.parallel_for(sycl::range<1>(data.size()), [=](sycl::id<1> i) { acc[i] *= 2; });
      });
      q.wait();
    }
    std::printf("sum=%d\n", data[0] + data[15]);
    return 0;
  } catch (const std::exception& ex) {
    std::printf("FAIL %s\n", ex.what());
    return 1;
  }
}
