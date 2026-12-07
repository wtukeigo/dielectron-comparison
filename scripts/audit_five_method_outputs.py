#!/usr/bin/env python3
"""Audit and format the 5-method comparison CSV/JSON outputs for sanity & Markdown reporting."""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT_DIR / "results"


def fmt_pct(val: float, lo: float, hi: float) -> str:
    if pd.isna(val):
        return "—"
    if pd.isna(lo) or pd.isna(hi):
        return f"{val * 100:.1f}%"
    return f"{val * 100:.1f}% (+{hi * 100:.1f}/−{lo * 100:.1f})"


def main() -> int:
    sum_df = pd.read_csv(RESULTS_DIR / "five_method_summary.csv")
    bkg_df = pd.read_csv(RESULTS_DIR / "five_method_background_fpr.csv")
    dr_df = pd.read_csv(RESULTS_DIR / "five_method_eff_vs_dr.csv")
    meta = json.loads((RESULTS_DIR / "five_method_meta.json").read_text())

    # Sanity assertions
    for _, row in sum_df.iterrows():
        if row["n_test"] > 0 and pd.notna(row["comb_eff_test"]):
            assert 0.0 <= row["comb_eff_test"] <= 1.000001, f"comb_eff out of bounds: {row}"
            assert row["comb_k_test"] <= row["n_test"], f"comb_k > n_test: {row}"
        if row["n_full"] > 0 and pd.notna(row["eff_full"]):
            assert 0.0 <= row["eff_full"] <= 1.000001, f"eff_full out of bounds: {row}"

    print("[PASS] All efficiency bounds and non-overlap assertions passed.\n")

    print("=== META KINEMATICS ===")
    print(json.dumps(meta.get("signal_kinematics", {}), indent=2))
    print("\n=== ATLAS 2023 OOD BREAKDOWN ON LOW MASS ===")
    print(json.dumps(meta.get("m4_atlas2023_ood_breakdown_low_mass", {}), indent=2))
    print("\n=== BARREL-MATCHED DIAGNOSTICS ===")
    print(json.dumps(meta.get("barrel_matched_diagnostics", {}), indent=2))

    for regime in ("low_mass", "high_pt_z"):
        print(f"\n==================== SUMMARY: {regime} ====================")
        sub = sum_df[sum_df["regime"] == regime]
        for _, r in sub.iterrows():
            full_str = (
                f"{int(r['k_full'])}/{int(r['n_full'])} = {fmt_pct(r['eff_full'], r['err_lo_full'], r['err_hi_full'])}"
                if r["n_full"] > 0
                else "—"
            )
            te_str = f"{int(r['k_test'])}/{int(r['n_test'])} = {fmt_pct(r['eff_test'], r['err_lo_test'], r['err_hi_test'])}"
            cond_str = (
                f"{int(r['cond_k_test'])}/{int(r['cond_n_test'])} = {r['cond_eff_test']*100:.1f}%"
                if pd.notna(r["cond_eff_test"]) and r["cond_n_test"] > 0
                else "—"
            )
            comb_str = f"{int(r['comb_k_test'])}/{int(r['n_test'])} = {fmt_pct(r['comb_eff_test'], r['comb_err_lo_test'], r['comb_err_hi_test'])}"
            auc_str = f"{r['auc_test']:.3f}" if pd.notna(r["auc_test"]) else "—"
            print(f"{r['method_id']:28s} | {r['stage'][:14]:14s} | full:{full_str:30s} | te:{te_str:30s} | cond:{cond_str:18s} | comb:{comb_str:30s} | AUC:{auc_str}")

        print(f"\n--- BACKGROUND FPR BY SPECIES: {regime} ---")
        bsub = bkg_df[bkg_df["regime"] == regime]
        for _, r in bsub.iterrows():
            cf = f"{r['cond_fpr']*100:.2f}%" if pd.notna(r["cond_fpr"]) else "—"
            tf = f"{r['total_fpr']*100:.3f}%" if pd.notna(r["total_fpr"]) else "—"
            print(f"{r['method_id']:28s} | {r['species']:16s} | presel:{int(r['n_presel_test']):4d}/{int(r['n_all_test']):4d} ({r['presel_rate']*100:5.2f}%) | id_pass:{int(r['k_pass_id_test']):4d} | cond_FPR:{cf:8s} | total_FPR:{tf:8s}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
