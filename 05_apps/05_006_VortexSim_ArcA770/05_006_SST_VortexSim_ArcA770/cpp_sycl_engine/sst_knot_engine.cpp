/**
 * SSTcore Lagrangian Vortex Knot Engine (C++20 / Intel oneAPI SYCL)
 * =================================================================
 * Native C++20 implementation with multi-component RUBAN .xyz importer,
 * desingularized Biot-Savart evaluation, dynamic Rankine core volume
 * conservation, and Gonzalez-Maddocks non-reconnection barrier.
 *
 * Compile with Intel oneAPI DPC++ for Intel Arc A770:
 *   icpx -fsycl -O3 -std=c++20 sst_knot_engine.cpp -o sst_knot_engine
 * Or standard OpenMP C++20 fallback:
 *   g++ -O3 -std=c++20 -fopenmp sst_knot_engine.cpp -o sst_knot_engine
 */

#include <iostream>
#include <fstream>
#include <sstream>
#include <vector>
#include <string>
#include <cmath>
#include <algorithm>
#include <iomanip>
#include <stdexcept>

struct Vec3 {
    double x = 0.0, y = 0.0, z = 0.0;

    constexpr Vec3() = default;
    constexpr Vec3(double x_, double y_, double z_) : x(x_), y(y_), z(z_) {}

    constexpr Vec3 operator+(const Vec3& o) const { return {x + o.x, y + o.y, z + o.z}; }
    constexpr Vec3 operator-(const Vec3& o) const { return {x - o.x, y - o.y, z - o.z}; }
    constexpr Vec3 operator*(double s) const { return {x * s, y * s, z * s}; }
    constexpr Vec3& operator+=(const Vec3& o) { x += o.x; y += o.y; z += o.z; return *this; }

    constexpr double dot(const Vec3& o) const { return x * o.x + y * o.y + z * o.z; }
    constexpr Vec3 cross(const Vec3& o) const {
        return {y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x};
    }
    double norm2() const { return x * x + y * y + z * z; }
    double norm() const { return std::sqrt(norm2()); }
};

struct KnotDiagnostics {
    double total_length = 0.0;
    double ropelength_over_rc = 0.0;
    double min_nonlocal_dist = 0.0;
    double safety_margin = 0.0;
    double gauss_writhe = 0.0;
    double max_velocity = 0.0;
};

class SSTKnotSimulator {
public:
    // Canonical SST Constants (SI)
    static constexpr double V_SWIRL_CANON  = 1.09384563e6;
    static constexpr double R_CORE_CANON   = 1.40897017e-15;
    static constexpr double RHO_CORE_CANON = 3.8934358266918687e18;
    static constexpr double RHO_F_CANON    = 7.0e-7;
    static constexpr double F_MAX_CANON    = 29.053507;

    std::vector<Vec3> pos;
    std::vector<Vec3> pos_mid;
    std::vector<Vec3> vel;
    std::vector<Vec3> tangent;
    std::vector<double> seg_len;
    std::vector<double> seg_len_init;
    std::vector<double> core_radius;
    std::vector<int> next_idx;
    std::vector<int> prev_idx;
    std::vector<int> comp_id;
    std::vector<int> arc_idx;
    std::vector<int> comp_size;

    double r_core_base = 0.010;   // Matches RUBAN B0200 (2 * r_c = 0.020)
    double d_barrier   = 0.020;   // Hard-core exclusion diameter 2 * r_c
    double d_cut       = 0.033;   // Steric barrier activation distance
    double eps_barrier = 0.015;   // Steric barrier stiffness
    double gamma_sim   = 1.0;     // Normalized circulation
    double mu_core     = std::exp(-0.75);

    void clear() {
        pos.clear(); pos_mid.clear(); vel.clear(); tangent.clear();
        seg_len.clear(); seg_len_init.clear(); core_radius.clear();
        next_idx.clear(); prev_idx.clear(); comp_id.clear();
        arc_idx.clear(); comp_size.clear();
    }

    void import_xyz_files(const std::vector<std::string>& file_paths) {
        clear();
        int offset = 0;
        for (size_t c = 0; c < file_paths.size(); ++c) {
            std::ifstream infile(file_paths[c]);
            if (!infile.is_open()) {
                throw std::runtime_error("Kan bestand niet openen: " + file_paths[c]);
            }
            std::vector<Vec3> loop_pts;
            std::string line;
            while (std::getline(infile, line)) {
                if (line.empty() || line[0] == '#') continue;
                std::istringstream iss(line);
                double x, y, z;
                if (iss >> x >> y >> z) {
                    loop_pts.emplace_back(x, y, z);
                }
            }
            int n_pts = static_cast<int>(loop_pts.size());
            if (n_pts < 4) {
                throw std::runtime_error("Te weinig knooppunten in: " + file_paths[c]);
            }
            for (int i = 0; i < n_pts; ++i) {
                pos.push_back(loop_pts[i]);
                next_idx.push_back(offset + ((i + 1) % n_pts));
                prev_idx.push_back(offset + ((i - 1 + n_pts) % n_pts));
                comp_id.push_back(static_cast<int>(c));
                arc_idx.push_back(i);
                comp_size.push_back(n_pts);
            }
            offset += n_pts;
        }

        size_t n_tot = pos.size();
        pos_mid.resize(n_tot);
        vel.resize(n_tot);
        tangent.resize(n_tot);
        seg_len.resize(n_tot);
        seg_len_init.resize(n_tot);
        core_radius.resize(n_tot, r_core_base);

        for (size_t i = 0; i < n_tot; ++i) {
            double ell = (pos[next_idx[i]] - pos[i]).norm();
            seg_len[i] = ell;
            seg_len_init[i] = ell;
        }
    }

    KnotDiagnostics evaluate_velocities_and_diagnostics() {
        const size_t n = pos.size();
        const double inv_4pi = 0.25 / M_PI;

        // 1. Update tangents and incompressible dynamic core radius a_i(t)
        #pragma omp parallel for
        for (size_t i = 0; i < n; ++i) {
            Vec3 dX_fwd = pos[next_idx[i]] - pos[i];
            Vec3 dX_cen = pos[next_idx[i]] - pos[prev_idx[i]];
            double ell = dX_fwd.norm();
            seg_len[i] = ell;
            tangent[i] = dX_cen * (1.0 / (dX_cen.norm() + 1e-15));
            double stretch = std::clamp(seg_len_init[i] / (ell + 1e-15), 0.35, 2.5);
            core_radius[i] = r_core_base * std::sqrt(stretch);
        }

        double total_L = 0.0;
        double global_d_min = 1e9;
        double total_writhe = 0.0;
        double max_v = 0.0;

        // 2. All-pairs Desingularized Biot-Savart + Non-Local Steric Barrier
        #pragma omp parallel for reduction(+:total_L, total_writhe) reduction(min:global_d_min) reduction(max:max_v)
        for (size_t i = 0; i < n; ++i) {
            Vec3 xi = pos[i];
            Vec3 ti = tangent[i];
            int ci = comp_id[i];
            int ai = arc_idx[i];
            int csize = comp_size[i];
            double rc_i = core_radius[i];

            Vec3 v_bs{0.0, 0.0, 0.0};
            Vec3 f_bar{0.0, 0.0, 0.0};
            double local_min = 1e9;
            double local_writhe = 0.0;

            for (size_t j = 0; j < n; ++j) {
                if (i == j) continue;
                int jnxt = next_idx[j];
                Vec3 xj0 = pos[j];
                Vec3 xj1 = pos[jnxt];
                double rc_j = core_radius[j];
                double ell_j = seg_len[j];
                double a_eff2 = 0.5 * mu_core * mu_core * (rc_i * rc_i + rc_j * rc_j);

                Vec3 r0 = xi - xj0;
                Vec3 r1 = xi - xj1;
                double R0 = std::sqrt(r0.norm2() + a_eff2);
                double R1 = std::sqrt(r1.norm2() + a_eff2);
                Vec3 cross_r = r0.cross(r1);
                double denom = R0 * R1 * (R0 * R1 + r0.dot(r1)) + a_eff2 * ell_j * ell_j + 1e-24;
                v_bs += cross_r * (gamma_sim * inv_4pi * (R0 + R1) / denom);

                Vec3 xm_j = (xj0 + xj1) * 0.5;
                Vec3 rij = xi - xm_j;
                double r_dist = rij.norm();

                if (r_dist > 1e-9) {
                    double w_num = ti.cross(tangent[j]).dot(rij);
                    local_writhe += (w_num * seg_len[i] * ell_j) / (r_dist * r_dist * r_dist);
                }

                bool is_nonlocal = true;
                if (ci == comp_id[j]) {
                    int diff = std::abs(ai - arc_idx[j]);
                    int arc_steps = std::min(diff, csize - diff);
                    if (arc_steps * seg_len[i] < 2.2 * d_cut) {
                        is_nonlocal = false;
                    }
                }

                if (is_nonlocal) {
                    if (r_dist < local_min) local_min = r_dist;
                    if (r_dist < d_cut) {
                        double r_safe = std::max(r_dist, d_barrier + 1e-6);
                        double u_num = d_cut * d_cut - r_safe * r_safe;
                        double u_den = r_safe * r_safe - d_barrier * d_barrier;
                        double f_mag = eps_barrier * 8.0 * r_safe *
                                       (d_cut * d_cut - d_barrier * d_barrier) *
                                       std::pow(u_num, 3) / (std::pow(u_den, 5) + 1e-22);
                        f_mag = std::min(f_mag, 50.0);
                        f_bar += rij * (f_mag * ell_j / (r_dist + 1e-15));
                    }
                }
            }

            Vec3 v_symp = ti.cross(f_bar) * 0.35;
            Vec3 v_raw = v_bs + f_bar + v_symp;
            Vec3 v_perp = v_raw - ti * v_raw.dot(ti);
            Vec3 v_tan_reg = ti * (0.15 * (seg_len[i] - seg_len[prev_idx[i]]));
            Vec3 v_tot = v_perp + v_tan_reg;

            vel[i] = v_tot;
            total_L += seg_len[i];
            global_d_min = std::min(global_d_min, local_min);
            total_writhe += local_writhe * inv_4pi;
            max_v = std::max(max_v, v_tot.norm());
        }

        return {
            total_L,
            total_L / r_core_base,
            global_d_min,
            global_d_min / d_barrier,
            total_writhe,
            max_v
        };
    }

    double step_rk2_ccd(double dt_target, KnotDiagnostics& diag_out) {
        diag_out = evaluate_velocities_and_diagnostics();
        double clearance = std::max(diag_out.min_nonlocal_dist - d_barrier, 1e-5);
        double dt_ccd = 0.20 * clearance / (2.0 * std::max(diag_out.max_velocity, 1e-6));
        double dt = std::min(dt_target, dt_ccd);

        const size_t n = pos.size();
        #pragma omp parallel for
        for (size_t i = 0; i < n; ++i) {
            pos_mid[i] = pos[i];
            pos[i] = pos[i] + vel[i] * (0.5 * dt);
        }

        evaluate_velocities_and_diagnostics();

        #pragma omp parallel for
        for (size_t i = 0; i < n; ++i) {
            pos[i] = pos_mid[i] + vel[i] * dt;
        }
        return dt;
    }
};

int main() {
    SSTKnotSimulator sim;
    std::cout << std::fixed << std::setprecision(6);

    // 1. Test Single-Loop T(2,3) Trefoil Knot
    sim.import_xyz_files({"knots/RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz"});
    auto d0 = sim.evaluate_velocities_and_diagnostics();
    std::cout << "[T(2,3) Trefoil] N=" << sim.pos.size()
              << " | L=" << d0.total_length
              << " | L/r_c=" << d0.ropelength_over_rc
              << " | d_min=" << d0.min_nonlocal_dist
              << " | Safety=" << d0.safety_margin << "x"
              << " | Writhe W=" << d0.gauss_writhe << "\n";

    KnotDiagnostics d_step;
    for (int s = 0; s < 5; ++s) sim.step_rk2_ccd(0.0002, d_step);
    auto d1 = sim.evaluate_velocities_and_diagnostics();
    std::cout << "[T(2,3) na 5 RK2-CCD stappen] L=" << d1.total_length
              << " | d_min=" << d1.min_nonlocal_dist
              << " | Safety=" << d1.safety_margin << "x"
              << " | Writhe W=" << d1.gauss_writhe << "\n\n";

    // 2. Test 3-Component T(3,6) Torus Link
    sim.import_xyz_files({
        "knots/RUBAN_v036_T_3_6_B0200_N1024_nominal1.xyz",
        "knots/RUBAN_v036_T_3_6_B0200_N1024_nominal2.xyz",
        "knots/RUBAN_v036_T_3_6_B0200_N1024_nominal3.xyz"
    });
    auto d2 = sim.evaluate_velocities_and_diagnostics();
    std::cout << "[T(3,6) 3-Component Link] N=" << sim.pos.size()
              << " | L=" << d2.total_length
              << " | L/r_c=" << d2.ropelength_over_rc
              << " | d_min=" << d2.min_nonlocal_dist
              << " | Safety=" << d2.safety_margin << "x"
              << " | Total Writhe+2*Link=" << d2.gauss_writhe << "\n";

    return 0;
}
