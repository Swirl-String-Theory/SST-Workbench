#!/usr/bin/env python3
"""
Blind Ab-Initio Ratio Scanner v3: 3D Fluid Cylinder + Axial Flow + Möbius Twist
===============================================================================
- Scant automatisch de hele `knots/` map op `.xyz` bestanden:
    1. Enkelvoudige bestanden (`*.xyz`)
    2. Genummerde multi-file links (`*1.xyz`, `*2.xyz`, ..., `*N.xyz`)
    3. Multi-block bestanden gescheiden door witregels (zoals Borromeaanse ringen)
- Bouwt van elke 1D-hartlijn X(s) een 3D onsamendrukbare vloeistofcilinder van
  dezelfde vloeistof (rho_0 = 1, Gamma = 1) met:
    * Azimutale Rankine-rotatie u_theta(r) = (Gamma * r) / (2 * pi * a^2)
    * Axiale kernstroming (swirl-jet) u_s(r) = W_max * (1 - r^2 / a^2) met W_max = Sw * Gamma / (2*pi*a)
    * Topologische lint-twist Tw (waarbij Tw = 1/2 op een unknot exact een eenzijdige
      Möbius-strip binnen de vloeistofcilinder vormt) en Calugareanu-heliciteit SL = W + 2*Lk + Tw.
"""

import os
import re
import glob
import math
import argparse
import numpy as np
import pandas as pd
from scipy.interpolate import splprep, splev


class AutoKnotFolderScannerV3:
    """Detecteert en groepeert automatisch alle .xyz knopen en links in een map."""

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


class VolumetricTwistedCylinderEngine:
    """
    3D Volumetrische Vloeistofcilinder met:
      - Twist Tw (in veelvouden van 1/2: bij Tw = n + 1/2 vormt het ingebedde lint een Möbius-band)
      - Axiale kernstroming Sw (parabolisch Poiseuille/Batchelor-profiel binnen dezelfde vloeistof)
    """

    def __init__(self, group_name, raw_blocks, twist_per_loop=0.5, axial_swirl_number=0.5, b0_override=None):
        self.group_name = group_name
        self.raw_blocks = raw_blocks
        self.twist_turns = float(twist_per_loop)
        self.sw_axial = float(axial_swirl_number)
        self.b0_override = b0_override
        self.gamma = 1.0
        self.rho_0 = 1.0

    def build_twisted_bishop_ribbon(self, coords, a0, twist_turns):
        """
        Bouwt een torsievrij Bishop Parallel Transport Frame rond een gesloten lus,
        corrigeert voor de sluitings-holonomiehoek alpha_hol, en legt een twist Tw op.
        Voor Tw = 0.5 (1/2) sluit rand +1 na één omloop exact aan op rand -1 (Möbius-strip).
        """
        n = len(coords)
        nxt = np.roll(np.arange(n), -1)
        prv = np.roll(np.arange(n), 1)
        dX_c = coords[nxt] - coords[prv]
        T = dX_c / (np.linalg.norm(dX_c, axis=1)[:, None] + 1e-15)
        ell = np.linalg.norm(coords[nxt] - coords, axis=1)
        s_cum = np.concatenate([[0.0], np.cumsum(ell[:-1])])
        L_loop = float(np.sum(ell))

        N1 = np.zeros_like(T)
        N2 = np.zeros_like(T)
        t0 = T[0]
        ref = np.array([0.0, 0.0, 1.0]) if abs(t0[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        n_curr = np.cross(t0, ref)
        n_curr /= np.linalg.norm(n_curr)

        for i in range(n):
            ti = T[i]
            n_curr = n_curr - np.dot(n_curr, ti) * ti
            n_curr /= (np.linalg.norm(n_curr) + 1e-15)
            N1[i] = n_curr
            N2[i] = np.cross(ti, n_curr)

        # Bereken de intrinsieke holonomiehoek na één volledige omloop
        n_end = N1[-1] - np.dot(N1[-1], t0) * t0
        n_end /= (np.linalg.norm(n_end) + 1e-15)
        alpha_hol = math.atan2(float(np.dot(n_end, N2[0])), float(np.dot(n_end, N1[0])))

        # Totale rotatiehoek Phi(s) voor gewenste Twist Tw
        phi_s = (2.0 * math.pi * twist_turns - alpha_hol) * (s_cum / L_loop)
        e1 = np.cos(phi_s)[:, None] * N1 + np.sin(phi_s)[:, None] * N2
        edge_pos = coords + a0 * e1
        edge_neg = coords - a0 * e1

        # Controleer Möbius-conditie: sluit edge_pos[-1] aan op edge_neg[0] (1-zijdig) of op edge_pos[0] (2-zijdig)?
        dist_to_neg = float(np.linalg.norm(edge_pos[-1] - edge_neg[0]))
        dist_to_pos = float(np.linalg.norm(edge_pos[-1] - edge_pos[0]))
        is_mobius = dist_to_neg < dist_to_pos

        return edge_pos, edge_neg, is_mobius

    def evaluate(self):
        blocks = []
        for b in self.raw_blocks:
            closure = np.linalg.norm(b[-1] - b[0])
            mean_ds = np.mean(np.linalg.norm(np.diff(b, axis=0), axis=1))
            if closure < 0.1 * mean_ds:
                b = b[:-1]
            if len(b) < 200:
                blocks.append(AutoKnotFolderScannerV3.resample_closed_loop(b, target_n=384))
            elif len(b) > 2048:
                blocks.append(b[::2])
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

        X = np.vstack(all_coords)
        nxt = np.concatenate(next_idx)
        prv = np.concatenate(prev_idx)
        cid = np.concatenate(comp_ids)
        aid = np.concatenate(arc_ids)
        csizes = np.array(comp_sizes, dtype=np.int32)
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

        b0_tag = self.b0_override or AutoKnotFolderScannerV3.detect_b0_from_name(self.group_name)
        b0 = b0_tag if b0_tag is not None else 0.5 * d_min
        a0 = 0.5 * b0

        # Verifieer Möbius-topologie op component 0
        _, _, is_mobius = self.build_twisted_bishop_ribbon(blocks[0], a0, self.twist_turns)

        # Interne rotatie + axiale stroming Sw + twist-bijdrage
        omega_twist = 2.0 * math.pi * self.twist_turns / (L_tot / len(blocks))
        internal_factor = 1.0 + (4.0 / 3.0) * (self.sw_axial ** 2) + (a0 * omega_twist) ** 2
        mu_vel = math.exp(-0.75)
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

            v_bs[i0:i1] = np.sum((self.gamma * inv_4pi * (R0 + R1) / denom)[:, :, None] * cross_r, axis=1)

            T_dot_T = np.sum(Ti[:, None, :] * T[None, :, :], axis=-1)
            ds_ds = elli[:, None] * ell[None, :]

            k_vel = np.where(self_mask, 0.0, T_dot_T * ds_ds / np.sqrt(r_dist2 + a_vel2))
            k_vol = np.where(self_mask, 0.0, T_dot_T * ds_ds / np.sqrt(r_dist2 + a_vol2))
            E_kin_vel += float(0.5 * self.rho_0 * (self.gamma ** 2) * inv_4pi * np.sum(k_vel))
            E_vol_cyl += float(0.5 * self.rho_0 * (self.gamma ** 2) * inv_4pi * np.sum(k_vol))

            w_num = np.sum(np.cross(Ti[:, None, :], T[None, :, :]) * rij, axis=-1) * ds_ds
            w_val = np.where(self_mask, 0.0, w_num / ((r_dist ** 3) + 1e-24))
            I_Gauss += float(inv_4pi * np.sum(w_val))

        V_cyl = float(np.pi * (a0 ** 2) * L_tot)
        E_int_core = float((self.rho_0 * (self.gamma ** 2) * L_tot) / (16.0 * np.pi) * internal_factor)

        x_cross_t = np.cross(X, T) * ell[:, None]
        P_vec = 0.5 * self.rho_0 * self.gamma * np.sum(x_cross_t, axis=0)
        P_norm = float(np.linalg.norm(P_vec))
        B_star = float(L_tot * np.sum((curvature ** 2) * ell))
        SL_total = I_Gauss + len(blocks) * self.twist_turns

        return {
            "Group": self.group_name,
            "M_loops": len(blocks),
            "a0": a0,
            "L": L_tot,
            "Lambda": L_tot / a0,
            "E_kin_vel": E_kin_vel,
            "E_vol_cyl": E_vol_cyl,
            "E_int_core": E_int_core,
            "E_star_L": E_kin_vel / L_tot,
            "Xi_E_vol": E_kin_vel / (V_cyl ** (1.0 / 3.0)),
            "P_norm": P_norm,
            "P_star": P_norm / (L_tot ** 2),
            "B_star": B_star,
            "I_Gauss": I_Gauss,
            "Tw_per_loop": self.twist_turns,
            "Is_Mobius": is_mobius,
            "SL_Calugareanu": SL_total,
        }