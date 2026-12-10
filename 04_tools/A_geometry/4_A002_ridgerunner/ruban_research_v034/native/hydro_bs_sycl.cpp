// Regularised Biot-Savart polygonal velocity on Intel oneAPI / Arc A770.
// Arc A770 has no useful native FP64 path, so this kernel is FP32.
// Matches ruban_research_v034.hydro_kernel.analytic_segment_velocity geometry
// (before Gamma/(4 pi)), in single precision.
// Usage: hydro_bs_sycl.exe <N> <delta> <points_f32.bin> <out_f32.bin>

#include <sycl/sycl.hpp>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using namespace sycl;

static bool read_f32(const char* path, std::vector<float>& out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  in.seekg(0, std::ios::end);
  const auto nbytes = static_cast<std::size_t>(in.tellg());
  in.seekg(0, std::ios::beg);
  if (nbytes % sizeof(float) != 0) return false;
  out.resize(nbytes / sizeof(float));
  in.read(reinterpret_cast<char*>(out.data()), static_cast<std::streamsize>(nbytes));
  return static_cast<bool>(in) || in.eof();
}

static bool write_f32(const char* path, const float* data, std::size_t n) {
  std::ofstream out(path, std::ios::binary);
  if (!out) return false;
  out.write(reinterpret_cast<const char*>(data),
            static_cast<std::streamsize>(n * sizeof(float)));
  return static_cast<bool>(out);
}

static queue make_queue() {
  try {
    for (auto& d : device::get_devices(info::device_type::gpu)) {
      const auto name = d.get_info<info::device::name>();
      if (name.find("A770") != std::string::npos) {
        return queue{d};
      }
    }
  } catch (const std::exception& ex) {
    std::fprintf(stderr, "device enum warning: %s\n", ex.what());
  }
  return queue{gpu_selector_v};
}

int main(int argc, char** argv) {
  if (argc != 5) {
    std::cerr << "usage: hydro_bs_sycl <N> <delta> <points_f32.bin> <out_f32.bin>\n";
    return 2;
  }
  const int N = std::stoi(argv[1]);
  const float delta = static_cast<float>(std::stod(argv[2]));
  if (N < 4 || !(delta > 0.0f)) {
    std::cerr << "invalid N or delta\n";
    return 2;
  }

  std::vector<float> points;
  if (!read_f32(argv[3], points) || static_cast<int>(points.size()) != 3 * N) {
    std::cerr << "failed to read points bin\n";
    return 2;
  }

  queue q;
  try {
    q = make_queue();
  } catch (const std::exception& ex) {
    std::fprintf(stderr, "queue create failed: %s\n", ex.what());
    return 3;
  }

  const auto name = q.get_device().get_info<info::device::name>();
  std::printf("SST_HYDRO_SYCL device=%s precision=fp32 N=%d delta=%.9g\n",
              name.c_str(), N, delta);
  std::fflush(stdout);

  std::vector<float> host_out(static_cast<std::size_t>(3 * N), 0.0f);
  {
    buffer<float, 1> b_pts(points.data(), range<1>(points.size()));
    buffer<float, 1> b_out(host_out.data(), range<1>(host_out.size()));
    const float delta2 = delta * delta;
    try {
      q.submit([&](handler& h) {
         auto pts = b_pts.get_access<access::mode::read>(h);
         auto vel = b_out.get_access<access::mode::write>(h);
         h.parallel_for(range<1>(static_cast<std::size_t>(N)), [=](id<1> ii) {
           const int i = static_cast<int>(ii[0]);
           const float qx = pts[3 * i + 0];
           const float qy = pts[3 * i + 1];
           const float qz = pts[3 * i + 2];
           float ax = 0.0f, ay = 0.0f, az = 0.0f;
           for (int j = 0; j < N; ++j) {
             const int jn = (j + 1 == N) ? 0 : (j + 1);
             const float ox = pts[3 * j + 0];
             const float oy = pts[3 * j + 1];
             const float oz = pts[3 * j + 2];
             const float Lx = pts[3 * jn + 0] - ox;
             const float Ly = pts[3 * jn + 1] - oy;
             const float Lz = pts[3 * jn + 2] - oz;
             const float r0x = qx - ox;
             const float r0y = qy - oy;
             const float r0z = qz - oz;
             const float alpha = r0x * r0x + r0y * r0y + r0z * r0z + delta2;
             const float beta = r0x * Lx + r0y * Ly + r0z * Lz;
             const float gamma = Lx * Lx + Ly * Ly + Lz * Lz;
             float q0 = alpha;
             float q1 = alpha - 2.0f * beta + gamma;
             if (q0 < 1e-30f) q0 = 1e-30f;
             if (q1 < 1e-30f) q1 = 1e-30f;
             float disc = alpha * gamma - beta * beta;
             if (sycl::fabs(disc) < 1e-30f) {
               disc = (disc >= 0.0f) ? 1e-30f : -1e-30f;
             }
             const float factor =
                 ((gamma - beta) / sycl::sqrt(q1) + beta / sycl::sqrt(q0)) / disc;
             ax += (Ly * r0z - Lz * r0y) * factor;
             ay += (Lz * r0x - Lx * r0z) * factor;
             az += (Lx * r0y - Ly * r0x) * factor;
           }
           vel[3 * i + 0] = ax;
           vel[3 * i + 1] = ay;
           vel[3 * i + 2] = az;
         });
       }).wait_and_throw();
    } catch (const std::exception& ex) {
      std::fprintf(stderr, "kernel failed: %s\n", ex.what());
      return 5;
    }
  }

  if (!write_f32(argv[4], host_out.data(), host_out.size())) {
    std::cerr << "failed to write out bin\n";
    return 2;
  }
  std::printf("SST_HYDRO_SYCL_OK bytes=%zu\n", host_out.size() * sizeof(float));
  return 0;
}
