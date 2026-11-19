/**
 * Blind Ab-Initio Inviscid Vortex Filament Engine (C++20 / OpenMP / SYCL)
 * =======================================================================
 * Pure classical hydrodynamics in dimensionless units (Gamma = 1, rho_f = 1).
 * Zero external or theoretical constants. Computes emergent dimensionless
 * invariants and cross-knot ratios directly from imported .xyz geometries.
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

struct BlindObservables {
    double L = 0.0;                 // Total arclength
    double V_tube = 0.0;            // Total conserved tube volume
    double Lambda = 0.0;            // Dimensionless ropelength L / a_0
    double d_min = 0.0;             // Minimum non-local strand distance
    double safety = 0.0;            // d_min / (2 * a_0)
    double I_Gauss = 0.0;           // Gauss integral: sum(Writhe) + 2*sum(Linking)
    double E_kin = 0.0;             // Dimensionless kinetic energy (Gamma=1, rho_f=1)
    double E_star_L = 0.0;          // E_kin / (rho_f * Gamma^2 * L)
    double Xi_E_vol = 0.0;          // E_kin / (rho_f * Gamma^2 * V_tube^(1/3))
    double P_norm = 0.0;            // Lamb hydrodynamic impulse |P|
    double P_star = 0.0;            // |P| / (rho_f * Gamma * L^2)
    double M_norm = 0.0;            // Angular impulse |M|
    double M_star = 0.0;            // |M| / (rho_f * Gamma * L^3)
    double B_bending_star = 0.0;    // Dimensionless total squared curvature L * int kappa^2 ds
    double u_rms_star = 0.0;        // Dimensionless RMS velocity u_rms * L / Gamma
    double dispersion_ratio = 0.0;  // E_kin / (|P| * u_rms)
    double max_vel = 0.0;
};

class BlindVortexEngine {
public:
    std::vector<Vec3> pos, pos_mid, vel, tangent;
    std::vector<double> seg_len, seg_len_init, core_radius, curvature;
    std::vector<int> next_idx, prev_idx, comp_id, arc_idx, comp_size;

    // Purely dimensionless hydrodynamic parameters
    double gamma       = 1.0;
    double rho_f       = 1.0;
    double a0_base     = 0.010;
    double d_barrier   = 0.020;
    double d_cut       = 0.033;
    double eps_barrier = 0.015;
    double mu_core     = std::exp(-0.75); // Classical Rankine vortex core factor e^(-3/4)

    void clear() {
        pos.clear(); pos_mid.clear(); vel.clear(); tangent.clear();
        seg_len.clear(); seg_len_init.clear(); core_radius.clear(); curvature.clear();
        next_idx.clear(); prev_idx.clear(); comp_id.clear(); arc_idx.clear(); comp_size.clear();
    }

    void import_xyz_files(const std::vector<std::string>& file_paths) {
        clear();
        int offset = 0;
        for (size_t c = 0; c < file_paths.size(); ++c) {
            std::ifstream infile(file_paths[c]);
            if (!infile.is_open()) throw std::runtime_error("Kan bestand niet openen: " + file_paths[c]);
            std::vector<Vec3> pts;
            std::string line;
            while (std::getline(infile, line)) {
                if (line.empty() || line[0] == '#') continue;
                std::istringstream iss(line);
                double x, y, z;
                if (iss >> x >> y >> z) pts.emplace_back(x, y, z);
            }
            int n_pts = static_cast<int>(pts.size());
            for (int i = 0; i < n_pts; ++i) {
                pos.push_back(pts[i]);
                next_idx.push_back(offset + ((i + 1) % n_pts));
                prev_idx.push_back(offset + ((i - 1 + n_pts) % n_pts));
                comp_id.push_back(static_cast<int>(c));
                arc_idx.push_back(i);
                comp_size.push_back(n_pts);
            }
            offset += n_pts;
        }
        size_t n = pos.size();
        pos_mid.resize(n); vel.resize(n); tangent.resize(n);
        seg_len.resize(n); seg_len_init.resize(n);
        core_radius.resize(n, a0_base); curvature.resize(n, 0.0);
        for (size_t i = 0; i < n; ++i) {
            seg_len[i] = (pos[next_idx[i]] - pos[i]).norm();
            seg_len_init[i] = seg_len[i];
        }
    }

    BlindObservables evaluate() {
        const size_t n = pos.size();
        const double inv_4pi = 0.25 / M_PI;

        #pragma omp parallel for
        for (size_t i = 0; i < n; ++i) {
            Vec3 dX_f = pos[next_idx[i]] - pos[i];
            Vec3 dX_b = pos[i] - pos[prev_idx[i]];
            Vec3 dX_c = pos[next_idx[i]] - pos[prev_idx[i]];
            double ell_f = dX_f.norm();
            double ell_b = dX_b.norm();
            seg_len[i] = ell_f;
            Vec3 T_f = dX_f * (1.0 / (ell_f + 1e-15));
            Vec3 T_b = dX_b * (1.0 / (ell_b + 1e-15));
            tangent[i] = dX_c * (1.0 / (dX_c.norm() + 1e-15));
            curvature[i] = (T_f - T_b).norm() / (0.5 * (ell_f + ell_b) + 1e-15);
            double stretch = std::clamp(seg_len_init[i] / (ell_f + 1e-15), 0.35, 2.5);
            core_radius[i] = a0_base * std::sqrt(stretch);
        }

        double total_L = 0.0, total_V = 0.0, global_d_min = 1e9;
        double total_W = 0.0, total_E = 0.0, total_B = 0.0, total_v2 = 0.0, max_v = 0.0;
        double Px = 0.0, Py = 0.0, Pz = 0.0;
        double Mx = 0.0, My = 0.0, Mz = 0.0;

        #pragma omp parallel for reduction(+:total_L,total_V,total_W,total_E,total_B,total_v2,Px,Py,Pz,Mx,My,Mz) \
                                 reduction(min:global_d_min) reduction(max:max_v)
        for (size_t i = 0; i < n; ++i) {
            Vec3 xi = pos[i];
            Vec3 ti = tangent[i];
            int ci = comp_id[i], ai = arc_idx[i], csize = comp_size[i];
            double a_i = core_radius[i], ell_i = seg_len[i];

            Vec3 v_bs{0.0, 0.0, 0.0}, f_bar{0.0, 0.0, 0.0};
            double local_min = 1e9, loc_W = 0.0, loc_E = 0.0;

            for (size_t j = 0; j < n; ++j) {
                if (i == j) continue;
                int jnxt = next_idx[j];
                Vec3 xj0 = pos[j], xj1 = pos[jnxt];
                double a_j = core_radius[j], ell_j = seg_len[j];
                double a_eff2 = 0.5 * mu_core * mu_core * (a_i * a_i + a_j * a_j);

                Vec3 r0 = xi - xj0, r1 = xi - xj1;
                double R0 = std::sqrt(r0.norm2() + a_eff2);
                double R1 = std::sqrt(r1.norm2() + a_eff2);
                Vec3 cross_r = r0.cross(r1);
                double denom = R0 * R1 * (R0 * R1 + r0.dot(r1)) + a_eff2 * ell_j * ell_j + 1e-24;
                v_bs += cross_r * (gamma * inv_4pi * (R0 + R1) / denom);

                Vec3 xm_j = (xj0 + xj1) * 0.5;
                Vec3 rij = xi - xm_j;
                double r_dist = rij.norm();

                if (r_dist > 1e-9) {
                    loc_W += (ti.cross(tangent[j]).dot(rij) * ell_i * ell_j) / (r_dist * r_dist * r_dist);
                    loc_E += (ti.dot(tangent[j]) * ell_i * ell_j) / std::sqrt(r_dist * r_dist + a_eff2);
                }

                bool is_nonlocal = true;
                if (ci == comp_id[j]) {
                    int diff = std::abs(ai - arc_idx[j]);
                    int arc_steps = std::min(diff, csize - diff);
                    if (arc_steps * ell_i < 2.2 * d_cut) is_nonlocal = false;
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
            Vec3 v_tan_reg = ti * (0.15 * (ell_i - seg_len[prev_idx[i]]));
            Vec3 v_tot = v_perp + v_tan_reg;
            vel[i] = v_tot;

            double v_mag = v_tot.norm();
            total_L += ell_i;
            total_V += M_PI * a_i * a_i * ell_i;
            global_d_min = std::min(global_d_min, local_min);
            total_W += loc_W * inv_4pi;
            total_E += 0.5 * rho_f * gamma * gamma * loc_E * inv_4pi;
            total_B += curvature[i] * curvature[i] * ell_i;
            total_v2 += v_mag * v_mag * ell_i;
            max_v = std::max(max_v, v_mag);

            Vec3 x_cross_t = xi.cross(ti) * ell_i;
            Vec3 dP = x_cross_t * (0.5 * rho_f * gamma);
            Vec3 dM = xi.cross(x_cross_t) * ((1.0 / 3.0) * rho_f * gamma);
            Px += dP.x; Py += dP.y; Pz += dP.z;
            Mx += dM.x; My += dM.y; Mz += dM.z;
        }

        double P_norm = std::sqrt(Px * Px + Py * Py + Pz * Pz);
        double M_norm = std::sqrt(Mx * Mx + My * My + Mz * Mz);
        double u_rms = std::sqrt(total_v2 / std::max(total_L, 1e-15));

        BlindObservables obs;
        obs.L = total_L;
        obs.V_tube = total_V;
        obs.Lambda = total_L / a0_base;
        obs.d_min = global_d_min;
        obs.safety = global_d_min / d_barrier;
        obs.I_Gauss = total_W;
        obs.E_kin = total_E;
        obs.E_star_L = total_E / (rho_f * gamma * gamma * total_L);
        obs.Xi_E_vol = total_E / (rho_f * gamma * gamma * std::cbrt(total_V));
        obs.P_norm = P_norm;
        obs.P_star = P_norm / (rho_f * gamma * total_L * total_L);
        obs.M_norm = M_norm;
        obs.M_star = M_norm / (rho_f * gamma * total_L * total_L * total_L);
        obs.B_bending_star = total_B * total_L;
        obs.u_rms_star = u_rms * total_L / gamma;
        obs.dispersion_ratio = total_E / std::max(P_norm * u_rms, 1e-15);
        obs.max_vel = max_v;
        return obs;
    }
};

int main() {
    BlindVortexEngine sim;
    std::cout << std::fixed << std::setprecision(6);

    sim.import_xyz_files({"knots/RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz"});
    auto o23 = sim.evaluate();

    sim.import_xyz_files({
        "knots/RUBAN_v036_T_3_6_B0200_N1024_nominal1.xyz",
        "knots/RUBAN_v036_T_3_6_B0200_N1024_nominal2.xyz",
        "knots/RUBAN_v036_T_3_6_B0200_N1024_nominal3.xyz"
    });
    auto o36 = sim.evaluate();

    std::cout << "=== BLIND AB-INITIO OBSERVABLES (Gamma = 1, rho_f = 1) ===\n";
    std::cout << "Observable                  | T(2,3) Trefoil | T(3,6) 3-Link  | Ratio T(3,6)/T(2,3)\n";
    std::cout << "----------------------------+----------------+----------------+--------------------\n";
    std::cout << "Total Length L              | " << std::setw(14) << o23.L << " | " << std::setw(14) << o36.L << " | " << o36.L / o23.L << "\n";
    std::cout << "Ropelength Lambda = L/a_0   | " << std::setw(14) << o23.Lambda << " | " << std::setw(14) << o36.Lambda << " | " << o36.Lambda / o23.Lambda << "\n";
    std::cout << "Kinetic Energy E_kin        | " << std::setw(14) << o23.E_kin << " | " << std::setw(14) << o36.E_kin << " | " << o36.E_kin / o23.E_kin << "\n";
    std::cout << "Specific Energy E* = E/L    | " << std::setw(14) << o23.E_star_L << " | " << std::setw(14) << o36.E_star_L << " | " << o36.E_star_L / o23.E_star_L << "\n";
    std::cout << "Vol-Norm Energy Xi_E        | " << std::setw(14) << o23.Xi_E_vol << " | " << std::setw(14) << o36.Xi_E_vol << " | " << o36.Xi_E_vol / o23.Xi_E_vol << "\n";
    std::cout << "Lamb Impulse |P|            | " << std::setw(14) << o23.P_norm << " | " << std::setw(14) << o36.P_norm << " | " << o36.P_norm / o23.P_norm << "\n";
    std::cout << "Dimless Impulse |P*|        | " << std::setw(14) << o23.P_star << " | " << std::setw(14) << o36.P_star << " | " << o36.P_star / o23.P_star << "\n";
    std::cout << "Angular Impulse |M|         | " << std::setw(14) << o23.M_norm << " | " << std::setw(14) << o36.M_norm << " | " << o36.M_norm / o23.M_norm << "\n";
    std::cout << "Dimless Bending B*          | " << std::setw(14) << o23.B_bending_star << " | " << std::setw(14) << o36.B_bending_star << " | " << o36.B_bending_star / o23.B_bending_star << "\n";
    std::cout << "Dimless RMS Vel u_rms*      | " << std::setw(14) << o23.u_rms_star << " | " << std::setw(14) << o36.u_rms_star << " | " << o36.u_rms_star / o23.u_rms_star << "\n";
    std::cout << "Dispersion E/(|P|*u_rms)    | " << std::setw(14) << o23.dispersion_ratio << " | " << std::setw(14) << o36.dispersion_ratio << " | " << o36.dispersion_ratio / o23.dispersion_ratio << "\n";
    std::cout << "Gauss Invariant I_Gauss     | " << std::setw(14) << o23.I_Gauss << " | " << std::setw(14) << o36.I_Gauss << " | " << o36.I_Gauss / o23.I_Gauss << "\n";
    return 0;
}
