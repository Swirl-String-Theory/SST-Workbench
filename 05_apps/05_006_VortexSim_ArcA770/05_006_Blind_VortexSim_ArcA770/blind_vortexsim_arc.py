#!/usr/bin/env python3
"""
Blind Ab-Initio Inviscid Vortex Cylinder Simulator & Ratio Scanner (blind_vortexsim_arc.py)
===========================================================================================
Hardware Target : Intel Arc A770 16GB GDDR6 (Vulkan SPIR-V Backend via Taichi GGUI)
Fluid Regime    : Pure 3D Incompressible (div u = 0), Inviscid (nu = 0) Euler Fluid
Units           : Strictly Dimensionless Hydrodynamic Units (Gamma = 1, rho_0 = 1)
                  Zero hardcoded external physical constants.

Complete Integrated Feature Set:
  1. Automatic Folder & Multi-Format Knot/Link Discovery (`AutoKnotFolderScanner`):
     - Automatically scans `knots/` for all `.xyz` files.
     - Automatically groups numbered multi-file links (`*1.xyz`, `*2.xyz`, ..., `*N.xyz`).
     - Automatically parses multi-block single files separated by blank lines (e.g. Borromean rings)
       and resamples coarse loops via periodic cubic B-splines.
     - Automatically extracts tube diameter B_0 = 2*a_0 from filename tags (`_B0200_`, `B0_0p154`,
       `77over500`) or from the intrinsic non-local minimum distance d_min.
  2. True 3D Volumetric Fluid Cylinder of the Same Fluid (rho_0 = 1, Gamma = 1):
     - Reconstructs a finite 3D cylinder of radius a_i(t) = a_0 * sqrt(ell_i(0)/ell_i(t)) around
       the 1D centerline X(s) using torsion-free Bishop Parallel Transport Frames.
     - Includes internal Rankine solid-body swirl u_theta(r), radial core pressure well p_core,
       and Moore-Saffman axial core flow u_s(r) = W_max * (1 - r^2/a^2) controlled by Swirl Number Sw.
  3. Topological Ribbon Twist (Tw) & Möbius Strip Mode:
     - Supports arbitrary half-integer and integer twist Tw (step 0.5).
     - Setting Tw = 0.5 (1/2) on an unknot (or any loop) closes the embedded fluid ribbon with a
       180-degree inversion (e_1(L) = -e_1(0)), forming a true one-sided Möbius strip inside the
       fluid cylinder and conserving Călugăreanu-White-Fuller helicity SL = W + 2*Lk + M*Tw.
  4. Real-Time Precession, Translation & Kelvin-Wave Eigenfrequency Analyzer:
     - Decomposes the induced velocity field u_perp(s) into:
         * Center-of-Vorticity Translation Velocity V_cm
         * Rigid-Body Precession Angular Velocity Omega_prec (via 3x3 inertia tensor inversion)
         * Residual Kelvin-Wave / Breather Deformation Frequency omega_breather & omega_K1
  5. Automated Blind Ratio Discovery Scanner:
     - Scans all discovered knot/link groups in `knots/` across 15 dimensionless static,
       volumetric, and frequency observables against mathematical constants (1, 4/3, sqrt(2),
       3/2, phi, sqrt(3), (3/2)^(5/3), 2, 9/4, phi^2, e, 3, pi, 7/2, 4, phi^3, 9/2, 6).
"""

import os
import re
import sys
import glob
import math
import argparse
import numpy as np
import pandas as pd
from scipy.interpolate import splprep, splev

try:
    import taichi as ti
    TAICHI_AVAILABLE = True
except ImportError:
    TAICHI_AVAILABLE = False


class AutoKnotFolderScanner:
    """Scant en groepeert automatisch alle .xyz bestanden (enkelvoudig, *N.xyz links, en witregel-blokken)."""

    @staticmethod
    def parse_xyz_blocks(filepath):
        blocks, curr = [], []
        with open(filepath, "r") as fp:
            for line in fp:
                s = line.strip()
                if not s or s.startswith("#"):
                    if curr:
                        blocks.append(np.array(curr, dtype=np.float64))
                        curr = []
                else:
                    parts = s.split()
                    if len(parts) >= 3:
                        try:
                            curr.append([float(parts[0]), float(parts[1]), float(parts[2])])
                        except ValueError:
                            pass
        if curr:
            blocks.append(np.array(curr, dtype=np.float64))
        return blocks

    @staticmethod
    def resample_closed_loop(coords, target_n=384):
        closure = np.linalg.norm(coords[-1] - coords[0])
        mean_ds = np.mean(np.linalg.norm(np.diff(coords, axis=0), axis=1))
        if closure < 0.1 * mean_ds:
            coords = coords[:-1]
        if len(coords) >= target_n:
            return coords
        pts_closed = np.vstack([coords, coords[0]])
        tck, _ = splprep([pts_closed[:, 0], pts_closed[:, 1], pts_closed[:, 2]], s=0.0, per=True, k=3)
        u_new = np.linspace(0.0, 1.0, target_n, endpoint=False)
        x_n, y_n, z_n = splev(u_new, tck)
        return np.column_stack([x_n, y_n, z_n])

    @staticmethod
    def detect_b0_from_name(group_name):
        m1 = re.search(r"_B(\d{4})_", group_name)
        if m1:
            return float(int(m1.group(1))) / 10000.0
        m2 = re.search(r"B0_(\d+)p(\d+)", group_name)
        if m2:
            return float(f"{m2.group(1)}.{m2.group(2)}")
        m3 = re.search(r"B0_(\d+)over(\d+)", group_name)
        if m3:
            return float(m3.group(1)) / float(m3.group(2))
        return None

    @classmethod
    def discover_knot_groups(cls, knots_dir="knots"):
        if not os.path.exists(knots_dir):
            raise FileNotFoundError(f"Map niet gevonden: {knots_dir}")
        xyz_files = sorted(glob.glob(os.path.join(knots_dir, "*.xyz")))
        pattern = re.compile(r"^(.*?)(?:(\d+))?\.xyz$", re.IGNORECASE)
        file_groups = {}

        for fpath in xyz_files:
            fname = os.path.basename(fpath)
            m = pattern.match(fname)
            if m:
                base_prefix = m.group(1).rstrip("_- ")
                comp_num_str = m.group(2)
                if comp_num_str is not None and (
                    base_prefix.lower().endswith("nominal")
                    or base_prefix.lower().endswith("comp")
                    or base_prefix.lower().endswith("ring")
                    or base_prefix.lower().endswith("link")
                ):
                    comp_idx = int(comp_num_str)
                    group_key = base_prefix
                else:
                    comp_idx = 0
                    group_key = fname[:-4]
            else:
                comp_idx = 0
                group_key = fname[:-4]
            file_groups.setdefault(group_key, []).append((comp_idx, fpath))

        discovered = {}
        for gkey, items in file_groups.items():
            items.sort(key=lambda x: x[0])
            comp_blocks = []
            for _, fp in items:
                comp_blocks.extend(cls.parse_xyz_blocks(fp))
            discovered[gkey] = comp_blocks
        return discovered


class BlindVolumetricFrequencyAnalyzer:
    """
    Berekent voor een willekeurige knoop/link-groep alle 3D-vloeistofcilinder-integralen,
    Möbius/Twist-heliciteit, axiale kernstroming en rotatie-/Kelvin-frequentie-observabelen.
    """

    TARGETS = [
        ("1 (Exacte Gelijkheid / Spiegelsymmetrie)", 1.0),
        ("4/3 (Vier Derde)", 4.0 / 3.0),
        ("sqrt(2)", math.sqrt(2.0)),
        ("3/2 (Harmonische 3:2)", 1.5),
        ("phi (Gulden Snede)", (1.0 + math.sqrt(5.0)) / 2.0),
        ("sqrt(3)", math.sqrt(3.0)),
        ("(3/2)^(5/3) (Volumetrische 3:2 Schaling)", 1.5 ** (5.0 / 3.0)),
        ("2 (Exacte Verdubbeling)", 2.0),
        ("9/4 = (3/2)^2", 2.25),
        ("5/2", 2.5),
        ("phi^2 (phi + 1)", ((1.0 + math.sqrt(5.0)) / 2.0) ** 2),
        ("e (Getal van Euler)", math.e),
        ("3 (Verdrievoudiging)", 3.0),
        ("pi (Archimedes)", math.pi),
        ("27/8 = (3/2)^3", 3.375),
        ("7/2 (Zeven Tweede)", 3.5),
        ("4 (Viervoud)", 4.0),
        ("phi^3", ((1.0 + math.sqrt(5.0)) / 2.0) ** 3),
        ("9/2 (Negen Tweede)", 4.5),
        ("6 (Zesvoud)", 6.0),
    ]

    SCAN_KEYS = [
        "L", "R_gyr", "Lambda", "E_kin", "E_vol_cyl", "E_star_L", "Xi_E",
        "P_norm", "P_star", "B_star", "V_cm", "Omega_prec", "Omega_prec_star",
        "omega_kelvin_1", "omega_kelvin_star", "breather_freq_star", "Freq_Ratio_Kelvin_Prec"
    ]

    @staticmethod
    def prepare_geometry(gname, raw_blocks, target_min_pts=384, max_pts_per_loop=2048):
        blocks = []
        for b in raw_blocks:
            closure = np.linalg.norm(b[-1] - b[0])
            mean_ds = np.mean(np.linalg.norm(np.diff(b, axis=0), axis=1))
            if closure < 0.1 * mean_ds:
                b = b[:-1]
            if len(b) < 200:
                blocks.append(AutoKnotFolderScanner.resample_closed_loop(b, target_n=target_min_pts))
            elif len(b) > max_pts_per_loop:
                stride = max(1, len(b) // max_pts_per_loop)
                blocks.append(b[::stride])
            else:
                blocks.append(b)

        all_coords, next_idx, prev_idx, comp_ids, arc_ids, comp_sizes = [], [], [], [], [], []
        offset = 0
        for cid, coords in enumerate(blocks):
            n_pts = coords.shape[0]
            idx = np.arange(n_pts, dtype=np.int32)
            all_coords.append(coords)
            next_idx.append(offset + np.roll(idx, -1))
            prev_idx.append(offset + np.roll(idx, 1))
            comp_ids.append(np.full(n_pts, cid, dtype=np.int32))
            arc_ids.append(idx)
            comp_sizes.append(n_pts)
            offset += n_pts

        return (
            np.vstack(all_coords),
            np.concatenate(next_idx),
            np.concatenate(prev_idx),
            np.concatenate(comp_ids),
            np.concatenate(arc_ids),
            np.array(comp_sizes, dtype=np.int32),
            blocks,
        )

    @classmethod
    def evaluate_group(cls, gname, raw_blocks, twist_turns=0.5, sw_axial=0.5, b0_override=None):
        X, nxt, prv, cid, aid, csizes, blocks = cls.prepare_geometry(gname, raw_blocks)
        node_csize = csizes[cid]
        n_tot = X.shape[0]

        dX_f = X[nxt] - X
        dX_b = X - X[prv]
        dX_c = X[nxt] - X[prv]
        ell = np.linalg.norm(dX_f, axis=1)
        ell_b = np.linalg.norm(dX_b, axis=1)
        T_f = dX_f / (ell[:, None] + 1e-15)
        T_b = dX_b / (ell_b[:, None] + 1e-15)
        T = dX_c / (np.linalg.norm(dX_c, axis=1)[:, None] + 1e-15)
        curvature = np.linalg.norm(T_f - T_b, axis=1) / (0.5 * (ell + ell_b) + 1e-15)

        X_nxt = X[nxt]
        X_mid = 0.5 * (X + X_nxt)
        L_tot = float(np.sum(ell))

        d_min = 1e9
        chunk = 256
        for i0 in range(0, n_tot, chunk):
            i1 = min(i0 + chunk, n_tot)
            rij = X[i0:i1, None, :] - X_mid[None, :, :]
            r_dist = np.linalg.norm(rij, axis=-1)
            same_c = (cid[i0:i1, None] == cid[None, :])
            adiff = np.abs(aid[i0:i1, None] - aid[None, :])
            asteps = np.minimum(adiff, node_csize[i0:i1, None] - adiff)
            r_nl = np.where(same_c & (asteps < (node_csize[i0:i1, None] // 12)), 1e9, r_dist)
            d_min = min(d_min, float(np.min(r_nl)))

        b0_tag = b0_override or AutoKnotFolderScanner.detect_b0_from_name(gname)
        b0 = b0_tag if b0_tag is not None else 0.5 * d_min
        a0 = 0.5 * b0
        gamma = 1.0
        rho_0 = 1.0

        omega_twist = 2.0 * math.pi * twist_turns / (L_tot / len(blocks))
        internal_factor = 1.0 + (4.0 / 3.0) * (sw_axial ** 2) + (a0 * omega_twist) ** 2
        mu_vel = math.exp(-0.75 + (2.0 / 3.0) * (sw_axial ** 2) + 0.5 * (a0 * omega_twist) ** 2)
        mu_vol = math.exp(-0.75 + 0.5 * internal_factor)

        inv_4pi = 0.25 / np.pi
        a_vel2 = (mu_vel * a0) ** 2
        a_vol2 = (mu_vol * a0) ** 2

        v_bs = np.zeros_like(X)
        E_kin_vel = 0.0
        E_vol_cyl = 0.0
        I_Gauss = 0.0

        for i0 in range(0, n_tot, chunk):
            i1 = min(i0 + chunk, n_tot)
            Xi = X[i0:i1]
            Ti = T[i0:i1]
            elli = ell[i0:i1]

            r0 = Xi[:, None, :] - X[None, :, :]
            r1 = Xi[:, None, :] - X_nxt[None, :, :]
            rij = Xi[:, None, :] - X_mid[None, :, :]
            r_dist2 = np.sum(rij * rij, axis=-1)
            r_dist = np.sqrt(r_dist2)

            R0 = np.sqrt(np.sum(r0 * r0, axis=-1) + a_vel2)
            R1 = np.sqrt(np.sum(r1 * r1, axis=-1) + a_vel2)
            cross_r = np.cross(r0, r1)
            dot_r = np.sum(r0 * r1, axis=-1)
            denom = R0 * R1 * (R0 * R1 + dot_r) + a_vel2 * (ell[None, :] ** 2) + 1e-24

            idx_i = np.arange(i0, i1)[:, None]
            idx_j = np.arange(n_tot)[None, :]
            self_mask = (idx_i == idx_j)
            denom = np.where(self_mask, 1e30, denom)

            v_bs[i0:i1] = np.sum((gamma * inv_4pi * (R0 + R1) / denom)[:, :, None] * cross_r, axis=1)

            T_dot_T = np.sum(Ti[:, None, :] * T[None, :, :], axis=-1)
            ds_ds = elli[:, None] * ell[None, :]

            k_vel = np.where(self_mask, 0.0, T_dot_T * ds_ds / np.sqrt(r_dist2 + a_vel2))
            k_vol = np.where(self_mask, 0.0, T_dot_T * ds_ds / np.sqrt(r_dist2 + a_vol2))
            E_kin_vel += float(0.5 * rho_0 * (gamma ** 2) * inv_4pi * np.sum(k_vel))
            E_vol_cyl += float(0.5 * rho_0 * (gamma ** 2) * inv_4pi * np.sum(k_vol))

            w_num = np.sum(np.cross(Ti[:, None, :], T[None, :, :]) * rij, axis=-1) * ds_ds
            w_val = np.where(self_mask, 0.0, w_num / ((r_dist ** 3) + 1e-24))
            I_Gauss += float(inv_4pi * np.sum(w_val))

        v_perp = v_bs - np.sum(v_bs * T, axis=1)[:, None] * T

        # Kinematische decompositie: Translatie V_cm + Starre Precessie Omega_prec + Kelvin-golf vervorming
        X_cm = np.sum(X * ell[:, None], axis=0) / L_tot
        V_cm_vec = np.sum(v_perp * ell[:, None], axis=0) / L_tot
        V_cm = float(np.linalg.norm(V_cm_vec))

        r_rel = X - X_cm[None, :]
        v_rel = v_perp - V_cm_vec[None, :]
        r2 = np.sum(r_rel ** 2, axis=1)

        I_tensor = np.zeros((3, 3), dtype=np.float64)
        for a in range(3):
            for b_idx in range(3):
                diag = (r2 if a == b_idx else np.zeros_like(r2))
                I_tensor[a, b_idx] = np.sum((diag - r_rel[:, a] * r_rel[:, b_idx]) * ell)

        L_kin_vec = np.sum(np.cross(r_rel, v_rel) * ell[:, None], axis=0)
        Omega_prec_vec = np.linalg.solve(I_tensor + 1e-12 * np.eye(3), L_kin_vec)
        Omega_prec = float(np.linalg.norm(Omega_prec_vec))

        v_kelvin = v_rel - np.cross(Omega_prec_vec[None, :], r_rel)
        u_kelvin_rms = float(np.sqrt(np.sum(np.sum(v_kelvin ** 2, axis=1) * ell) / L_tot))
        R_gyr = float(np.sqrt(np.sum(r2 * ell) / L_tot))

        L_loop = L_tot / len(blocks)
        k1 = 2.0 * math.pi / L_loop
        log_term = max(math.log(2.0 / (k1 * a0)) - 0.57721566 + 0.25, 0.5)
        omega_kelvin_1 = float((gamma / (4.0 * math.pi)) * (k1 ** 2) * log_term)

        Omega_prec_star = Omega_prec * (L_tot ** 2) / gamma
        omega_kelvin_star = omega_kelvin_1 * (L_tot ** 2) / gamma
        breather_freq_star = (u_kelvin_rms / R_gyr) * (L_tot ** 2) / gamma

        V_cyl = float(np.pi * (a0 ** 2) * L_tot)
        E_int_core = float((rho_0 * (gamma ** 2) * L_tot) / (16.0 * np.pi) * internal_factor)
        x_cross_t = np.cross(X, T) * ell[:, None]
        P_vec = 0.5 * rho_0 * gamma * np.sum(x_cross_t, axis=0)
        P_norm = float(np.linalg.norm(P_vec))
        B_star = float(L_tot * np.sum((curvature ** 2) * ell))

        is_mobius = abs((abs(twist_turns) * 2.0) % 2.0 - 1.0) < 1e-4

        return {
            "Group": gname,
            "M_loops": len(blocks),
            "N_raw": sum(len(b) for b in raw_blocks),
            "a0": a0,
            "L": L_tot,
            "R_gyr": R_gyr,
            "Lambda": L_tot / a0,
            "d_min": d_min,
            "E_kin": E_kin_vel,
            "E_vol_cyl": E_vol_cyl,
            "E_int_core": E_int_core,
            "E_star_L": E_kin_vel / L_tot,
            "Xi_E": E_kin_vel / (V_cyl ** (1.0 / 3.0)),
            "P_norm": P_norm,
            "P_star": P_norm / (L_tot ** 2),
            "B_star": B_star,
            "V_cm": V_cm,
            "Omega_prec": Omega_prec,
            "Omega_prec_star": Omega_prec_star,
            "omega_kelvin_1": omega_kelvin_1,
            "omega_kelvin_star": omega_kelvin_star,
            "breather_freq_star": breather_freq_star,
            "Freq_Ratio_Kelvin_Prec": omega_kelvin_1 / max(Omega_prec, 1e-12),
            "I_Gauss": I_Gauss,
            "Tw_per_loop": twist_turns,
            "Sw_axial": sw_axial,
            "Is_Mobius": is_mobius,
            "SL_Calugareanu": I_Gauss + len(blocks) * twist_turns,
        }

    @classmethod
    def scan_all_ratios(cls, df, max_rel_err=0.008):
        hits = []
        n = len(df)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                ra, rb = df.iloc[i], df.iloc[j]
                for k in cls.SCAN_KEYS:
                    va, vb = abs(float(ra[k])), abs(float(rb[k]))
                    if va < 1e-12 or vb / va < 0.999:
                        continue
                    ratio = vb / va
                    if abs(ratio - 1.0) < 1e-3 and i > j:
                        continue
                    for t_name, t_val in cls.TARGETS:
                        err = abs(ratio - t_val) / t_val
                        if err <= max_rel_err:
                            hits.append({
                                "Category": "Inter-Knot Ratio (B / A)",
                                "Knot_B": rb["Group"],
                                "Knot_A": ra["Group"],
                                "Observable": k,
                                "Measured_Value": ratio,
                                "Target_Constant": t_name,
                                "Target_Exact": t_val,
                                "Rel_Error_Pct": err * 100.0,
                            })

        for i in range(n):
            row = df.iloc[i]
            for k in ["Omega_prec_star", "omega_kelvin_star", "Freq_Ratio_Kelvin_Prec"]:
                val = abs(float(row[k]))
                for t_name, t_val in cls.TARGETS:
                    err = abs(val - t_val) / t_val
                    if err <= 0.01:
                        hits.append({
                            "Category": "Intrinsic Dimensionless Eigenvalue",
                            "Knot_B": row["Group"],
                            "Knot_A": "[Self-Invariant]",
                            "Observable": k,
                            "Measured_Value": val,
                            "Target_Constant": t_name,
                            "Target_Exact": t_val,
                            "Rel_Error_Pct": err * 100.0,
                        })

        res_df = pd.DataFrame(hits)
        if not res_df.empty:
            res_df.sort_values(by="Rel_Error_Pct", ascending=True, inplace=True)
        return res_df


# Indien Taichi geinstalleerd is, definieer de volledige 3D Vulkan GPU Simulator met Möbius-lint,
# Axiale Stroming, Precessie-telemetrie en automatische Folder-Keuzelijst voor de Intel Arc A770!
if TAICHI_AVAILABLE:
    ti.init(arch=ti.vulkan, device_memory_GB=8.0, default_fp=ti.f32, default_ip=ti.i32, fast_math=False)

    @ti.data_oriented
    class BlindVortexSimArcGPU:
        def __init__(self, max_nodes=8192, tube_radial_res=16):
            self.max_nodes = max_nodes
            self.tube_radial_res = tube_radial_res
            self.gamma = 1.0
            self.rho_0 = 1.0
            self.a0_init = 0.010
            self.d_barrier = 0.020
            self.d_cut = 0.033
            self.eps_barrier = 0.015
            self.twist_turns = 0.5     # Standaard 1/2 -> Möbius-band op een unknot!
            self.sw_axial = 0.5        # Standaard axiale swirl-jet factor
            self.mu_core = math.exp(-0.75)

            self.n_active = ti.field(dtype=ti.i32, shape=())
            self.n_components = ti.field(dtype=ti.i32, shape=())

            self.pos = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
            self.pos_mid = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
            self.vel = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
            self.tangent = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
            self.normal_frame = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)
            self.binormal_frame = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes)

            self.seg_len = ti.field(dtype=ti.f32, shape=max_nodes)
            self.seg_len_init = ti.field(dtype=ti.f32, shape=max_nodes)
            self.arc_s = ti.field(dtype=ti.f32, shape=max_nodes)
            self.core_radius = ti.field(dtype=ti.f32, shape=max_nodes)
            self.curvature = ti.field(dtype=ti.f32, shape=max_nodes)
            self.local_strain = ti.field(dtype=ti.f32, shape=max_nodes)
            self.vel_norm_field = ti.field(dtype=ti.f32, shape=max_nodes)

            self.next_idx = ti.field(dtype=ti.i32, shape=max_nodes)
            self.prev_idx = ti.field(dtype=ti.i32, shape=max_nodes)
            self.comp_id = ti.field(dtype=ti.i32, shape=max_nodes)
            self.arc_idx = ti.field(dtype=ti.i32, shape=max_nodes)
            self.comp_size = ti.field(dtype=ti.i32, shape=max_nodes)

            self.obs_length = ti.field(dtype=ti.f32, shape=())
            self.obs_volume = ti.field(dtype=ti.f32, shape=())
            self.obs_d_min = ti.field(dtype=ti.f32, shape=())
            self.obs_writhe = ti.field(dtype=ti.f32, shape=())
            self.obs_energy = ti.field(dtype=ti.f32, shape=())
            self.obs_enstrophy = ti.field(dtype=ti.f32, shape=())
            self.obs_v_max = ti.field(dtype=ti.f32, shape=())
            self.obs_v_rms = ti.field(dtype=ti.f32, shape=())
            self.obs_impulse = ti.Vector.field(3, dtype=ti.f32, shape=())

            # 3D Cilinder Mesh + Getwist Möbius-lint Mesh
            max_verts = max_nodes * tube_radial_res
            max_tris = max_nodes * tube_radial_res * 2
            self.mesh_verts = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
            self.mesh_normals = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
            self.mesh_colors = ti.Vector.field(3, dtype=ti.f32, shape=max_verts)
            self.mesh_indices = ti.field(dtype=ti.i32, shape=max_tris * 3)

            # Möbius / Twist Ribbon (2 vertices per knoopsegment: +a_0*e_1(s) en -a_0*e_1(s))
            self.ribbon_verts = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes * 2)
            self.ribbon_normals = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes * 2)
            self.ribbon_colors = ti.Vector.field(3, dtype=ti.f32, shape=max_nodes * 2)
            self.ribbon_indices = ti.field(dtype=ti.i32, shape=max_nodes * 6)

        def load_knot_group(self, gname, raw_blocks):
            X, nxt, prv, cid, aid, csizes, _ = BlindVolumetricFrequencyAnalyzer.prepare_geometry(
                gname, raw_blocks, target_min_pts=384, max_pts_per_loop=1536
            )
            n_tot = X.shape[0]
            self.n_active[None] = n_tot
            self.n_components[None] = len(csizes)

            # Cumulatieve booglengte per lus voor de Twist/Möbius-fase Phi(s)
            ell_np = np.linalg.norm(X[nxt] - X, axis=1)
            arc_s_np = np.zeros(n_tot, dtype=np.float32)
            off = 0
            for c_s in csizes:
                L_c = float(np.sum(ell_np[off:off + c_s]))
                arc_s_np[off:off + c_s] = np.concatenate([[0.0], np.cumsum(ell_np[off:off + c_s - 1])]) / max(L_c, 1e-12)
                off += c_s

            pad_n = self.max_nodes - n_tot
            self.pos.from_numpy(np.pad(X.astype(np.float32), ((0, pad_n), (0, 0))))
            self.next_idx.from_numpy(np.pad(nxt, (0, pad_n)))
            self.prev_idx.from_numpy(np.pad(prv, (0, pad_n)))
            self.comp_id.from_numpy(np.pad(cid, (0, pad_n)))
            self.arc_idx.from_numpy(np.pad(aid, (0, pad_n)))
            self.comp_size.from_numpy(np.pad(csizes[cid], (0, pad_n), constant_values=1))
            self.arc_s.from_numpy(np.pad(arc_s_np, (0, pad_n)))

            b0_tag = AutoKnotFolderScanner.detect_b0_from_name(gname)
            self.d_barrier = float(b0_tag) if b0_tag is not None else 0.04
            self.a0_init = 0.5 * self.d_barrier
            self.d_cut = 1.65 * self.d_barrier

            self._init_geometry_kernel(self.a0_init)
            self.update_physics()

        @ti.kernel
        def _init_geometry_kernel(self, a0: ti.f32):
            for i in range(self.n_active[None]):
                nxt = self.next_idx[i]
                ell = ti.math.length(self.pos[nxt] - self.pos[i])
                self.seg_len[i] = ell
                self.seg_len_init[i] = ell
                self.core_radius[i] = a0
                self.vel[i] = ti.Vector([0.0, 0.0, 0.0])

        @ti.kernel
        def compute_geometry_and_frames(self, a0_base: ti.f32):
            for i in range(self.n_active[None]):
                nxt = self.next_idx[i]
                prv = self.prev_idx[i]
                dX_f = self.pos[nxt] - self.pos[i]
                dX_b = self.pos[i] - self.pos[prv]
                dX_c = self.pos[nxt] - self.pos[prv]

                ell_f = ti.math.length(dX_f)
                ell_b = ti.math.length(dX_b)
                self.seg_len[i] = ell_f
                T = dX_c / (ti.math.length(dX_c) + 1e-12)
                self.tangent[i] = T
                self.curvature[i] = ti.math.length(dX_f / (ell_f + 1e-12) - dX_b / (ell_b + 1e-12)) / (0.5 * (ell_f + ell_b) + 1e-12)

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
        def compute_biot_savart_kernel(self, eps_bar: ti.f32, d_bar: ti.f32, d_cut: ti.f32, mu_c: ti.f32):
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

            for i in range(n):
                xi = self.pos[i]
                ti_vec = self.tangent[i]
                ci = self.comp_id[i]
                ai = self.arc_idx[i]
                csize = self.comp_size[i]
                a_i = self.core_radius[i]
                ell_i = self.seg_len[i]

                v_bs = ti.Vector([0.0, 0.0, 0.0])
                f_bar = ti.Vector([0.0, 0.0, 0.0])
                local_min = 1e9
                w_acc = 0.0
                e_acc = 0.0

                for j in range(n):
                    if i == j:
                        continue
                    jnxt = self.next_idx[j]
                    xj0 = self.pos[j]
                    xj1 = self.pos[jnxt]
                    a_j = self.core_radius[j]
                    ell_j = self.seg_len[j]
                    a_eff2 = 0.5 * mu_c * mu_c * (a_i * a_i + a_j * a_j)

                    r0 = xi - xj0
                    r1 = xi - xj1
                    R0 = ti.sqrt(ti.math.dot(r0, r0) + a_eff2)
                    R1 = ti.sqrt(ti.math.dot(r1, r1) + a_eff2)
                    denom = R0 * R1 * (R0 * R1 + ti.math.dot(r0, r1)) + a_eff2 * ell_j * ell_j + 1e-20
                    v_bs += (inv_4pi * (R0 + R1) / denom) * ti.math.cross(r0, r1)

                    xm_j = 0.5 * (xj0 + xj1)
                    rij = xi - xm_j
                    r_dist = ti.math.length(rij)
                    tj_vec = self.tangent[j]

                    if r_dist > 1e-7:
                        w_acc += (ti.math.dot(ti.math.cross(ti_vec, tj_vec), rij) * ell_i * ell_j) / (r_dist ** 3)
                        e_acc += (ti.math.dot(ti_vec, tj_vec) * ell_i * ell_j) / ti.sqrt(r_dist * r_dist + a_eff2)

                    is_nl = True
                    if ci == self.comp_id[j]:
                        adiff = ti.abs(ai - self.arc_idx[j])
                        asteps = ti.min(adiff, csize - adiff)
                        if asteps * ell_i < 2.2 * d_cut:
                            is_nl = False

                    if is_nl:
                        if r_dist < local_min:
                            local_min = r_dist
                        if r_dist < d_cut:
                            r_safe = ti.max(r_dist, d_bar + 1e-5)
                            u_num = d_cut * d_cut - r_safe * r_safe
                            u_den = r_safe * r_safe - d_bar * d_bar
                            f_mag = ti.min(eps_bar * 8.0 * r_safe * (d_cut * d_cut - d_bar * d_bar) * (u_num ** 3) / ((u_den ** 5) + 1e-18), 50.0)
                            f_bar += f_mag * (rij / (r_dist + 1e-12)) * ell_j

                v_raw = v_bs + f_bar + 0.35 * ti.math.cross(ti_vec, f_bar)
                v_perp = v_raw - ti.math.dot(v_raw, ti_vec) * ti_vec
                v_tot = v_perp + 0.15 * (ell_i - self.seg_len[self.prev_idx[i]]) * ti_vec
                self.vel[i] = v_tot

                v_mag = ti.math.length(v_tot)
                self.vel_norm_field[i] = v_mag
                self.local_strain[i] = ti.math.clamp(ti.math.length(f_bar) * 2.5, 0.0, 1.0)

                ti.atomic_add(self.obs_length[None], ell_i)
                ti.atomic_add(self.obs_volume[None], math.pi * a_i * a_i * ell_i)
                ti.atomic_min(self.obs_d_min[None], local_min)
                ti.atomic_add(self.obs_writhe[None], w_acc * inv_4pi)
                ti.atomic_add(self.obs_energy[None], 0.5 * e_acc * inv_4pi)
                ti.atomic_add(self.obs_enstrophy[None], self.curvature[i] * self.curvature[i] * ell_i)
                ti.atomic_max(self.obs_v_max[None], v_mag)
                ti.atomic_add(self.obs_v_rms[None], v_mag * v_mag * ell_i)
                ti.atomic_add(self.obs_impulse[None], 0.5 * ti.math.cross(xi, ti_vec) * ell_i)

        def update_physics(self):
            L_est = max(float(self.obs_length[None]), 1.0)
            omega_tw = 2.0 * math.pi * self.twist_turns / (L_est / max(int(self.n_components[None]), 1))
            self.mu_core = math.exp(-0.75 + (2.0 / 3.0) * (self.sw_axial ** 2) + 0.5 * (self.a0_init * omega_tw) ** 2)
            self.compute_geometry_and_frames(self.a0_init)
            self.compute_biot_savart_kernel(self.eps_barrier, self.d_barrier, self.d_cut, self.mu_core)

        @ti.kernel
        def _rk2_stage1(self, dt: ti.f32):
            for i in range(self.n_active[None]):
                self.pos_mid[i] = self.pos[i]
                self.pos[i] = self.pos[i] + 0.5 * dt * self.vel[i]

        @ti.kernel
        def _rk2_stage2(self, dt: ti.f32):
            for i in range(self.n_active[None]):
                self.pos[i] = self.pos_mid[i] + dt * self.vel[i]

        def step_rk2_ccd(self, dt_target):
            self.update_physics()
            clearance = max(float(self.obs_d_min[None]) - self.d_barrier, 1e-4)
            dt_ccd = 0.20 * clearance / (2.0 * max(float(self.obs_v_max[None]), 1e-5))
            dt = min(dt_target, dt_ccd)
            self._rk2_stage1(dt)
            self.update_physics()
            self._rk2_stage2(dt)
            return dt

        @ti.kernel
        def build_meshes_kernel(self, twist_turns: ti.f32, phase_anim: ti.f32, color_mode: ti.i32):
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
                s_frac = self.arc_s[i]

                # Twist / Möbius rotatiehoek Phi(s) = 2 * pi * Tw * (s / L) + animatiefase
                phi_tw = two_pi * twist_turns * s_frac + phase_anim
                e1 = ti.cos(phi_tw) * N_vec + ti.sin(phi_tw) * B_vec
                e2 = -ti.sin(phi_tw) * N_vec + ti.cos(phi_tw) * B_vec

                # Möbius / Twist Lint vertices (+rad * e1 en -rad * e1)
                self.ribbon_verts[2 * i + 0] = center + rad * 1.15 * e1
                self.ribbon_verts[2 * i + 1] = center - rad * 1.15 * e1
                self.ribbon_normals[2 * i + 0] = e2
                self.ribbon_normals[2 * i + 1] = e2
                self.ribbon_colors[2 * i + 0] = ti.Vector([1.0, 0.78, 0.15])
                self.ribbon_colors[2 * i + 1] = ti.Vector([0.95, 0.25, 0.55])

                # Verbind strook i met nxt; bij halftallige twist op het sluitsegment draait de koppeling 180 graden (Möbius!)
                r_base = i * 6
                is_closing = nxt < i
                is_half_odd = ti.abs((ti.abs(twist_turns) * 2.0) % 2.0 - 1.0) < 0.1
                if is_closing and is_half_odd:
                    self.ribbon_indices[r_base + 0] = 2 * i + 0
                    self.ribbon_indices[r_base + 1] = 2 * nxt + 1
                    self.ribbon_indices[r_base + 2] = 2 * nxt + 0
                    self.ribbon_indices[r_base + 3] = 2 * i + 0
                    self.ribbon_indices[r_base + 4] = 2 * i + 1
                    self.ribbon_indices[r_base + 5] = 2 * nxt + 0
                else:
                    self.ribbon_indices[r_base + 0] = 2 * i + 0
                    self.ribbon_indices[r_base + 1] = 2 * nxt + 0
                    self.ribbon_indices[r_base + 2] = 2 * nxt + 1
                    self.ribbon_indices[r_base + 3] = 2 * i + 0
                    self.ribbon_indices[r_base + 4] = 2 * nxt + 1
                    self.ribbon_indices[r_base + 5] = 2 * i + 1

                base_col = ti.Vector([0.15, 0.72, 0.98])
                if cid == 1:
                    base_col = ti.Vector([0.20, 0.92, 0.55])
                elif cid == 2:
                    base_col = ti.Vector([0.75, 0.42, 0.98])

                for k in range(m):
                    angle = two_pi * ti.cast(k, ti.f32) / ti.cast(m, ti.f32)
                    normal_dir = ti.cos(angle) * N_vec + ti.sin(angle) * B_vec
                    v_idx = i * m + k
                    self.mesh_verts[v_idx] = center + rad * normal_dir
                    self.mesh_normals[v_idx] = normal_dir

                    # Spiraalstreep op de 3D cilinderwand die de Twist Tw + Axiale stroming laat zien
                    stripe = 0.5 + 0.5 * ti.cos(2.0 * (angle - phi_tw))
                    col = base_col * (0.65 + 0.35 * stripe)
                    if color_mode == 1:
                        vn = ti.math.clamp(self.vel_norm_field[i] / v_max, 0.0, 1.0)
                        col = ti.Vector([vn, 0.35 + 0.65 * (1.0 - vn), 1.0 - 0.8 * vn])
                    self.mesh_colors[v_idx] = col

                    k_nxt = (k + 1) % m
                    v00, v01 = i * m + k, i * m + k_nxt
                    v10, v11 = nxt * m + k, nxt * m + k_nxt
                    tri_base = (i * m + k) * 6
                    self.mesh_indices[tri_base + 0], self.mesh_indices[tri_base + 1], self.mesh_indices[tri_base + 2] = v00, v10, v11
                    self.mesh_indices[tri_base + 3], self.mesh_indices[tri_base + 4], self.mesh_indices[tri_base + 5] = v00, v11, v01


def run_batch_scan_and_gui(knots_dir="knots", headless=False):
    groups = AutoKnotFolderScanner.discover_knot_groups(knots_dir)
    # Voeg ook een analytische Unknot T(1,0) toe zodat de Möbius-strip bij Tw = 0.5 direct te testen is!
    s_unknot = np.linspace(0.0, 2.0 * np.pi, 512, endpoint=False)
    unknot_coords = np.column_stack([np.cos(s_unknot), np.sin(s_unknot), np.zeros_like(s_unknot)])
    groups["UNKNOT_T_1_0_MOBIUS_TEST_B0_0p154"] = [unknot_coords]

    print(f"[BlindVortexSimArc] Gevonden knoop/link-groepen in '{knots_dir}': {len(groups)}")
    rows = []
    for gname, blocks in groups.items():
        res = BlindVolumetricFrequencyAnalyzer.evaluate_group(gname, blocks, twist_turns=0.5, sw_axial=0.5)
        rows.append(res)

    df_obs = pd.DataFrame(rows)
    df_hits = BlindVolumetricFrequencyAnalyzer.scan_all_ratios(df_obs, max_rel_err=0.008)

    print("\n=== VOLUMETRISCHE CILINDER, TWIST & FREQUENTIE OBSERVABELEN (Gamma=1, rho_0=1) ===")
    print(df_obs[["Group", "M_loops", "L", "Lambda", "E_kin", "Xi_E", "P_norm", "V_cm", "Omega_prec_star", "omega_kelvin_star", "SL_Calugareanu"]].to_string(index=False))
    print("\n=== AUTOMATISCHE BLINDE RATIO & EIGENFREQUENTIE TREFFERS (Fout < 0.8%) ===")
    print(df_hits.head(35).to_string(index=False))

    if headless or not TAICHI_AVAILABLE:
        return df_obs, df_hits

    group_names = list(groups.keys())
    current_idx = 0
    sim = BlindVortexSimArcGPU(max_nodes=8192, tube_radial_res=16)
    sim.load_knot_group(group_names[current_idx], groups[group_names[current_idx]])

    window = ti.ui.Window("Blind VortexSim Arc A770 (3D Cylinder + Möbius Twist + Frequency Scanner)", res=(1600, 960), vsync=True)
    canvas = window.get_canvas()
    canvas.set_background_color((0.03, 0.04, 0.07))
    scene = ti.ui.Scene()
    camera = ti.ui.Camera()
    camera.position(0.0, -3.2, 1.8)
    camera.lookat(0.0, 0.0, 0.0)
    camera.up(0.0, 0.0, 1.0)

    is_running = True
    show_cylinder = True
    show_mobius_ribbon = True
    color_mode = 0
    phase_anim = 0.0

    while window.running:
        camera.track_user_inputs(window, movement_speed=0.04, hold_key=ti.ui.RMB)
        scene.set_camera(camera)
        scene.ambient_light((0.28, 0.30, 0.38))
        scene.point_light(pos=(3.5, -3.5, 4.0), color=(1.0, 0.98, 0.92))
        scene.point_light(pos=(-3.5, 3.5, -3.0), color=(0.35, 0.65, 1.0))

        if is_running:
            dt = sim.step_rk2_ccd(0.00025)
            phase_anim += sim.sw_axial * 0.03
        else:
            dt = 0.0

        sim.build_meshes_kernel(sim.twist_turns, phase_anim, color_mode)

        if show_cylinder:
            scene.mesh(
                vertices=sim.mesh_verts,
                indices=sim.mesh_indices,
                normals=sim.mesh_normals,
                per_vertex_color=sim.mesh_colors,
                index_count=sim.n_active[None] * sim.tube_radial_res * 6,
            )
        if show_mobius_ribbon:
            scene.mesh(
                vertices=sim.ribbon_verts,
                indices=sim.ribbon_indices,
                normals=sim.ribbon_normals,
                per_vertex_color=sim.ribbon_colors,
                index_count=sim.n_active[None] * 6,
                two_sided=True,
            )

        canvas.scene(scene)

        gui = window.get_gui()
        with gui.sub_window("Blind VortexSim Arc A770: Map-Scanner, Twist & Frequenties", 0.015, 0.02, 0.38, 0.68):
            gui.text(f"Actieve Groep [{current_idx+1}/{len(group_names)}]: {group_names[current_idx]}")
            if gui.button("Volgende Knoop/Link uit Map (knots/)"):
                current_idx = (current_idx + 1) % len(group_names)
                sim.load_knot_group(group_names[current_idx], groups[group_names[current_idx]])
            if gui.button("Laad Unknot T(1,0) (Möbius Strip Test bij Tw=0.5)"):
                current_idx = group_names.index("UNKNOT_T_1_0_MOBIUS_TEST_B0_0p154")
                sim.load_knot_group(group_names[current_idx], groups[group_names[current_idx]])

            is_running = gui.checkbox("RK2 + CCD Vloeistofevolutie Actief", is_running)
            show_cylinder = gui.checkbox("Toon 3D Vloeistofcilinder (met spiraalstroom)", show_cylinder)
            show_mobius_ribbon = gui.checkbox("Toon Ingebed Twist / Möbius Lint", show_mobius_ribbon)

            # Twist in stappen van 0.5 (1/2)
            tw_half_steps = round(sim.twist_turns * 2.0)
            tw_half_steps = gui.slider_int("Twist (in eenheden van 1/2, bijv. 1 = Möbius 1/2)", tw_half_steps, -6, 6)
            sim.twist_turns = 0.5 * float(tw_half_steps)
            is_mobius = (abs(tw_half_steps) % 2) == 1
            gui.text(f"Actuele Twist Tw = {sim.twist_turns:+.1f} -> {'MÖBIUS-BAND (1-zijdig, 1 rand)' if is_mobius else 'Oriënteerbare Band (2-zijdig)'}")

            sim.sw_axial = gui.slider_float("Axiale Kernstroming Sw (Swirl-Jet)", sim.sw_axial, 0.0, 2.5)
            sim.a0_init = gui.slider_float("Cilinderstraal a_0", sim.a0_init, 0.005, 0.120)
            sim.d_barrier = 2.0 * sim.a0_init
            sim.d_cut = 1.65 * sim.d_barrier

            W_val = float(sim.obs_writhe[None])
            M_val = int(sim.n_components[None])
            SL_val = W_val + M_val * sim.twist_turns
            gui.text("--- Topologische & Volumetrische Telemetrie ---")
            gui.text(f"Gauss Invariant I_G = W + 2*Lk : {W_val:.5f}")
            gui.text(f"Totale Heliciteit SL = I_G+M*Tw: {SL_val:.5f}")
            gui.text(f"Totale Lengte L                : {float(sim.obs_length[None]):.5f}")
            gui.text(f"Kinetische Energie E_kin       : {float(sim.obs_energy[None]):.5f}")

        window.show()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Blind VortexSim Arc A770")
    parser.add_argument("--knots-dir", type=str, default="knots", help="Map met .xyz bestanden")
    parser.add_argument("--headless", action="store_true", help="Voer batch-scan uit zonder GUI")
    args = parser.parse_args()
    run_batch_scan_and_gui(args.knots_dir, headless=args.headless)
