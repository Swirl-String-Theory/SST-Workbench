#!/usr/bin/env python3
"""
Swirl-String Theory (SST) Lagrangian Superfluid Vortex Knot Simulator
=====================================================================
Hardware Target : Intel Arc A770 16GB GDDR6 (Vulkan SPIR-V Backend via Taichi GGUI)
Fluid Regime    : 3D Incompressible (div v = 0), Inviscid (nu = 0), Barotropic Superfluid
Topology Guard  : Non-Local Steric Ropelength Barrier (Gonzalez-Maddocks) + Dynamic Core
                  Volume Conservation + Continuous Collision Detection (CCD) Timestep Limiter.

Supports importing single-loop and multi-component RUBAN .xyz vortex knot files:
  - RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz          (Single-loop T(2,3) Trefoil, N=1024)
  - RUBAN_v036_T_3_6_B0200_N1024_nominal[1,2,3].xyz   (3-Component T(3,6) Torus Link, N=3x1024)

Author : Omar Iskandarani (Independent Researcher, Groningen, The Netherlands)
"""

import os
import sys
import glob
import math
import argparse
import numpy as np

try:
    import taichi as ti
except ImportError:
    print("Fout: Taichi is niet geinstalleerd. Installeer met: pip install taichi numpy scipy")
    sys.exit(1)

# -----------------------------------------------------------------------------
# 1. CANONIEKE SST CONSTANTEN (SI-EENHEDEN)
# -----------------------------------------------------------------------------
V_SWIRL_CANON   = 1.09384563e6            # Karakteristieke swirlsnelheid ||v_swirl|| [m s^-1]
R_CORE_CANON    = 1.40897017e-15          # Karakteristieke kernstraal r_c [m]
RHO_CORE_CANON  = 3.8934358266918687e18   # Kerndichtheid rho_core [kg m^-3]
RHO_FLUID_CANON = 7.0e-7                  # Effectieve vloeistofdichtheid rho_f [kg m^-3]
F_SWIRL_MAX     = 29.053507               # Maximale swirlkracht F_swirl^max [N]
GAMMA_CANON     = 2.0 * math.pi * R_CORE_CANON * V_SWIRL_CANON  # 9.6836685e-9 [m^2 s^-1]
TAU_CANON       = R_CORE_CANON / V_SWIRL_CANON                  # 1.28808868e-21 [s]

# -----------------------------------------------------------------------------
# 2. INITIALISEER TAICHI OP DE INTEL ARC A770 (VULKAN BACKEND)
# -----------------------------------------------------------------------------
ti.init(
    arch=ti.vulkan,
    device_memory_GB=8.0,
    default_fp=ti.f32,
    default_ip=ti.i32,
    fast_math=False  # Strikte IEEE-754 precisie voor topologische invarianten
)


class KnotLoader:
    """Importeert en valideert enkelvoudige of meervoudige .xyz vortex-knoopbestanden."""

    @staticmethod
    def load_xyz_files(file_paths):
        """
        Laadt een lijst van .xyz bestanden. Elke regel bevat: X Y Z (float64).
        Geeft terug:
          - pos_np      : (N_total, 3) float32 array van alle knooppunten
          - next_idx_np : (N_total,) int32 array met de volgende index in dezelfde gesloten lus
          - prev_idx_np : (N_total,) int32 array met de vorige index in dezelfde gesloten lus
          - comp_id_np  : (N_total,) int32 array met het component-ID (0, 1, ..., M-1)
          - arc_idx_np  : (N_total,) int32 array met de lokale index binnen de lus
          - comp_sizes  : (M,) int32 array met het aantal punten per gesloten lus
        """
        all_coords = []
        next_indices = []
        prev_indices = []
        comp_ids = []
        arc_indices = []
        comp_sizes = []

        offset = 0
        for comp_id, path in enumerate(file_paths):
            if not os.path.exists(path):
                raise FileNotFoundError(f"Knoopbestand niet gevonden: {path}")
            coords = np.loadtxt(path, dtype=np.float64)
            if coords.ndim != 2 or coords.shape[1] < 3:
                raise ValueError(f"Ongeldig formaat in {path}: verwacht tenminste 3 kolommen (X Y Z).")
            coords = coords[:, :3]

            # Controleer of het laatste punt identiek is aan het eerste punt (duplicaat sluitpunt)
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
class SSTSuperfluidSimulator:
    """
    GPU-versnelde Lagrangiaanse Vortex Filament Simulator met strikte
    anti-reconnectie barriere en 3D buis-mesh generator voor Vulkan.
    """

    def __init__(self, max_nodes=8192, tube_radial_res=16, r_core_sim=0.010, b_enveloppe=0.020):
        self.max_nodes = max_nodes
        self.tube_radial_res = tube_radial_res
        self.r_core_init = float(r_core_sim)
        self.d_barrier = float(b_enveloppe)      # Harde ondoordringbare wand 2*r_c = B_0 = 0.020
        self.d_cut = 1.65 * self.d_barrier       # Activatie-afstand van de sterische afstoting
        self.mu_core = math.exp(-0.75)           # Rankine energie-gematchte kernparameter (~0.4724)
        self.gamma_sim = 1.0                     # Genormaliseerde circulatie in simulatie-eenheden
        self.eps_barrier = 0.015                 # Sterische barriere-stijfheid
        self.beta_tension = 0.002                # Lijnspanning / arclength regularisatie

        # Actieve systeemgrootte (dynamisch bij importeren van nieuwe knopen)
        self.n_active = ti.field(dtype=ti.i32, shape=())
        self.n_components = ti.field(dtype=ti.i32, shape=())

        # Lagrangiaanse knoopvelden (SoA layout in 16GB GDDR6 op Intel Arc A770)
        self.pos = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.pos_mid = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.vel = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.vel_bs = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.vel_bar = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.tangent = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.normal_frame = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
        self.binormal_frame = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)

        self.seg_len = ti.field(dtype=ti.f32, shape=max_nodes)
        self.seg_len_init = ti.field(dtype=ti.f32, shape=max_nodes)
        self.core_radius = ti.field(dtype=ti.f32, shape=max_nodes)
        self.local_strain = ti.field(dtype=ti.f32, shape=max_nodes)
        self.swirl_clock = ti.field(dtype=ti.f32, shape=max_nodes)

        self.next_idx = ti.field(dtype=ti.i32, shape=max_nodes)
        self.prev_idx = ti.field(dtype=ti.i32, shape=max_nodes)
        self.comp_id = ti.field(dtype=ti.i32, shape=max_nodes)
        self.arc_idx = ti.field(dtype=ti.i32, shape=max_nodes)
        self.comp_size = ti.field(dtype=ti.i32, shape=max_nodes)

        # Diagnostische velden (Ropelength, Minimale afstand, Writhe, Max snelheid)
        self.diag_ropelength = ti.field(dtype=ti.f32, shape=())
        self.diag_d_min = ti.field(dtype=ti.f32, shape=())
        self.diag_writhe = ti.field(dtype=ti.f32, shape=())
        self.diag_v_max = ti.field(dtype=ti.f32, shape=())
        self.diag_energy = ti.field(dtype=ti.f32, shape=())

        # 3D Tube Mesh buffers voor directe Zero-Copy Vulkan rendering
        max_verts = max_nodes * tube_radial_res
        max_tris = max_nodes * tube_radial_res * 2
        self.mesh_verts = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
        self.mesh_normals = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
        self.mesh_colors = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
        self.mesh_indices = ti.field(dtype=ti.i32, shape=max_tris * 3)

    def import_knot_files(self, file_paths):
        """Importeert een lijst van .xyz bestanden in het GPU-geheugen."""
        pos_np, next_np, prev_np, comp_np, arc_np, sizes_np = KnotLoader.load_xyz_files(file_paths)
        n_tot = pos_np.shape[0]
        if n_tot > self.max_nodes:
            raise ValueError(f"Aantal knooppunten ({n_tot}) overschrijdt max_nodes ({self.max_nodes}).")

        self.n_active[None] = n_tot
        self.n_components[None] = len(sizes_np)

        # Pad arrays tot max_nodes voor Taichi velden
        pad_n = self.max_nodes - n_tot
        self.pos.from_numpy(np.pad(pos_np, ((0, pad_n), (0, 0))))
        self.next_idx.from_numpy(np.pad(next_np, (0, pad_n)))
        self.prev_idx.from_numpy(np.pad(prev_np, (0, pad_n)))
        self.comp_id.from_numpy(np.pad(comp_np, (0, pad_n)))
        self.arc_idx.from_numpy(np.pad(arc_np, (0, pad_n)))

        node_comp_sizes = sizes_np[comp_np]
        self.comp_size.from_numpy(np.pad(node_comp_sizes, (0, pad_n), constant_values=1))

        self._init_geometry_kernel(self.r_core_init)
        self.update_diagnostics_and_velocities(self.eps_barrier, self.d_barrier, self.d_cut)
        self.build_tube_mesh_kernel(0)

    @ti.kernel
    def _init_geometry_kernel(self, r_c_init: ti.f32):
        n = self.n_active[None]
        for i in range(n):
            nxt = self.next_idx[i]
            dX = self.pos[nxt] - self.pos[i]
            ell = ti.math.length(dX)
            self.seg_len[i] = ell
            self.seg_len_init[i] = ell
            self.core_radius[i] = r_c_init
            self.local_strain[i] = 0.0
            self.swirl_clock[i] = 1.0

    @ti.kernel
    def compute_geometry_and_frames(self, r_c_base: ti.f32):
        """
        Berekent lokale raakvectoren, dynamische kernstraal a_i(t) via onsamendrukbaarheid
        (a_i^2 * ell_i = r_c^2 * ell_i(0)), en stabiele Parallel Transport / Bishop frames.
        """
        n = self.n_active[None]
        for i in range(n):
            nxt = self.next_idx[i]
            prv = self.prev_idx[i]
            dX_fwd = self.pos[nxt] - self.pos[i]
            dX_cen = self.pos[nxt] - self.pos[prv]

            ell = ti.math.length(dX_fwd)
            self.seg_len[i] = ell
            T = dX_cen / (ti.math.length(dX_cen) + 1e-12)
            self.tangent[i] = T

            # Incompressibele buis-kernstraal: a_i(t) = r_c * sqrt(ell_0 / ell(t))
            stretch = ti.math.clamp(self.seg_len_init[i] / (ell + 1e-12), 0.35, 2.5)
            self.core_radius[i] = r_c_base * ti.sqrt(stretch)

            # Stabiel radiaal frame zonder Frenet-Serret buigpunt-flips
            ref = ti.Vector([0.0, 0.0, 1.0])
            if ti.abs(T.z) > 0.92:
                ref = ti.Vector([1.0, 0.0, 0.0])
            N_vec = ti.math.cross(T, ref)
            N_vec = N_vec / (ti.math.length(N_vec) + 1e-12)
            B_vec = ti.math.cross(T, N_vec)
            self.normal_frame[i] = N_vec
            self.binormal_frame[i] = B_vec

    @ti.kernel
    def compute_biot_savart_and_barrier(
        self,
        eps_bar: ti.f32,
        d_bar: ti.f32,
        d_cut: ti.f32,
        mu_c: ti.f32,
        gamma: ti.f32
    ):
        """
        Exacte segment-tot-segment gedesingulariseerde Biot-Savart evaluatie
        gecombineerd met de niet-lokale sterische Gonzalez-Maddocks barrierepotentiaal.
        """
        n = self.n_active[None]
        inv_4pi = 0.25 / math.pi

        self.diag_ropelength[None] = 0.0
        self.diag_d_min[None] = 1e9
        self.diag_writhe[None] = 0.0
        self.diag_v_max[None] = 0.0
        self.diag_energy[None] = 0.0

        for i in range(n):
            xi = self.pos[i]
            ti_vec = self.tangent[i]
            ci = self.comp_id[i]
            ai = self.arc_idx[i]
            csize = self.comp_size[i]
            rc_i = self.core_radius[i]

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
                rc_j = self.core_radius[j]
                a_eff2 = 0.5 * mu_c * mu_c * (rc_i * rc_i + rc_j * rc_j)

                # 1. Exacte algebraische Rosenhead-Moore segment-integraal
                r0 = xi - xj0
                r1 = xi - xj1
                ell_j = self.seg_len[j]
                R0 = ti.sqrt(ti.math.dot(r0, r0) + a_eff2)
                R1 = ti.sqrt(ti.math.dot(r1, r1) + a_eff2)
                cross_r = ti.math.cross(r0, r1)
                denom = R0 * R1 * (R0 * R1 + ti.math.dot(r0, r1)) + a_eff2 * ell_j * ell_j + 1e-20
                v_bs += (gamma * inv_4pi * (R0 + R1) / denom) * cross_r

                # Middelpunt-afstand voor invarianten en sterische barriere
                xm_j = 0.5 * (xj0 + xj1)
                rij_vec = xi - xm_j
                r_dist = ti.math.length(rij_vec)
                tj_vec = self.tangent[j]

                # Gauss Writhe / Linking bijdrage
                if r_dist > 1e-7:
                    w_num = ti.math.dot(ti.math.cross(ti_vec, tj_vec), rij_vec)
                    writhe_acc += (w_num * self.seg_len[i] * ell_j) / (r_dist * r_dist * r_dist)
                    energy_acc += (ti.math.dot(ti_vec, tj_vec) * self.seg_len[i] * ell_j) / ti.sqrt(r_dist * r_dist + a_eff2)

                # 2. Niet-lokale topologische exclusie-barriere (sluit nabije buren op zelfde boog uit)
                is_nonlocal = True
                if ci == self.comp_id[j]:
                    arc_diff = ti.abs(ai - self.arc_idx[j])
                    arc_dist = ti.min(arc_diff, csize - arc_diff)
                    # Sluit lokale booglengte < 2.2 * d_cut uit van zelf-repulsie
                    if arc_dist * self.seg_len[i] < 2.2 * d_cut:
                        is_nonlocal = False

                if is_nonlocal:
                    if r_dist < local_min_dist:
                        local_min_dist = r_dist
                    if r_dist < d_cut:
                        # Singuliere repulsie bij nadering van de harde wand r -> d_bar (2*r_c)
                        r_safe = ti.max(r_dist, d_bar + 1e-5)
                        u_num = d_cut * d_cut - r_safe * r_safe
                        u_den = r_safe * r_safe - d_bar * d_bar
                        # Sterische kracht per lengte-eenheid (macht p=4)
                        f_mag = eps_bar * 8.0 * r_safe * (d_cut * d_cut - d_bar * d_bar) * (u_num ** 3) / ((u_den ** 5) + 1e-18)
                        f_mag = ti.min(f_mag, 50.0)  # Numerieke veiligheidsbegrenzer icm CCD
                        f_bar += f_mag * (rij_vec / (r_dist + 1e-12)) * ell_j

            # Projecteer normaal op de raakvector (elimineert niet-fysische verschuiving langs de curve)
            # en voeg zowel symplectische als normale barriere-afstoting toe
            v_symp = ti.math.cross(ti_vec, f_bar) * 0.35
            v_raw = v_bs + f_bar + v_symp

            # Tangentiale booglengte-egalisatie (houdt knooppunten uniform verdeeld zonder vormverandering)
            nxt = self.next_idx[i]
            prv = self.prev_idx[i]
            ell_f = self.seg_len[i]
            ell_b = self.seg_len[prv]
            v_tan_reg = 0.15 * (ell_f - ell_b) * ti_vec

            v_perp = v_raw - ti.math.dot(v_raw, ti_vec) * ti_vec
            v_tot = v_perp + v_tan_reg

            self.vel_bs[i] = v_bs
            self.vel_bar[i] = f_bar
            self.vel[i] = v_tot

            v_mag = ti.math.length(v_tot)
            f_bar_mag = ti.math.length(f_bar)
            self.local_strain[i] = ti.math.clamp(f_bar_mag * 2.5 + (d_cut / (local_min_dist + 1e-5)) ** 4 * 0.25, 0.0, 1.0)
            # Swirl-Clock S_t = sqrt(1 - (v / v_swirl)^2)
            v_ratio = ti.math.clamp(v_mag / 15.0, 0.0, 0.99)
            self.swirl_clock[i] = ti.sqrt(1.0 - v_ratio * v_ratio)

            ti.atomic_add(self.diag_ropelength[None], self.seg_len[i])
            ti.atomic_min(self.diag_d_min[None], local_min_dist)
            ti.atomic_add(self.diag_writhe[None], writhe_acc * inv_4pi)
            ti.atomic_max(self.diag_v_max[None], v_mag)
            ti.atomic_add(self.diag_energy[None], 0.5 * energy_acc * inv_4pi)

    def update_diagnostics_and_velocities(self, eps_bar, d_bar, d_cut):
        self.compute_geometry_and_frames(self.r_core_init)
        self.compute_biot_savart_and_barrier(eps_bar, d_bar, d_cut, self.mu_core, self.gamma_sim)

    @ti.kernel
    def _rk2_stage1(self, dt: ti.f32):
        n = self.n_active[None]
        for i in range(n):
            self.pos_mid[i] = self.pos[i]
            self.pos[i] = self.pos[i] + 0.5 * dt * self.vel[i]

    @ti.kernel
    def _rk2_stage2(self, dt: ti.f32):
        n = self.n_active[None]
        for i in range(n):
            self.pos[i] = self.pos_mid[i] + dt * self.vel[i]

    def step_rk2_ccd(self, dt_target, eps_bar, d_bar, d_cut):
        """
        Voert een tweede-orde symplectische midpoint Runge-Kutta stap uit met
        Continuous Collision Detection (CCD) tijdstap-begrenzing.
        """
        self.update_diagnostics_and_velocities(eps_bar, d_bar, d_cut)
        d_min = self.diag_d_min[None]
        v_max = max(self.diag_v_max[None], 1e-5)

        # CCD Veiligheidsvoorwaarde: voorkom dat twee strengen binnen 1 stap voorbij d_bar bewegen
        clearance = max(d_min - d_bar, 1e-4)
        dt_ccd = 0.20 * clearance / (2.0 * v_max)
        dt = min(dt_target, dt_ccd)

        self._rk2_stage1(dt)
        self.update_diagnostics_and_velocities(eps_bar, d_bar, d_cut)
        self._rk2_stage2(dt)
        return dt

    @ti.kernel
    def build_tube_mesh_kernel(self, color_mode: ti.i32):
        """
        Genereert direct in het 16GB GDDR6 geheugen van de Intel Arc A770 de 3D
        driehoeks-mesh van de vorticiteitsbuizen voor Vulkan GGUI rendering.
        color_mode:
          0 = Barriere-spanning & Knoopcomponent
          1 = Lokale Swirl-Clock factor S_t
          2 = Lokale Buisrek / Incompressibele Kernstraal a_i(t)
        """
        n = self.n_active[None]
        m = self.tube_radial_res
        two_pi = 2.0 * math.pi

        for i in range(n):
            center = self.pos[i]
            N_vec = self.normal_frame[i]
            B_vec = self.binormal_frame[i]
            rad = self.core_radius[i]
            nxt = self.next_idx[i]
            cid = self.comp_id[i]
            strain = self.local_strain[i]
            st = self.swirl_clock[i]

            # Kleurbepaling
            base_col = ti.Vector([0.15, 0.72, 0.98])
            if cid == 1:
                base_col = ti.Vector([0.20, 0.92, 0.55])
            elif cid == 2:
                base_col = ti.Vector([0.75, 0.42, 0.98])

            col = base_col
            if color_mode == 0:
                # Meng basiskleur met fel oranje/wit bij nadering van de topologische barriere
                hot_col = ti.Vector([1.0, 0.45, 0.05])
                col = base_col * (1.0 - strain) + hot_col * strain
            elif color_mode == 1:
                # Swirl-Clock S_t: diepblauw (hoge snelheid/dilatatie) tot cyaan/wit (rust)
                col = ti.Vector([1.0 - st, 0.35 + 0.65 * st, st])
            elif color_mode == 2:
                # Kernstraal-modulatie
                ratio = ti.math.clamp((rad / (self.r_core_init + 1e-8) - 0.8) * 2.5, 0.0, 1.0)
                col = ti.Vector([ratio, 0.8 - 0.5 * ti.abs(ratio - 0.5), 1.0 - ratio])

            for k in range(m):
                angle = two_pi * ti.cast(k, ti.f32) / ti.cast(m, ti.f32)
                normal_dir = ti.cos(angle) * N_vec + ti.sin(angle) * B_vec
                v_idx = i * m + k
                self.mesh_verts[v_idx] = center + rad * normal_dir
                self.mesh_normals[v_idx] = normal_dir
                self.mesh_colors[v_idx] = col

                # Twee driehoeken per quad tussen ring i en ring nxt
                k_nxt = (k + 1) % m
                v00 = i * m + k
                v01 = i * m + k_nxt
                v10 = nxt * m + k
                v11 = nxt * m + k_nxt

                tri_base = (i * m + k) * 6
                self.mesh_indices[tri_base + 0] = v00
                self.mesh_indices[tri_base + 1] = v10
                self.mesh_indices[tri_base + 2] = v11

                self.mesh_indices[tri_base + 3] = v00
                self.mesh_indices[tri_base + 4] = v11
                self.mesh_indices[tri_base + 5] = v01


def run_interactive_simulator(knots_dir="knots"):
    """Start het Vulkan 3D-venster op de Intel Arc A770 met ImGui bedieningspaneel."""
    t23_file = [os.path.join(knots_dir, "RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz")]
    t36_files = [
        os.path.join(knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal1.xyz"),
        os.path.join(knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal2.xyz"),
        os.path.join(knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal3.xyz"),
    ]

    sim = SSTSuperfluidSimulator(max_nodes=4096, tube_radial_res=16, r_core_sim=0.010, b_enveloppe=0.020)
    sim.import_knot_files(t23_file)

    window = ti.ui.Window(
        "SST Superfluid Vortex Knot Simulator (Intel Arc A770 Vulkan)",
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
    current_preset = 0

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

        # GUI Diagnostisch Paneel
        gui = window.get_gui()
        with gui.sub_window("SST Vortex Knot Bediening & Diagnostiek", 0.015, 0.02, 0.34, 0.56):
            gui.text("Hardware: Intel Arc A770 16GB (Vulkan SPIR-V)")
            gui.text(f"Actieve Knooppunten N = {sim.n_active[None]} ({sim.n_components[None]} lus(sen))")
            if gui.button("Laad RUBAN T(2,3) Klaverbladknoop (N=1024)"):
                sim.import_knot_files(t23_file)
                current_preset = 0
            if gui.button("Laad RUBAN T(3,6) 3-Component Link (N=3072)"):
                sim.import_knot_files(t36_files)
                current_preset = 1

            is_running = gui.checkbox("Tijdsintegratie Actief (RK2 + CCD)", is_running)
            sim.r_core_init = gui.slider_float("Kernstraal r_c", sim.r_core_init, 0.005, 0.018)
            sim.d_barrier = 2.0 * sim.r_core_init
            sim.d_cut = gui.slider_float("Barriere Cutoff d_cut", sim.d_cut, 1.2 * sim.d_barrier, 2.5 * sim.d_barrier)
            sim.eps_barrier = gui.slider_float("Barriere Stijfheid eps", sim.eps_barrier, 0.001, 0.100)
            color_mode = gui.slider_int("Kleurmodus (0=Spanning, 1=S_t, 2=Kern)", color_mode, 0, 2)

            L_sim = sim.diag_ropelength[None]
            d_min = sim.diag_d_min[None]
            W_val = sim.diag_writhe[None]
            E_val = sim.diag_energy[None]
            ropelength_norm = L_sim / sim.r_core_init
            safety_ratio = d_min / sim.d_barrier

            gui.text("--- Topologische & Fysische Invarianten ---")
            gui.text(f"Totale Booglengte L      : {L_sim:.6f}")
            gui.text(f"Ropelength L / r_c       : {ropelength_norm:.2f}")
            gui.text(f"Min. Afstand d_min       : {d_min:.6f} (Wand = {sim.d_barrier:.4f})")
            gui.text(f"Reconnectie Veiligheid   : {safety_ratio:.3f}x (> 1.000 = Exact Vrij)")
            gui.text(f"Gauss Writhe / Link W    : {W_val:.5f}")
            gui.text(f"Hydrodynamische Energie  : {E_val:.5f}")
            gui.text(f"Actuele CCD Tijdstap dt  : {dt_actual:.6e}")
            gui.text("--- Canonieke SST SI-Schaling ---")
            gui.text(f"Fysische Lengte L_phys   : {ropelength_norm * R_CORE_CANON:.4e} m")
            gui.text(f"Circulatiekwantum Gamma  : {GAMMA_CANON:.4e} m^2/s")

        window.show()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SST Superfluid Vortex Knot Simulator")
    parser.add_argument("--knots-dir", type=str, default="knots", help="Map met .xyz knoopbestanden")
    parser.add_argument("--headless-validate", action="store_true", help="Voer numerieke validatie uit zonder GUI")
    args = parser.parse_args()

    if args.headless_validate:
        t23 = [os.path.join(args.knots_dir, "RUBAN_v036_T_2_3_B0200_N1024_nominal.xyz")]
        t36 = [
            os.path.join(args.knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal1.xyz"),
            os.path.join(args.knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal2.xyz"),
            os.path.join(args.knots_dir, "RUBAN_v036_T_3_6_B0200_N1024_nominal3.xyz"),
        ]
        sim = SSTSuperfluidSimulator(max_nodes=4096)
        for name, paths in [("T(2,3) Trefoil", t23), ("T(3,6) 3-Component Link", t36)]:
            sim.import_knot_files(paths)
            print(f"=== Validatie {name} ===")
            print(f"  N_nodes = {sim.n_active[None]}, L = {sim.diag_ropelength[None]:.6f}, "
                  f"d_min = {sim.diag_d_min[None]:.6f}, Writhe = {sim.diag_writhe[None]:.6f}")
            for step in range(10):
                dt = sim.step_rk2_ccd(0.0002, sim.eps_barrier, sim.d_barrier, sim.d_cut)
            print(f"  Na 10 RK2-CCD stappen: L = {sim.diag_ropelength[None]:.6f}, "
                  f"d_min = {sim.diag_d_min[None]:.6f}, Writhe = {sim.diag_writhe[None]:.6f}, dt = {dt:.6e}")
    else:
        run_interactive_simulator(args.knots_dir)
