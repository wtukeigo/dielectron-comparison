#!/usr/bin/env python3
"""Quantitative audit and physical sensitivity analysis of the published CMS Merged Electron BDTs.

Uses the exact XML weights and CSV StandardScaler files from SanghyunKo/ZprimeTo4l
(commit 60cf035c16e40d2477dbca5541b693a57da34ead) across all four Run 2 UL eras.
Produces CSV summaries and response surfaces in results/ for Phase 2 verification
and physical interpretation.
"""

from __future__ import annotations

import csv
import json
import math
import pathlib
import sys
import xml.etree.ElementTree as ET
from typing import Dict, List

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from cms_merged_bdt import (
    SINGLE_TRACK_FEATURES,
    TWO_TRACK_FEATURES,
    WORKING_POINTS,
    load_cms_models,
)


def audit_xml_splits(xml_path: pathlib.Path, feature_names: tuple[str, ...]) -> Dict[str, object]:
    """Count exact tree splits and depth stats directly from the published TMVA XML."""
    root = ET.parse(xml_path).getroot()
    weights = root.find("Weights")
    assert weights is not None
    trees = weights.findall("BinaryTree")
    split_counts = {name: 0 for name in feature_names}
    depth_hist: Dict[int, int] = {}
    leaf_values: List[float] = []
    n_internal = 0

    for bt in trees:
        for node in bt.iter("Node"):
            ivar = int(node.attrib["IVar"])
            depth = int(node.attrib["depth"])
            if ivar >= 0:
                n_internal += 1
                split_counts[feature_names[ivar]] += 1
            else:
                leaf_values.append(float(node.attrib["res"]))
                depth_hist[depth] = depth_hist.get(depth, 0) + 1

    leaf_arr = np.asarray(leaf_values, dtype=np.float64)
    return {
        "n_trees": len(trees),
        "n_internal_nodes": n_internal,
        "n_leaves": len(leaf_values),
        "max_depth": max(depth_hist) if depth_hist else 0,
        "split_counts": split_counts,
        "split_fractions": {
            k: (v / n_internal if n_internal > 0 else 0.0) for k, v in split_counts.items()
        },
        "leaf_mean": float(np.mean(leaf_arr)),
        "leaf_std": float(np.std(leaf_arr)),
        "leaf_min": float(np.min(leaf_arr)),
        "leaf_max": float(np.max(leaf_arr)),
    }


def main() -> int:
    results_dir = pathlib.Path("results")
    results_dir.mkdir(parents=True, exist_ok=True)

    summary_rows = []
    split_rows = []
    full_audit = {"eras": {}}

    for era, wps in WORKING_POINTS.items():
        two_trk, one_trk, _ = load_cms_models(era=era)
        full_audit["eras"][era] = {}

        for cat_key, model, feat_names in [
            ("HasTrk", two_trk, TWO_TRACK_FEATURES),
            ("NoneEt2", one_trk, SINGLE_TRACK_FEATURES),
        ]:
            info = audit_xml_splits(model.xml_path, feat_names)
            info["working_point"] = wps[cat_key]
            info["csv_mean"] = {f: float(m) for f, m in zip(feat_names, model.mean)}
            info["csv_std"] = {f: float(s) for f, s in zip(feat_names, model.std)}
            full_audit["eras"][era][cat_key] = info

            summary_rows.append(
                {
                    "era": era,
                    "category": cat_key,
                    "n_features": model.n_vars,
                    "n_trees": info["n_trees"],
                    "max_depth": info["max_depth"],
                    "n_internal_nodes": info["n_internal_nodes"],
                    "n_leaves": info["n_leaves"],
                    "working_point": wps[cat_key],
                }
            )
            for idx, fname in enumerate(feat_names):
                split_rows.append(
                    {
                        "era": era,
                        "category": cat_key,
                        "feature_index": idx,
                        "feature_name": fname,
                        "csv_mean": float(model.mean[idx]),
                        "csv_std": float(model.std[idx]),
                        "n_splits": info["split_counts"][fname],
                        "split_fraction": info["split_fractions"][fname],
                    }
                )

    # Save audit CSVs & JSON
    with (results_dir / "cms_bdt_model_audit.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    with (results_dir / "cms_bdt_feature_splits.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(split_rows[0].keys()))
        w.writeheader()
        w.writerows(split_rows)

    (results_dir / "cms_bdt_audit.json").write_text(json.dumps(full_audit, indent=2))

    # 1D and 2D exact decision-surface sweeps for 20UL16 and 20UL18 (published models)
    two16, one16, wp16 = load_cms_models("20UL16")
    two18, one18, wp18 = load_cms_models("20UL18")

    # Baseline physical points (clearly documented, not MC events):
    # Two-track: [alphaCalo, union5x5covIeIe, union5x5dEtaIn, union5x5dPhiIn, alphaTrack, normalizedDParaIn]
    # Representative merged-like baseline: aligned at 45 deg (0.785 rad), covIeIe=2.5, CoG centered between tracks (dv/dR=0.5)
    base_2trk_siglike = np.array([0.785, 2.5, 0.008, 0.008, 0.785, 0.50], dtype=np.float64)
    # Representative bkg-like baseline: brem/conversion along phi (alpha=0), narrow covIeIe=0.6, CoG near primary track (dv/dR=0.05)
    base_2trk_bkglike = np.array([0.0, 0.6, 0.0, 0.0, 0.0, 0.05], dtype=np.float64)

    # Single-track: [full5x5_sigIeIe, full5x5_E1x5oE5x5, dEtaInSeed, dPhiIn, EOverP]
    # Representative isolated single electron baseline: sigIeIe=0.0091, E1x5/E5x5=0.84, dEta=0, dPhi=0, E/p=1.0
    base_1trk_single = np.array([0.0091, 0.84, 0.0, 0.0, 1.0], dtype=np.float64)
    # Representative merged single-track baseline: slightly broader sigIeIe=0.0096, lower E1x5/E5x5=0.72, dPhi=0.004, E/p=2.0
    base_1trk_merged = np.array([0.0096, 0.72, 0.0005, 0.004, 2.0], dtype=np.float64)

    # 1D sweeps
    profile_rows = []
    sweeps_2trk = [
        (5, "normalizedDParaIn", np.linspace(-0.5, 1.5, 201)),
        (4, "alphaTrack", np.linspace(-math.pi / 2, math.pi / 2, 201)),
        (0, "alphaCalo", np.linspace(-math.pi / 2, math.pi / 2, 201)),
        (1, "union5x5covIeIe", np.linspace(0.0, 10.0, 201)),
    ]
    for fidx, fname, grid in sweeps_2trk:
        for bname, base in [("merged_ref", base_2trk_siglike), ("single_brem_ref", base_2trk_bkglike)]:
            X = np.tile(base, (len(grid), 1))
            X[:, fidx] = grid
            s16 = two16.predict_score(X)
            s18 = two18.predict_score(X)
            for v, y16, y18 in zip(grid, s16, s18):
                profile_rows.append(
                    {
                        "category": "HasTrk",
                        "baseline": bname,
                        "feature": fname,
                        "value": float(v),
                        "score_20UL16": float(y16),
                        "score_20UL18": float(y18),
                    }
                )

    sweeps_1trk = [
        (4, "EOverP", np.linspace(0.5, 4.0, 201)),
        (1, "full5x5_E1x5oE5x5", np.linspace(0.45, 1.0, 201)),
        (0, "full5x5_sigIeIe", np.linspace(0.007, 0.013, 201)),
        (3, "dPhiIn", np.linspace(-0.025, 0.025, 201)),
        (2, "dEtaInSeed", np.linspace(-0.008, 0.008, 201)),
    ]
    for fidx, fname, grid in sweeps_1trk:
        for bname, base in [("merged_ref", base_1trk_merged), ("single_ele_ref", base_1trk_single)]:
            X = np.tile(base, (len(grid), 1))
            X[:, fidx] = grid
            s16 = one16.predict_score(X)
            s18 = one18.predict_score(X)
            for v, y16, y18 in zip(grid, s16, s18):
                profile_rows.append(
                    {
                        "category": "NoneEt2",
                        "baseline": bname,
                        "feature": fname,
                        "value": float(v),
                        "score_20UL16": float(y16),
                        "score_20UL18": float(y18),
                    }
                )

    with (results_dir / "cms_bdt_1d_profiles.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(profile_rows[0].keys()))
        w.writeheader()
        w.writerows(profile_rows)

    # 2D exact decision surfaces for 20UL18
    # (A) Two-track: alphaTrack vs alphaCalo (at dv/dR=0.5, covIeIe=2.5)
    a_grid = np.linspace(-math.pi / 2, math.pi / 2, 121)
    AA_trk, AA_calo = np.meshgrid(a_grid, a_grid, indexing="xy")
    X_alpha = np.tile(base_2trk_siglike, (AA_trk.size, 1))
    X_alpha[:, 4] = AA_trk.ravel()
    X_alpha[:, 0] = AA_calo.ravel()
    Z_alpha_18 = two18.predict_score(X_alpha).reshape(AA_trk.shape)

    # (B) Two-track: normalizedDParaIn vs union5x5covIeIe (at alphaTrack=alphaCalo=0.785)
    dv_grid = np.linspace(-0.4, 1.4, 121)
    cov_grid = np.linspace(0.0, 8.0, 121)
    DD_v, CC_ee = np.meshgrid(dv_grid, cov_grid, indexing="xy")
    X_dvcov = np.tile(base_2trk_siglike, (DD_v.size, 1))
    X_dvcov[:, 5] = DD_v.ravel()
    X_dvcov[:, 1] = CC_ee.ravel()
    Z_dvcov_18 = two18.predict_score(X_dvcov).reshape(DD_v.shape)

    # (C) Single-track: E/p vs E1x5/E5x5 (at sigIeIe=0.0091, dEta=0, dPhi=0.002)
    ep_grid = np.linspace(0.5, 4.0, 121)
    e15_grid = np.linspace(0.45, 0.98, 121)
    EE_p, EE_15 = np.meshgrid(ep_grid, e15_grid, indexing="xy")
    X_1trk = np.tile(base_1trk_single, (EE_p.size, 1))
    X_1trk[:, 4] = EE_p.ravel()
    X_1trk[:, 1] = EE_15.ravel()
    X_1trk[:, 3] = 0.002
    Z_1trk_18 = one18.predict_score(X_1trk).reshape(EE_p.shape)

    np.savez(
        results_dir / "cms_bdt_2d_surfaces.npz",
        a_grid=a_grid,
        Z_alpha_18=Z_alpha_18,
        dv_grid=dv_grid,
        cov_grid=cov_grid,
        Z_dvcov_18=Z_dvcov_18,
        ep_grid=ep_grid,
        e15_grid=e15_grid,
        Z_1trk_18=Z_1trk_18,
        wp18_two=wp18["HasTrk"],
        wp18_one=wp18["NoneEt2"],
        wp16_two=wp16["HasTrk"],
        wp16_one=wp16["NoneEt2"],
    )

    print("CMS BDT Model Audit Summary:")
    for row in summary_rows:
        print(
            f"  {row['era']:9s} {row['category']:7s}: NTrees={row['n_trees']:3d}, "
            f"maxDepth={row['max_depth']}, splits={row['n_internal_nodes']:4d}, WP={row['working_point']:.3f}"
        )
    print("\n20UL18 Split Fractions:")
    for cat in ("HasTrk", "NoneEt2"):
        sf = full_audit["eras"]["20UL18"][cat]["split_fractions"]
        print(f"  [{cat}] " + ", ".join(f"{k}={v*100:.1f}%" for k, v in sf.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
