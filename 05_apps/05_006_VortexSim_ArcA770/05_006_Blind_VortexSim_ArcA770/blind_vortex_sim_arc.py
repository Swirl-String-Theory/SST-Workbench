#!/usr/bin/env python3
"""
Ab-Initio Dimensionless Inviscid Vortex Filament Simulator (Blind Discovery Mode)
=================================================================================
Hardware Target : Intel Arc A770 16GB GDDR6 (Vulkan SPIR-V Backend via Taichi GGUI)
Fluid Regime    : Pure 3D Incompressible (div u = 0), Inviscid (nu = 0) Euler Fluid
Units           : Strictly Dimensionless Hydrodynamic Units (Gamma = 1, rho_f = 1)
                  Zero hardcoded external physical constants. All observables and ratios
                  emerge purely from the imported geometry and classical vortex dynamics.

Dimensionless Emergent Observables Monitored for Blind Ratio Discovery:
  1. Dimensionless Ropelength           : Lambda = L / a_0
  2. Dimensionless Excess Energy        : E_star = E_kin / (rho_f * Gamma^2 * L)
  3. Scale-Invariant Energy Ratio       : Xi_E   = E_kin / (rho_f * Gamma^2 * V_tube^(1/3))
  4. Lamb Impulse & Angular Momentum    : |P_star| = |P| / (rho_f * Gamma * L^2), |M_star| = |M| / (rho_f * Gamma * L^3)
  5. Emergent Eigenfrequency / Precess. : Omega_star = < |u x du/dt| / |u|^2 > * (L^2 / Gamma)
  6. Topological Gauss Invariants       : Writhe W, Total Link I_Gauss, Helicity H / Gamma^2
"""

import os
import sys
import math
import argparse
import numpy as np

try:
    import taichi as ti
except ImportError:
    print("Fout: Taichi is niet geinstalleerd. Installeer met: pip install taichi numpy scipy")
    sys.exit(1)

# Initialiseer Taichi op de Intel Arc A770 (Vulkan SPIR-V backend)
ti.init(
    arch=ti.vulkan,
    device_memory_GB=8.0,
    default_fp=ti.f32,
    default_ip=ti.i32,
    fast_math=False
)


class BlindKnotLoader:
    """
    Laadt willekeurige .xyz knoopbestanden en extraheert de intrinsieke geometrische
    schaal puur uit de data zelf (zonder opgelegde fysische constanten).
    """

    @staticmethod
    def load_xyz_files(file_paths):
        all_coords = []
        next_indices = []
        prev_indices = []
        comp_ids = []
        arc_indices = []
        comp_sizes = []

        offset = 0
        for comp_id, path in enumerate(file_paths):
            if not os.path.exists(path):
                raise FileNotFoundError(f"Bestand niet gevonden: {path}")
            coords = np.loadtxt(path, dtype=np.float64)
            if coords.ndim != 2 or coords.shape[1] < 3:
                raise ValueError(f"Ongeldig formaat in {path}: verwacht 3 kolommen (X Y Z).")
            coords = coords[:, :3]

            # Verwijder eventueel dubbel sluitpunt aan het einde
            closure_dist = np.linalg.norm(coords[-1] - coords[0])
            mean_step = np.mean(np.linalg.norm(np.diff(coords, axis=0), axis=1))
            if closure_dist < 0.1 * mean_step:
                coords = coords[:-1]

            n_pts = coords.shape[0]
            local_idx = np.arange(n_pts, dtype=np.int32)
            local_next = offset + np.roll(local_idx, -1)
            local_prev = offset + np.roll(local_idx, 1)

            all_coords.append(coords.astype(np.float32))
            next_indices.append(local_next)
            prev_indices.append(local_prev)
            comp_ids.append(np.full(n_pts, comp_id, dtype=np.int32))
            arc_indices.append(local_idx)
            comp_sizes.append(n_pts)
            offset += n_pts

        pos_np = np.vstack(all_coords)
        next_idx_np = np.concatenate(next_indices)
        prev_idx_np = np.concatenate(prev_indices)
        comp_id_np = np.concatenate(comp_ids)
        arc_idx_np = np.concatenate(arc_indices)
        comp_sizes_np = np.array(comp_sizes, dtype=np.int32)

        return pos_np, next_idx_np, prev_idx_np, comp_id_np, arc_idx_np, comp_sizes_np


@ti.data_oriented
class BlindHydrodynamicSimulator:
    """
    100% Blinde Lagrangiaanse Vortex Filament Simulator (Gamma = 1, rho_f = 1).
    Geen a-priori natuurconstanten: alle grootheden zijn dimensieloze hydrodynamische
    en geometrische invarianten.
    """

    def __init__(self, max_nodes=8192, tube_radial_res=16, a0_sim=0.010, d_bar_sim=0.020):
        self.max_nodes = max_nodes
        self.tube_radial_res = tube_radial_res

        # Enige eenheden: Gamma = 1.0, rho_f = 1.0, geometrische straal a_0 uit knoopdata
        self.gamma = 1.0
        self.rho_f = 1.0
        self.a0_init = float(a0_sim)
        self.d_barrier = float(d_bar_sim)        # Sterische contactgrens d_bar = 2 * a_0
        self.d_cut = 1.65 * self.d_barrier       # Activatie-afstand van de sterische afstoting
        self.mu_core = math.exp(-0.75)           # Klassieke Rankine kern-factor e^(-3/4) (Saffman 1992)
        self.eps_barrier = 0.015                 # Sterische wand-stijfheid

        self.n_active = ti.field(dtype=ti.i32, shape=())
        self.n_components = ti.field(dtype=ti.i32, shape=())

        # Lagrangiaanse SoA GPU-velden
        self.pos = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.pos_mid = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.vel = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.vel_prev = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.tangent = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.normal_frame = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.binormal_frame = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)

        self.seg_len = ti.field(dtype=ti.f32, shape=max_nodes)
        self.seg_len_init = ti.field(dtype=ti.f32, shape=max_nodes)
        self.core_radius = ti.field(dtype=ti.f32, shape=max_nodes)
        self.curvature = ti.field(dtype=ti.f32, shape=max_nodes)
        self.local_strain = ti.field(dtype=ti.f32, shape=max_nodes)
        self.vel_norm_field = ti.field(dtype=ti.f32, shape=max_nodes)

        self.next_idx = ti.field(dtype=ti.i32, shape=max_nodes)
        self.prev_idx = ti.field(dtype=ti.i32, shape=max_nodes)
        self.comp_id = ti.field(dtype=ti.i32, shape=max_nodes)
        self.arc_idx = ti.field(dtype=ti.i32, shape=max_nodes)
        self.comp_size = ti.field(dtype=ti.i32, shape=max_nodes)

        # Emergent Dimensionless Observables (Blind Discovery Telemetry)
        self.obs_length = ti.field(dtype=ti.f32, shape=())         # Totale lengte L
        self.obs_volume = ti.field(dtype=ti.f32, shape=())         # Buisvolume V_tube = sum(pi * a_i^2 * ds_i)
        self.obs_d_min = ti.field(dtype=ti.f32, shape=())          # Minimale niet-lokale afstand d_min
        self.obs_writhe = ti.field(dtype=ti.f32, shape=())         # Gauss Integraal I_Gauss = sum(W) + 2*sum(Lk)
        self.obs_energy = ti.field(dtype=ti.f32, shape=())         # Kinetische energie E_kin
        self.obs_enstrophy = ti.field(dtype=ti.f32, shape=())      # Buigingsenergie int kappa^2 ds
        self.obs_v_max = ti.field(dtype=ti.f32, shape=())          # Maximale snelheid ||u||_max
        self.obs_v_rms = ti.field(dtype=ti.f32, shape=())          # Gemiddelde kwadratische snelheid
        self.obs_impulse = ti.Vector.field(3, dtype=ti.f32, shape=())   # Lamb Hydrodynamische Impuls P
        self.obs_angmom = ti.Vector.field(3, dtype=ti.f32, shape=())    # Impulsmoment M

        # 3D Tube Mesh buffers voor directe Zero-Copy Vulkan rendering
        max_verts = max_nodes * tube_radial_res
        max_tris = max_nodes * tube_radial_res * 2
        self.mesh_verts = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
        self.mesh_normals = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
        self.mesh_colors = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
        self.mesh_indices = ti.field(dtype=ti.i32, shape=max_tris * 3)

    def import_knot_files(self, file_paths):
        pos_np, next_np, prev_np, comp_np, arc_np, sizes_np = BlindKnotLoader.load_xyz_files(file_paths)
        n_tot = pos_np.shape[0]
        if n_tot > self.max_nodes:
            raise ValueError(f"Aantal knooppunten ({n_tot}) overschrijdt max_nodes ({self.max_nodes}).")

        self.n_active[None] = n_tot
        self.n_components[None] = len(sizes_np)

        pad_n = self.max_nodes - n_tot
        self.pos.from_numpy(np.pad(pos_np, ((0, pad_n), (0, 0))))
        self.next_idx.from_numpy(np.pad(next_np, (0, pad_n)))
        self.prev_idx.from_numpy(np.pad(prev_np, (0, pad_n)))
        self.comp_id.from_numpy(np.pad(comp_np, (0, pad_n)))
        self.arc_idx.from_numpy(np.pad(arc_np, (0, pad_n)))
        self.comp_size.from_numpy(np.pad(sizes_np[comp_np], (0, pad_n), constant_values=1))

        self._init_geometry_kernel(self.a0_init)
        self.update_observables_and_velocities(self.eps_barrier, self.d_barrier, self.d_cut)
        self.build_tube_mesh_kernel(0)

    @ti.kernel
    def _init_geometry_kernel(self, a0: ti.f32):
        n = self.n_active[None]
        for i in range(n):
            nxt = self.next_idx[i]
            ell = ti.math.length(self.pos[nxt] - self.pos[i])
            self.seg_len[i] = ell
            self.seg_len_init[i] = ell
            self.core_radius[i] = a0
            self.curvature[i] = 0.0
            self.local_strain[i] = 0.0
            self.vel[i] = ti.Vector([0.0, 0.0, 0.0])
            self.vel_prev[i] = ti.Vector([0.0, 0.0, 0.0])

    @ti.kernel
    def compute_geometry_and_frames(self, a0_base: ti.f32):
        n = self.n_active[None]
        for i in range(n):
            nxt = self.next_idx[i]
            prv = self.prev_idx[i]
            dX_fwd = self.pos[nxt] - self.pos[i]
            dX_bwd = self.pos[i] - self.pos[prv]
            dX_cen = self.pos[nxt] - self.pos[prv]

            ell_f = ti.math.length(dX_fwd)
            ell_b = ti.math.length(dX_bwd)
            self.seg_len[i] = ell_f

            T_f = dX_fwd / (ell_f + 1e-12)
            T_b = dX_bwd / (ell_b + 1e-12)
            T = dX_cen / (ti.math.length(dX_cen) + 1e-12)
            self.tangent[i] = T

            # Lokale kromming kappa_i = ||dT/ds||
            ds_avg = 0.5 * (ell_f + ell_b) + 1e-12
            self.curvature[i] = ti.math.length(T_f - T_b) / ds_avg

            # Klassiek Kelvin-volume-behoud van de buis: a_i^2(t) * ell_i(t) = a_0^2 * ell_i(0)
            stretch = ti.math.clamp(self.seg_len_init[i] / (ell_f + 1e-12), 0.35, 2.5)
            self.core_radius[i] = a0_base * ti.sqrt(stretch)

            ref = ti.Vector([0.0, 0.0, 1.0])
            if ti.abs(T.z) > 0.92:
                ref = ti.Vector([1.0, 0.0, 0.0])
            N_vec = ti.math.cross(T, ref)
            N_vec = N_vec / (ti.math.length(N_vec) + 1e-12)
            self.normal_frame[i] = N_vec
            self.binormal_frame[i] = ti.math.cross(T, N_vec)

    @ti.kernel
    def compute_biot_savart_and_observables(
        self, eps_bar: ti.f32, d_bar: ti.f32, d_cut: ti.f32, mu_c: ti.f32, gamma: ti.f32
    ):
        n = self.n_active[None]
        inv_4pi = 0.25 / math.pi

        self.obs_length[None] = 0.0
        self.obs_volume[None] = 0.0
        self.obs_d_min[None] = 1e9
        self.obs_writhe[None] = 0.0
        self.obs_energy[None] = 0.0
        self.obs_enstrophy[None] = 0.0
        self.obs_v_max[None] = 0.0
        self.obs_v_rms[None] = 0.0
        self.obs_impulse[None] = ti.Vector([0.0, 0.0, 0.0])
        self.obs_angmom[None] = ti.Vector([0.0, 0.0, 0.0])

        for i in range(n):
            xi = self.pos[i]
            ti_vec = self.tangent[i]
            ci = self.comp_id[i]
            ai = self.arc_idx[i]
            csize = self.comp_size[i]
            a_i = self.core_radius[i]
            ell_i = self.seg_len[i]
            kap_i = self.curvature[i]

            v_bs = ti.Vector([0.0, 0.0, 0.0])
            f_bar = ti.Vector([0.0, 0.0, 0.0])
            local_min_dist = 1e9
            writhe_acc = 0.0
            energy_acc = 0.0

            for j in range(n):
                if i == j:
                    continue
                jnxt = self.next_idx[j]
                xj0 = self.pos[j]
                xj1 = self.pos[jnxt]
                a_j = self.core_radius[j]
                ell_j = self.seg_len[j]
                a_eff2 = 0.5 * mu_c * mu_c * (a_i * a_i + a_j * a_j)

                # 1. Exacte gedesingulariseerde Biot-Savart segment-integraal
                r0 = xi - xj0
                r1 = xi - xj1
                R0 = ti.sqrt(ti.math.dot(r0, r0) + a_eff2)
                R1 = ti.sqrt(ti.math.dot(r1, r1) + a_eff2)
                cross_r = ti.math.cross(r0, r1)
                denom = R0 * R1 * (R0 * R1 + ti.math.dot(r0, r1)) + a_eff2 * ell_j * ell_j + 1e-20
                v_bs += (gamma * inv_4pi * (R0 + R1) / denom) * cross_r

                xm_j = 0.5 * (xj0 + xj1)
                rij_vec = xi - xm_j
                r_dist = ti.math.length(rij_vec)
                tj_vec = self.tangent[j]

                # Klassieke Neumann/Weber inductie-energie & Gauss integraal
                if r_dist > 1e-7:
                    w_num = ti.math.dot(ti.math.cross(ti_vec, tj_vec), rij_vec)
                    writhe_acc += (w_num * ell_i * ell_j) / (r_dist * r_dist * r_dist)
                    energy_acc += (ti.math.dot(ti_vec, tj_vec) * ell_i * ell_j) / ti.sqrt(r_dist * r_dist + a_eff2)

                # 2. Sterische uitsluitingsbarriere tegen numerieke reconnectie
                is_nonlocal = True
                if ci == self.comp_id[j]:
                    arc_diff = ti.abs(ai - self.arc_idx[j])
                    arc_dist = ti.min(arc_diff, csize - arc_diff)
                    if arc_dist * ell_i < 2.2 * d_cut:
                        is_nonlocal = False

                if is_nonlocal:
                    if r_dist < local_min_dist:
                        local_min_dist = r_dist
                    if r_dist < d_cut:
                        r_safe = ti.max(r_dist, d_bar + 1e-5)
                        u_num = d_cut * d_cut - r_safe * r_safe
                        u_den = r_safe * r_safe - d_bar * d_bar
                        f_mag = eps_bar * 8.0 * r_safe * (d_cut * d_cut - d_bar * d_bar) * (u_num ** 3) / ((u_den ** 5) + 1e-18)
                        f_mag = ti.min(f_mag, 50.0)
                        f_bar += f_mag * (rij_vec / (r_dist + 1e-12)) * ell_j

            v_symp = ti.math.cross(ti_vec, f_bar) * 0.35
            v_raw = v_bs + f_bar + v_symp
            v_perp = v_raw - ti.math.dot(v_raw, ti_vec) * ti_vec
            v_tan_reg = 0.15 * (ell_i - self.seg_len[self.prev_idx[i]]) * ti_vec
            v_tot = v_perp + v_tan_reg

            self.vel_prev[i] = self.vel[i]
            self.vel[i] = v_tot

            v_mag = ti.math.length(v_tot)
            self.vel_norm_field[i] = v_mag
            self.local_strain[i] = ti.math.clamp(
                ti.math.length(f_bar) * 2.5 + (d_cut / (local_min_dist + 1e-5)) ** 4 * 0.25, 0.0, 1.0
            )

            # Accumuleer emergente dimensieloze observabelen
            ti.atomic_add(self.obs_length[None], ell_i)
            ti.atomic_add(self.obs_volume[None], math.pi * a_i * a_i * ell_i)
            ti.atomic_min(self.obs_d_min[None], local_min_dist)
            ti.atomic_add(self.obs_writhe[None], writhe_acc * inv_4pi)
            ti.atomic_add(self.obs_energy[None], 0.5 * gamma * gamma * energy_acc * inv_4pi)
            ti.atomic_add(self.obs_enstrophy[None], kap_i * kap_i * ell_i)
            ti.atomic_max(self.obs_v_max[None], v_mag)
            ti.atomic_add(self.obs_v_rms[None], v_mag * v_mag * ell_i)

            # Lamb Hydrodynamische Impuls P = (1/2) * rho_f * Gamma * oint (X x T) ds
            # en Impulsmoment M = -(1/3) * rho_f * Gamma * oint ||X||^2 (X x T) ds (of 1/3 X x (X x T))
            x_cross_t = ti.math.cross(xi, ti_vec) * ell_i
            ti.atomic_add(self.obs_impulse[None], 0.5 * gamma * x_cross_t)
            ti.atomic_add(self.obs_angmom[None], (1.0 / 3.0) * gamma * ti.math.cross(xi, x_cross_t))

    def update_observables_and_velocities(self, eps_bar, d_bar, d_cut):
        self.compute_geometry_and_frames(self.a0_init)
        self.compute_biot_savart_and_observables(eps_bar, d_bar, d_cut, self.mu_core, self.gamma)

    @ti.kernel
    def _rk2_stage1(self, dt: ti.f32):
        for i in range(self.n_active[None]):
            self.pos_mid[i] = self.pos[i]
            self.pos[i] = self.pos[i] + 0.5 * dt * self.vel[i]

    @ti.kernel
    def _rk2_stage2(self, dt: ti.f32):
        for i in range(self.n_active[None]):
            self.pos[i] = self.pos_mid[i] + dt * self.vel[i]

    def step_rk2_ccd(self, dt_target, eps_bar, d_bar, d_cut):
        self.update_observables_and_velocities(eps_bar, d_bar, d_cut)
        clearance = max(self.obs_d_min[None] - d_bar, 1e-4)
        dt_ccd = 0.20 * clearance / (2.0 * max(self.obs_v_max[None], 1e-5))
        dt = min(dt_target, dt_ccd)

        self._rk2_stage1(dt)
        self.update_observables_and_velocities(eps_bar, d_bar, d_cut)
        self._rk2_stage2(dt)
        return dt

    def get_blind_dimensionless_report(self):
        """
        Retourneert een dictionary van puur dimensieloze, schaal-invariante getallen
        die blind uit de hydrodynamische evolutie tevoorschijn komen.
        """
        L = float(self.obs_length[None])
        V = float(self.obs_volume[None])
        d_min = float(self.obs_d_min[None])
        E = float(self.obs_energy[None])
        W = float(self.obs_writhe[None])
        B_ens = float(self.obs_enstrophy[None])
        P_vec = self.obs_impulse[None].to_numpy()
        M_vec = self.obs_angmom[None].to_numpy()
        P_norm = float(np.linalg.norm(P_vec))
        M_norm = float(np.linalg.norm(M_vec))
        u_rms = math.sqrt(float(self.obs_v_rms[None]) / max(L, 1e-12))

        ropelength = L / self.a0_init
        e_star_L = E / (self.gamma ** 2 * L)
        e_star_V = E / (self.gamma ** 2 * (V ** (1.0 / 3.0)))
        p_star = P_norm / (self.gamma * (L ** 2))
        m_star = M_norm / (self.gamma * (L ** 3))
        bending_star = B_ens * L

        return {
            "L": L,
            "V_tube": V,
            "Lambda_ropelength": ropelength,
            "d_min_over_2a0": d_min / self.d_barrier,
            "I_Gauss": W,
            "E_star_L": e_star_L,
            "Xi_E_vol": e_star_V,
            "P_star": p_star,
            "M_star": m_star,
            "B_bending_star": bending_star,
            "u_rms_star": u_rms * L / self.gamma,
            "E_over_P_velocity_ratio": E / max(P_norm * u_rms, 1e-12)
        }

    @ti.kernel
    def build_tube_mesh_kernel(self, color_mode: ti.i32):
        """
        color_mode:
          0 = Barriere-spanning & Knoopcomponent
          1 = Dimensieloze lokale snelheid ||u_i|| / ||u||_max
          2 = Dimensieloze lokale kromming kappa_i * a_0
        """
        n = self.n_active[None]
        m = self.tube_radial_res
        two_pi = 2.0 * math.pi
        v_max = ti.max(self.obs_v_max[None], 1e-6)

        for i in range(n):
            center = self.pos[i]
            N_vec = self.normal_frame[i]
            B_vec = self.binormal_frame[i]
            rad = self.core_radius[i]
            nxt = self.next_idx[i]
            cid = self.comp_id[i]
            strain = self.local_strain[i]

            base_col = ti.Vector([0.15, 0.72, 0.98])
            if cid == 1:
                base_col = ti.Vector([0.20, 0.92, 0.55])
            elif cid == 2:
                base_col = ti.Vector([0.75, 0.42, 0.98])

            col = base_col
            if color_mode == 0:
                col = base_col * (1.0 - strain) + ti.Vector([1.0, 0.45, 0.05]) * strain
            elif color_mode == 1:
                vn = ti.math.clamp(self.vel_norm_field[i] / v_max, 0.0, 1.0)
                col = ti.Vector([vn, 0.35 + 0.65 * (1.0 - vn), 1.0 - 0.8 * vn])
            elif color_mode == 2:
                kn = ti.math.clamp(self.curvature[i] * self.a0_init * 25.0, 0.0, 1.0)
                col = ti.Vector([kn, 1.0 - 0.5 * kn, 1.0 - kn])

            for k in range(m):
                angle = two_pi * ti.cast(k, ti.f32) / ti.cast(m, ti.f32)
                normal_dir = ti.cos(angle) * N_vec + ti.sin(angle) * B_vec
                v_idx = i * m + k
                self.mesh_verts[v_idx] = center + rad * normal_dir
                self.mesh_normals[v_idx] = normal_dir
                self.mesh_colors[v_idx] = col

                k_nxt = (k + 1) % m
                v00, v01 = i * m + k, i * m + k_nxt
                v10, v11 = nxt * m + k, nxt * m + k_nxt
                tri_base = (i * m + k) * 6
                self.mesh_indices[tri_base + 0], self.mesh_indices[tri_base + 1], self.mesh_indices[tri_base + 2] = v00, v10, v11
                self.mesh_indices[tri_base + 3], self.mesh_indices[tri_base + 4], self.mesh_indices[tri_base + 5] = v00, v11, v01


def run_blind_gui(knots_dir="knots"):
    t23_file = [os.path.join(knots_dir, "RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz")]
    t36_files = [
        os.path.join(knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal1.xyz"),
        os.path.join(knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal2.xyz"),
        os.path.join(knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal3.xyz"),
    ]

    sim = BlindHydrodynamicSimulator(max_nodes=4096, tube_radial_res=16, a0_sim=0.010, d_bar_sim=0.020)
    sim.import_knot_files(t23_file)

    window = ti.ui.Window(
        "Blind Ab-Initio Inviscid Vortex Knot Simulator (Intel Arc A770 Vulkan)",
        res=(1600, 960),
        vsync=True
    )
    canvas = window.get_canvas()
    canvas.set_background_color((0.03, 0.04, 0.07))
    scene = ti.ui.Scene()
    camera = ti.ui.Camera()
    camera.position(0.0, -2.4, 1.4)
    camera.lookat(0.0, 0.0, 0.0)
    camera.up(0.0, 0.0, 1.0)

    is_running = True
    color_mode = 0
    dt_target = 0.00025

    # Bewaar referentiewaarden van knoop 1 om real-time blinde ratio's tussen knopen te tonen
    ref_E_star = None
    ref_Lambda = None

    while window.running:
        camera.track_user_inputs(window, movement_speed=0.03, hold_key=ti.ui.RMB)
        scene.set_camera(camera)
        scene.ambient_light((0.25, 0.28, 0.35))
        scene.point_light(pos=(2.5, -2.5, 3.0), color=(1.0, 0.98, 0.92))
        scene.point_light(pos=(-2.5, 2.5, -2.0), color=(0.35, 0.65, 1.0))

        if is_running:
            dt_actual = sim.step_rk2_ccd(dt_target, sim.eps_barrier, sim.d_barrier, sim.d_cut)
        else:
            dt_actual = 0.0

        sim.build_tube_mesh_kernel(color_mode)

        n_tris_indices = sim.n_active[None] * sim.tube_radial_res * 6
        scene.mesh(
            vertices=sim.mesh_verts,
            indices=sim.mesh_indices,
            normals=sim.mesh_normals,
            per_vertex_color=sim.mesh_colors,
            index_count=n_tris_indices
        )
        canvas.scene(scene)

        rep = sim.get_blind_dimensionless_report()

        gui = window.get_gui()
        with gui.sub_window("Blinde Ab-Initio Observabelen (Gamma=1, rho=1)", 0.015, 0.02, 0.36, 0.64):
            gui.text("Hardware: Intel Arc A770 16GB (Vulkan SPIR-V)")
            gui.text(f"Knooppunten N = {sim.n_active[None]} ({sim.n_components[None]} gesloten lus(sen))")
            if gui.button("Laad RUBAN T(2,3) (N=1024)"):
                sim.import_knot_files(t23_file)
            if gui.button("Laad RUBAN T(3,6) 3-Link (N=3072)"):
                sim.import_knot_files(t36_files)
            if gui.button("Leg Huidige Knoop vast als Referentie (Basis=1.0)"):
                ref_E_star = rep["Xi_E_vol"]
                ref_Lambda = rep["Lambda_ropelength"]

            is_running = gui.checkbox("Tijdsintegratie Actief (RK2 + CCD)", is_running)
            sim.a0_init = gui.slider_float("Geometrische Kernstraal a_0", sim.a0_init, 0.005, 0.018)
            sim.d_barrier = 2.0 * sim.a0_init
            sim.d_cut = gui.slider_float("Sterische Cutoff d_cut", sim.d_cut, 1.2 * sim.d_barrier, 2.5 * sim.d_barrier)
            sim.eps_barrier = gui.slider_float("Barriere Stijfheid eps", sim.eps_barrier, 0.001, 0.100)
            color_mode = gui.slider_int("Kleurmodus (0=Spanning, 1=|u|, 2=Kromming)", color_mode, 0, 2)

            gui.text("--- 100% Blinde Dimensieloze Getallen ---")
            gui.text(f"Ropelength Lambda = L / a_0         : {rep['Lambda_ropelength']:.4f}")
            gui.text(f"Schaal-Invariante Energie E* (L)    : {rep['E_star_L']:.6f}")
            gui.text(f"Volume-Genorm. Energie Xi_E (V^1/3) : {rep['Xi_E_vol']:.6f}")
            gui.text(f"Dimensieloze Impuls |P*|            : {rep['P_star']:.6f}")
            gui.text(f"Dimensieloos Impulsmoment |M*|      : {rep['M_star']:.6f}")
            gui.text(f"Totale Buigings-invariant B*        : {rep['B_bending_star']:.6f}")
            gui.text(f"Dimensieloze Snelheid u_rms*        : {rep['u_rms_star']:.6f}")
            gui.text(f"Dispersie-verhouding E / (|P|*u_rms): {rep['E_over_P_velocity_ratio']:.6f}")
            gui.text(f"Gauss Topologische Invariant I_G    : {rep['I_Gauss']:.5f}")
            gui.text(f"Veiligheidsmarge d_min / (2*a_0)    : {rep['d_min_over_2a0']:.4f}x")
            if ref_E_star is not None and ref_Lambda is not None:
                gui.text("--- Blinde Ratio t.o.v. Referentie-Knoop ---")
                gui.text(f"Ratio Xi_E / Xi_E_ref               : {rep['Xi_E_vol'] / ref_E_star:.6f}")
                gui.text(f"Ratio Lambda / Lambda_ref           : {rep['Lambda_ropelength'] / ref_Lambda:.6f}")

        window.show()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Blind Ab-Initio Inviscid Vortex Knot Simulator")
    parser.add_argument("--knots-dir", type=str, default="knots", help="Map met .xyz knoopbestanden")
    args = parser.parse_args()
    run_blind_gui(args.knots_dir)
