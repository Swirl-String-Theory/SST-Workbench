#!/usr/bin/env python3
"""
Blind Ab-Initio Ratio Scanner & Volumetric 3D Fluid Cylinder Analyzer
=====================================================================
- Scant automatisch de map `knots/` op alle `.xyz` bestanden.
- Groepeert automatisch `...1.xyz`, `...2.xyz`, ..., `...N.xyz` tot een M-component Link.
- Modelleert elke 1D-hartlijn als een echte 3D onsamendrukbare vloeistofcilinder
  van dezelfde vloeistof (rho_0 = 1, Gamma = 1) met eindige straal a_0 = B_0 / 2,
  inclusief interne Rankine-cilinderrotatie (E_int), barotropische kerndruk (W_p),
  3D cilinderwand-snelheid (u_wall_3D) en eindige-buis impulsmoment (M_cyl).
- Voert een automatische Blind Ratio Scan uit over alle knoop-paren en kruis-observabelen.
"""

import os
import re
import glob
import math
import argparse
import numpy as np
import pandas as pd


class AutoKnotFolderScanner:
    """
    Scant automatisch een map met `.xyz` bestanden en groepeert genummerde
    bestanden (`*1.xyz`, `*2.xyz`, ..., `*N.xyz`) tot een enkele multi-component link.
    """

    @staticmethod
    def discover_knot_groups(knots_dir="knots"):
        if not os.path.exists(knots_dir):
            raise FileNotFoundError(f"Map niet gevonden: {knots_dir}")

        xyz_files = sorted(glob.glob(os.path.join(knots_dir, "*.xyz")))
        groups = {}

        # Matcht zowel '..._nominal.xyz' als genummerde link-componenten '..._nominal1.xyz', '..._nominal2.xyz'
        pattern = re.compile(r"^(.*?)(?:(\d+))?\.xyz$", re.IGNORECASE)

        for fpath in xyz_files:
            fname = os.path.basename(fpath)
            m = pattern.match(fname)
            if m:
                base_prefix = m.group(1).rstrip("_- ")
                comp_num_str = m.group(2)
                # Als het getal direct achter 'N' staat (zoals '_N1024.xyz'), is het de resolutie, geen link-index
                if comp_num_str is not None and not base_prefix.endswith("N"):
                    comp_idx = int(comp_num_str)
                    group_key = base_prefix
                else:
                    comp_idx = 0
                    group_key = fname[:-4]
            else:
                comp_idx = 0
                group_key = fname[:-4]

            groups.setdefault(group_key, []).append((comp_idx, fpath))

        sorted_groups = {}
        for gkey, item_list in sorted(groups.items()):
            item_list.sort(key=lambda x: x[0])
            sorted_groups[gkey] = [fp for _, fp in item_list]

        return sorted_groups

    @staticmethod
    def parse_b0_from_name(group_name, default_b0=0.0200):
        """Leest automatisch B_0 = 2 * a_0 uit een bestandsnaam-tag zoals '_B0200_' (-> 0.0200)."""
        m = re.search(r"_B(\d{4})_", group_name)
        if m:
            return float(int(m.group(1))) / 10000.0
        return default_b0


class VolumetricVortexCylinderEngine:
    """
    Reconstrueert rondom de 1D `.xyz`-coordinaten een daadwerkelijke 3D onsamendrukbare
    vloeistofcilinder van dezelfde vloeistof (rho_0 = 1, Gamma = 1) met straal a_0 = B_0 / 2.
    """

    def __init__(self, file_paths, group_name="Knot", b0_override=None):
        self.group_name = group_name
        self.file_paths = file_paths
        self.b0 = b0_override if b0_override is not None else AutoKnotFolderScanner.parse_b0_from_name(group_name)
        self.a0 = 0.5 * self.b0
        self.gamma = 1.0
        self.rho_0 = 1.0
        self.mu_vel = math.exp(-0.75)  # Translatie-snelheidskern (Saffman)
        self.mu_vol = math.exp(-0.25)  # Volledige 3D cilinder-energiekern (incl. interne rotatie)
        self._load_geometry()

    def _load_geometry(self):
        all_coords, next_idx, prev_idx, comp_ids, arc_ids, comp_sizes = [], [], [], [], [], []
        offset = 0
        for cid, path in enumerate(self.file_paths):
            coords = np.loadtxt(path, dtype=np.float64)[:, :3]
            closure = np.linalg.norm(coords[-1] - coords[0])
            mean_ds = np.mean(np.linalg.norm(np.diff(coords, axis=0), axis=1))
            if closure < 0.1 * mean_ds:
                coords = coords[:-1]

            n_pts = coords.shape[0]
            idx = np.arange(n_pts, dtype=np.int32)
            all_coords.append(coords)
            next_idx.append(offset + np.roll(idx, -1))
            prev_idx.append(offset + np.roll(idx, 1))
            comp_ids.append(np.full(n_pts, cid, dtype=np.int32))
            arc_ids.append(idx)
            comp_sizes.append(n_pts)
            offset += n_pts

        self.pos = np.vstack(all_coords)
        self.next_idx = np.concatenate(next_idx)
        self.prev_idx = np.concatenate(prev_idx)
        self.comp_id = np.concatenate(comp_ids)
        self.arc_idx = np.concatenate(arc_ids)
        self.comp_sizes = np.array(comp_sizes, dtype=np.int32)
        self.node_comp_size = self.comp_sizes[self.comp_id]
        self.n_total = self.pos.shape[0]
        self.n_components = len(self.comp_sizes)

    def evaluate(self, chunk_size=256):
        X = self.pos
        nxt = self.next_idx
        prv = self.prev_idx
        cid = self.comp_id
        aid = self.arc_idx
        node_csize = self.node_comp_size
        n_tot = self.n_total

        dX_f = X[nxt] - X
        dX_b = X - X[prv]
        dX_c = X[nxt] - X[prv]
        ell = np.linalg.norm(dX_f, axis=1)
        ell_b = np.linalg.norm(dX_b, axis=1)
        T_f = dX_f / (ell[:, None] + 1e-15)
        T_b = dX_b / (ell_b[:, None] + 1e-15)
        T = dX_c / (np.linalg.norm(dX_c, axis=1)[:, None] + 1e-15)
        curvature = np.linalg.norm(T_f - T_b, axis=1) / (0.5 * (ell + ell_b) + 1e-15)

        inv_4pi = 0.25 / np.pi
        X_nxt = X[nxt]
        X_mid = 0.5 * (X + X_nxt)
        a_vel2 = (self.mu_vel * self.a0) ** 2
        a_vol2 = (self.mu_vol * self.a0) ** 2

        v_bs = np.zeros_like(X)
        E_kin_vel = 0.0
        E_vol_cyl = 0.0
        I_Gauss = 0.0
        d_min = 1e9

        # Chunked O(N^2) evaluatie voor laag geheugengebruik en hoge snelheid
        for i0 in range(0, n_tot, chunk_size):
            i1 = min(i0 + chunk_size, n_tot)
            Xi = X[i0:i1]
            Ti = T[i0:i1]
            elli = ell[i0:i1]
            cidi = cid[i0:i1]
            aidi = aid[i0:i1]
            ncsizei = node_csize[i0:i1]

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

            same_c = (cidi[:, None] == cid[None, :])
            adiff = np.abs(aidi[:, None] - aid[None, :])
            asteps = np.minimum(adiff, ncsizei[:, None] - adiff)
            r_nl = np.where(same_c & ((asteps * elli[:, None]) < 3.3 * self.b0), 1e9, r_dist)
            d_min = min(d_min, float(np.min(r_nl)))

        v_perp = v_bs - np.sum(v_bs * T, axis=1)[:, None] * T
        v_mag = np.linalg.norm(v_perp, axis=1)

        L_tot = float(np.sum(ell))
        V_cyl = float(np.pi * (self.a0 ** 2) * L_tot)
        E_int_core = float((self.rho_0 * (self.gamma ** 2) * L_tot) / (16.0 * np.pi))
        W_pressure_cyl = float(3.0 * self.rho_0 * (self.gamma ** 2) * L_tot / (16.0 * np.pi))

        x_cross_t = np.cross(X, T) * ell[:, None]
        P_vec = 0.5 * self.rho_0 * self.gamma * np.sum(x_cross_t, axis=0)
        M_vec_center = (1.0 / 3.0) * self.rho_0 * self.gamma * np.sum(np.cross(X, x_cross_t), axis=0)
        M_vec_cyl = M_vec_center + 0.25 * (self.a0 ** 2) * P_vec
        P_norm = float(np.linalg.norm(P_vec))
        M_norm_center = float(np.linalg.norm(M_vec_center))
        M_norm_cyl = float(np.linalg.norm(M_vec_cyl))

        B_star = float(L_tot * np.sum((curvature ** 2) * ell))
        u_rms = float(np.sqrt(np.sum((v_mag ** 2) * ell) / L_tot))
        u_swirl_wall = self.gamma / (2.0 * np.pi * self.a0)
        u_wall_total_rms = float(np.sqrt(u_swirl_wall ** 2 + u_rms ** 2))

        return {
            "Group": self.group_name,
            "M_loops": self.n_components,
            "N_nodes": self.n_total,
            "a0_cyl": self.a0,
            "L": L_tot,
            "V_cyl": V_cyl,
            "Lambda": L_tot / self.a0,
            "d_min": d_min,
            "Clearance": d_min / self.b0,
            "E_kin_vel": E_kin_vel,
            "E_vol_cyl": E_vol_cyl,
            "E_int_core": E_int_core,
            "W_pressure_cyl": W_pressure_cyl,
            "Ratio_Ekin_Eint": E_kin_vel / E_int_core,
            "E_star_L": E_kin_vel / L_tot,
            "Xi_E_vel": E_kin_vel / (V_cyl ** (1.0 / 3.0)),
            "Xi_E_vol_cyl": E_vol_cyl / (V_cyl ** (1.0 / 3.0)),
            "P_norm": P_norm,
            "P_star": P_norm / (L_tot ** 2),
            "M_center": M_norm_center,
            "M_full_cyl": M_norm_cyl,
            "B_star": B_star,
            "u_rms_star": u_rms * L_tot / self.gamma,
            "u_wall_3D_rms": u_wall_total_rms,
            "Dispersion": E_kin_vel / max(P_norm * u_rms, 1e-15),
            "I_Gauss": I_Gauss,
        }


class BlindRatioDiscoveryScanner:
    """Scant alle knoop-paren en kruis-observabelen op blinde wiskundige ratio-treffers."""

    TARGETS = [
        ("1", 1.0),
        ("4/3", 4.0 / 3.0),
        ("sqrt(2)", math.sqrt(2.0)),
        ("3/2", 1.5),
        ("phi (Gulden Snede)", (1.0 + math.sqrt(5.0)) / 2.0),
        ("sqrt(3)", math.sqrt(3.0)),
        ("(3/2)^(5/3)", 1.5 ** (5.0 / 3.0)),
        ("2", 2.0),
        ("9/4 = (3/2)^2", 2.25),
        ("5/2", 2.5),
        ("phi^2", ((1.0 + math.sqrt(5.0)) / 2.0) ** 2),
        ("e", math.e),
        ("3", 3.0),
        ("pi", math.pi),
        ("27/8 = (3/2)^3", 3.375),
        ("4", 4.0),
        ("phi^3", ((1.0 + math.sqrt(5.0)) / 2.0) ** 3),
        ("2*pi", 2.0 * math.pi),
        ("pi^3", math.pi ** 3),
    ]

    KEYS = [
        "L", "V_cyl", "Lambda", "E_kin_vel", "E_vol_cyl", "E_int_core",
        "Ratio_Ekin_Eint", "E_star_L", "Xi_E_vel", "Xi_E_vol_cyl",
        "P_norm", "P_star", "M_center", "M_full_cyl", "B_star",
        "u_rms_star", "Dispersion", "I_Gauss"
    ]

    @classmethod
    def scan(cls, df, max_rel_err=0.01):
        hits = []
        n = len(df)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                ra, rb = df.iloc[i], df.iloc[j]
                for k in cls.KEYS:
                    va, vb = float(ra[k]), float(rb[k])
                    if abs(va) < 1e-12 or vb / va < 0.98:
                        continue
                    ratio = vb / va
                    for t_name, t_val in cls.TARGETS:
                        err = abs(ratio - t_val) / t_val
                        if err <= max_rel_err:
                            hits.append({
                                "Match_Type": "Inter-Knot Ratio (B/A)",
                                "Pair": f"{rb['Group']} / {ra['Group']}",
                                "Observable": k,
                                "Measured": ratio,
                                "Target": t_name,
                                "Target_Val": t_val,
                                "Error_Pct": err * 100.0,
                            })

        # Cross-Observable Coincidence Scan
        for i in range(n):
            for j in range(i + 1, n):
                ra, rb = df.iloc[i], df.iloc[j]
                ratios = {k: float(rb[k]) / float(ra[k]) for k in cls.KEYS if abs(float(ra[k])) > 1e-12}
                k_list = list(ratios.keys())
                for a_idx in range(len(k_list)):
                    for b_idx in range(a_idx + 1, len(k_list)):
                        k1, k2 = k_list[a_idx], k_list[b_idx]
                        if {k1, k2} <= {"L", "V_cyl", "Lambda", "E_int_core"}:
                            continue
                        r1, r2 = ratios[k1], ratios[k2]
                        if abs(r1 - 1.0) > 0.01:
                            err = abs(r1 - r2) / abs(r1)
                            if err <= 0.005:
                                hits.append({
                                    "Match_Type": "Cross-Observable Coincidence",
                                    "Pair": f"{rb['Group']} / {ra['Group']}",
                                    "Observable": f"Ratio({k1}) == Ratio({k2})",
                                    "Measured": r1,
                                    "Target": f"Gelijk aan {k2}",
                                    "Target_Val": r2,
                                    "Error_Pct": err * 100.0,
                                })

        res_df = pd.DataFrame(hits)
        if not res_df.empty:
            res_df.sort_values(by="Error_Pct", ascending=True, inplace=True)
        return res_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--knots-dir", type=str, default="knots")
    args = parser.parse_args()

    groups = AutoKnotFolderScanner.discover_knot_groups(args.knots_dir)
    print(f"Gevonden knoop/link-groepen in '{args.knots_dir}': {len(groups)}")
    rows = []
    for gname, fpaths in groups.items():
        print(f"  * {gname}: {len(fpaths)} component(en) -> {[os.path.basename(p) for p in fpaths]}")
        eng = VolumetricVortexCylinderEngine(fpaths, group_name=gname)
        rows.append(eng.evaluate())

    df_obs = pd.DataFrame(rows)
    df_hits = BlindRatioDiscoveryScanner.scan(df_obs)
    print("\n=== VOLUMETRISCHE 3D CILINDER OBSERVABELEN ===")
    print(df_obs.to_string(index=False))
    print("\n=== AUTOMATISCH GEVONDEN BLINDE RATIO-TREFFERS ===")
    print(df_hits.to_string(index=False))