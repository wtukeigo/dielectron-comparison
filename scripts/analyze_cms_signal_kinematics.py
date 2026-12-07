#!/usr/bin/env python3
"""Pilot truth-level kinematics for pp -> X -> YY -> 4e across the 6 CMS benchmark mass points.

Generates 1,000 events per mass point (seed=20261207) via exact two-body relativistic
decays (isotropic X->YY and Y->e+e-, with a mild Gaussian longitudinal rapidity
y_X ~ N(0, 0.8^2) for lab-frame kinematics). Clearly labeled as truth-level phase-space
kinematics (NOT Geant4 detector simulation) for mapping CMS Fig. 4 regimes and comparing
kinematic coverage against ATLAS H->gamma*gamma->e+e-gamma.
"""

from __future__ import annotations

import csv
import math
import pathlib
import sys
from typing import Dict, List

import numpy as np

MASS_POINTS = [
    (250.0, 1.0),
    (250.0, 10.0),
    (750.0, 1.0),
    (750.0, 10.0),
    (2000.0, 1.0),
    (2000.0, 10.0),
]
N_EVENTS_PER_POINT = 1000
SEED = 20261207


def boost_four_vectors(p4: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """Lorentz boost p4 (N, 4) = [E, px, py, pz] by velocity beta (N, 3)."""
    b2 = np.sum(beta * beta, axis=1, keepdims=True)
    gamma = 1.0 / np.sqrt(np.clip(1.0 - b2, 1e-15, 1.0))
    bp = np.sum(beta * p4[:, 1:], axis=1, keepdims=True)
    e_new = gamma * (p4[:, :1] + bp)
    factor = np.where(b2 > 1e-15, (gamma - 1.0) / np.where(b2 > 1e-15, b2, 1.0), 0.5)
    p_new = p4[:, 1:] + (factor * bp + gamma * p4[:, :1]) * beta
    return np.hstack([e_new, p_new])


def two_body_decay_rest(mass_parent: float, n: int, rng: np.random.Generator, m_child: float = 0.0):
    """Return (p4_1, p4_2) in parent rest frame for isotropic 2-body decay."""
    e = 0.5 * mass_parent
    p = math.sqrt(max(0.0, e * e - m_child * m_child))
    cos_th = rng.uniform(-1.0, 1.0, size=n)
    sin_th = np.sqrt(np.clip(1.0 - cos_th * cos_th, 0.0, 1.0))
    phi = rng.uniform(-math.pi, math.pi, size=n)
    px = p * sin_th * np.cos(phi)
    py = p * sin_th * np.sin(phi)
    pz = p * cos_th
    e_arr = np.full(n, e)
    p1 = np.column_stack([e_arr, px, py, pz])
    p2 = np.column_stack([e_arr, -px, -py, -pz])
    return p1, p2


def p4_to_pt_eta_phi(p4: np.ndarray):
    px, py, pz = p4[:, 1], p4[:, 2], p4[:, 3]
    pt = np.hypot(px, py)
    p = np.sqrt(px * px + py * py + pz * pz)
    eta = 0.5 * np.log(np.clip(p + pz, 1e-12, None) / np.clip(p - pz, 1e-12, None))
    phi = np.arctan2(py, px)
    return pt, eta, phi


def simulate_mass_point(mx: float, my: float, n: int, rng: np.random.Generator) -> Dict[str, np.ndarray]:
    # X -> Y1 + Y2 in X rest frame, then longitudinal boost y_X ~ Normal(0, 0.8)
    y1_x, y2_x = two_body_decay_rest(mx, n, rng, m_child=my)
    yx = rng.normal(0.0, 0.8, size=n)
    bz_x = np.tanh(yx)
    beta_x = np.column_stack([np.zeros(n), np.zeros(n), bz_x])
    y1_lab = boost_four_vectors(y1_x, beta_x)
    y2_lab = boost_four_vectors(y2_x, beta_x)

    # Decay both Y -> e+ e-
    all_dr, all_pt, all_m, all_z, all_gamma, all_eb = [], [], [], [], [], []
    for y_lab in (y1_lab, y2_lab):
        e1_y, e2_y = two_body_decay_rest(my, n, rng, m_child=0.000511)
        beta_y = y_lab[:, 1:] / y_lab[:, :1]
        e1 = boost_four_vectors(e1_y, beta_y)
        e2 = boost_four_vectors(e2_y, beta_y)

        pt1, eta1, phi1 = p4_to_pt_eta_phi(e1)
        pt2, eta2, phi2 = p4_to_pt_eta_phi(e2)
        dphi = np.arctan2(np.sin(phi1 - phi2), np.cos(phi1 - phi2))
        dr = np.hypot(eta1 - eta2, dphi)
        pt_y, eta_y, _ = p4_to_pt_eta_phi(y_lab)
        z_share = np.minimum(e1[:, 0], e2[:, 0]) / (e1[:, 0] + e2[:, 0])
        gamma_y = y_lab[:, 0] / my
        in_eb = (np.abs(eta1) < 1.4442) & (np.abs(eta2) < 1.4442) & (pt_y > 20.0)

        all_dr.append(dr)
        all_pt.append(pt_y)
        all_m.append(np.full(n, my))
        all_z.append(z_share)
        all_gamma.append(gamma_y)
        all_eb.append(in_eb)

    return {
        "dr": np.concatenate(all_dr),
        "pt_y": np.concatenate(all_pt),
        "m_y": np.concatenate(all_m),
        "z_share": np.concatenate(all_z),
        "gamma_y": np.concatenate(all_gamma),
        "in_eb": np.concatenate(all_eb),
    }


def main() -> int:
    rng = np.random.default_rng(SEED)
    out_dir = pathlib.Path("results")
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_rows: List[Dict[str, float]] = []
    arrays = {}
    for mx, my in MASS_POINTS:
        res = simulate_mass_point(mx, my, N_EVENTS_PER_POINT, rng)
        eb = res["in_eb"]
        dr_eb = res["dr"][eb]
        pt_eb = res["pt_y"][eb]
        g_eb = res["gamma_y"][eb]
        key = f"X{int(mx)}_Y{int(my)}"
        arrays[f"{key}_dr_eb"] = dr_eb
        arrays[f"{key}_pt_eb"] = pt_eb
        arrays[f"{key}_z_eb"] = res["z_share"][eb]

        summary_rows.append(
            {
                "mX_GeV": mx,
                "mY_GeV": my,
                "n_pairs_total": int(len(res["dr"])),
                "n_pairs_EB_pt20": int(np.sum(eb)),
                "eb_acceptance_frac": float(np.mean(eb)),
                "median_gammaL_EB": float(np.median(g_eb)),
                "median_pT_Y_EB_GeV": float(np.median(pt_eb)),
                "q10_dR_EB": float(np.quantile(dr_eb, 0.10)),
                "median_dR_EB": float(np.median(dr_eb)),
                "q90_dR_EB": float(np.quantile(dr_eb, 0.90)),
                "frac_dR_lt_0p01_single_trk_regime": float(np.mean(dr_eb < 0.01)),
                "frac_dR_0p01_to_0p05_merged_2trk_regime": float(np.mean((dr_eb >= 0.01) & (dr_eb < 0.05))),
                "frac_dR_0p05_to_0p10_transition": float(np.mean((dr_eb >= 0.05) & (dr_eb < 0.10))),
                "frac_dR_ge_0p10_resolved_regime": float(np.mean(dr_eb >= 0.10)),
            }
        )

    with (out_dir / "cms_signal_kinematics_summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    np.savez(out_dir / "cms_signal_kinematics_pilot.npz", **arrays)

    print("CMS X -> YY -> 4e Pilot Truth Kinematics (1,000 events / mass point, EB |eta|<1.4442, pT_Y>20 GeV):")
    for r in summary_rows:
        print(
            f"  (mX={r['mX_GeV']:4.0f}, mY={r['mY_GeV']:2.0f}): med_gamma={r['median_gammaL_EB']:6.1f}, "
            f"med_dR={r['median_dR_EB']:.4f}, "
            f"dR<0.01: {100*r['frac_dR_lt_0p01_single_trk_regime']:5.1f}%, "
            f"0.01-0.05: {100*r['frac_dR_0p01_to_0p05_merged_2trk_regime']:5.1f}%, "
            f">=0.10: {100*r['frac_dR_ge_0p10_resolved_regime']:5.1f}%"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
