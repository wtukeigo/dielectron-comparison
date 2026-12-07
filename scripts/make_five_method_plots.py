#!/usr/bin/env python3
"""Generate publication-grade Japanese colloquium figures for the 5-method comparison.

Reads outputs produced by scripts/run_five_method_comparison.py:
  - results/five_method_summary.csv
  - results/five_method_eff_vs_dr.csv
  - results/five_method_background_fpr.csv
  - results/five_method_meta.json

Generates (vector PDF + 300 dpi PNG):
  - plots/fig6_five_method_eff_vs_dr.{pdf,png}
  - plots/fig7_five_method_summary_and_bkg.{pdf,png}
"""

from __future__ import annotations

import json
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT_DIR / "results"
PLOTS_DIR = ROOT_DIR / "plots"
PLOTS_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Hiragino Sans", "Hiragino Kaku Gothic ProN", "Yu Gothic", "Noto Sans CJK JP", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "font.size": 10.0,
        "axes.titlesize": 10.5,
        "axes.labelsize": 10.0,
        "legend.fontsize": 8.2,
        "xtick.labelsize": 9.0,
        "ytick.labelsize": 9.0,
        "axes.linewidth": 0.9,
        "grid.alpha": 0.28,
        "grid.linestyle": "--",
        "savefig.bbox": "tight",
    }
)

STYLES = {
    "M0_Resolved2e": {
        "label": "標準2電子 (ATLAS Resolved LHMedium)",
        "color": "#333333",
        "marker": "o",
        "ls": "--",
        "lw": 1.9,
        "zorder": 6,
    },
    "M1_CMS2015": {
        "label": "M1: 旧 CMS 2015 [移植・代理]",
        "color": "#882255",
        "marker": "v",
        "ls": ":",
        "lw": 1.6,
        "zorder": 3,
    },
    "M2a_CMS2026_TwoTrack": {
        "label": "M2a: 新 CMS 2026 Two-track のみ [移植・代理]",
        "color": "#0072B2",
        "marker": "s",
        "ls": "-.",
        "lw": 1.7,
        "zorder": 4,
    },
    "M2b_CMS2026_Combined": {
        "label": "M2b: 新 CMS 2026 Two+Single-track [移植・代理]",
        "color": "#56B4E9",
        "marker": "D",
        "ls": "-",
        "lw": 2.0,
        "zorder": 5,
    },
    "M3_ATLAS2021": {
        "label": "M3: ATLAS 2021 (原論文事前選別＋代理)",
        "color": "#E69F00",
        "marker": "^",
        "ls": "-",
        "lw": 1.7,
        "zorder": 4,
    },
    "M4_ATLAS2023_Full": {
        "label": "M4: ATLAS 2023 App. A.1 (小半径ジェット＋10/11変数代理)",
        "color": "#D55E00",
        "marker": "P",
        "ls": "-",
        "lw": 2.0,
        "zorder": 5,
    },
    "M5_ATLAS2026": {
        "label": "M5: ATLAS 2026 LightGBM相当 (pT>0.5＋5 pointing代理)",
        "color": "#009E73",
        "marker": "*",
        "ls": "-",
        "lw": 2.1,
        "ms": 7.5,
        "zorder": 6,
    },
}


def get_trained_methods(sum_df: pd.DataFrame, regime: str) -> set:
    """Return method IDs that had an actually trained surrogate ID (or M0 baseline) in this regime."""
    ok = {"M0_Resolved2e"}
    sub = sum_df[(sum_df["regime"] == regime) & (sum_df["stage"].str.contains("最終代理ID"))]
    for _, r in sub.iterrows():
        if pd.notna(r["eff_test"]) and int(r["k_test"]) > 0:
            ok.add(r["method_id"])
    return ok


def make_fig6_eff_vs_dr(sum_df: pd.DataFrame, dr_df: pd.DataFrame, meta: dict) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.4, 9.4), sharey=True)

    n_tot_map = {
        ("low_mass", "presel"): int(sum_df[(sum_df["regime"] == "low_mass") & (sum_df["method_id"] == "M0_Resolved2e")].iloc[0]["n_full"]),
        ("low_mass", "id"): int(sum_df[(sum_df["regime"] == "low_mass") & (sum_df["method_id"] == "M0_Resolved2e")].iloc[0]["n_test"]),
        ("high_pt_z", "presel"): int(sum_df[(sum_df["regime"] == "high_pt_z") & (sum_df["method_id"] == "M0_Resolved2e")].iloc[0]["n_full"]),
        ("high_pt_z", "id"): int(sum_df[(sum_df["regime"] == "high_pt_z") & (sum_df["method_id"] == "M0_Resolved2e")].iloc[0]["n_test"]),
    }

    panel_specs = [
        (
            axes[0, 0],
            "low_mass",
            "presel",
            "(a) 低質量信号 ($H\\to\\gamma^*\\gamma\\to e^+e^-\\gamma$): 事前選別（候補回収）",
            "comb_presel_eff_full",
            "comb_presel_lo_full",
            "comb_presel_hi_full",
            "n_full",
            (0.0, 0.35),
            (0.03, 0.96, "top"),
        ),
        (
            axes[0, 1],
            "low_mass",
            "id",
            "(b) 低質量信号 ($H\\to\\gamma^*\\gamma\\to e^+e^-\\gamma$): 最終代理ID (10% FPR較正・Test)",
            "comb_id_eff_test",
            "comb_id_lo_test",
            "comb_id_hi_test",
            "n_test",
            (0.0, 0.35),
            (0.03, 0.96, "top"),
        ),
        (
            axes[1, 0],
            "high_pt_z",
            "presel",
            "(c) 高 $p_T$ オンシェル $Z\\to e^+e^-$ ($p_{T,Z}>450$ GeV): 事前選別（候補回収）",
            "comb_presel_eff_full",
            "comb_presel_lo_full",
            "comb_presel_hi_full",
            "n_full",
            (0.12, 0.48),
            (0.03, 0.04, "bottom"),
        ),
        (
            axes[1, 1],
            "high_pt_z",
            "id",
            "(d) 高 $p_T$ オンシェル $Z\\to e^+e^-$ ($p_{T,Z}>450$ GeV): 最終代理ID (10% FPR較正・Test)",
            "comb_id_eff_test",
            "comb_id_lo_test",
            "comb_id_hi_test",
            "n_test",
            (0.12, 0.48),
            (0.03, 0.04, "bottom"),
        ),
    ]

    methods_order = [
        "M0_Resolved2e",
        "M1_CMS2015",
        "M2a_CMS2026_TwoTrack",
        "M2b_CMS2026_Combined",
        "M3_ATLAS2021",
        "M4_ATLAS2023_Full",
        "M5_ATLAS2026",
    ]

    for ax, regime, stage_kind, title, ycol, locol, hicol, ncol, xlim, (bx, by, bva) in panel_specs:
        sub_r = dr_df[dr_df["regime"] == regime]
        n_plot = int(sub_r[sub_r["method_id"] == "M0_Resolved2e"][ncol].sum())
        n_tot = n_tot_map[(regime, stage_kind)]
        trained_set = get_trained_methods(sum_df, regime)

        for m_i, mid in enumerate(methods_order):
            if stage_kind == "id" and mid not in trained_set:
                continue
            st = STYLES[mid]
            d = sub_r[(sub_r["method_id"] == mid) & (sub_r[ncol] >= 3)].sort_values("dr_mid")
            if d.empty:
                continue
            jitter = (m_i - 3) * (0.0018 if regime == "low_mass" else 0.0022)
            x = d["dr_mid"].to_numpy() + jitter
            y = d[ycol].to_numpy() * 100.0
            ylo = d[locol].to_numpy() * 100.0
            yhi = d[hicol].to_numpy() * 100.0
            ax.errorbar(
                x,
                y,
                yerr=[ylo, yhi],
                label=st["label"],
                color=st["color"],
                marker=st["marker"],
                linestyle=st["ls"],
                linewidth=st["lw"],
                markersize=st.get("ms", 5.2),
                capsize=2.2,
                elinewidth=1.0,
                zorder=st["zorder"],
            )

        ax.set_title(title, pad=8, fontweight="bold")
        ax.set_xlim(*xlim)
        ax.set_ylim(-3.0, 108.0)
        ax.set_xlabel("生成電子対の開き角 $\\Delta R_{ee}^{\\mathrm{true}}$")
        if ax in (axes[0, 0], axes[1, 0]):
            ax.set_ylabel("結合回収効率 (Resolved + 排他 Merged) [%]")
        ax.grid(True)

        denom_txt = (
            f"図示域 ($\\Delta R<0.5$): $N={n_plot:,}$ / 全分母 $N_{{\\mathrm{{tot}}}}={n_tot:,}$ 対\n"
            "ATLAS DAOD_PHYSLITE (13 TeV Geant4) | 68% Clopper-Pearson"
        )
        if regime == "low_mass" and stage_kind == "presel":
            denom_txt += "\n注: M4 は $p_T>450, 60<m<120$ 窓により適用範囲外 (+0.0%)"
        elif regime == "low_mass" and stage_kind == "id":
            denom_txt += "\n注: M1 は事前選別で背景残存極小(代理ID未学習); M4 は適用範囲外"
        elif regime == "high_pt_z" and stage_kind == "presel":
            denom_txt += "\n注: M1 は $m_{ee}<1.5$ GeV 窓によりほぼ適用範囲外 (+0.9%)"
        elif regime == "high_pt_z" and stage_kind == "id":
            denom_txt += "\n注: M4(背景99.99%除去)・M3・M1 は事前選別後候補極小のため代理ID未学習（左図参照）"
        ax.text(
            bx,
            by,
            denom_txt,
            transform=ax.transAxes,
            fontsize=7.6,
            va=bva,
            ha="left",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.93),
        )

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        ncol=2,
        frameon=True,
        facecolor="white",
        edgecolor="#cccccc",
        bbox_to_anchor=(0.5, -0.015),
    )
    fig.suptitle(
        "5手法による近接電子対の結合回収効率比較（共通生成電子対分母・Resolved 2e 重複除外・2信号領域分離）",
        fontsize=12.0,
        fontweight="bold",
        y=0.995,
    )
    fig.tight_layout(rect=[0.0, 0.085, 1.0, 0.965])

    for ext in ("pdf", "png"):
        out = PLOTS_DIR / f"fig6_five_method_eff_vs_dr.{ext}"
        fig.savefig(out, dpi=300 if ext == "png" else None)
    plt.close(fig)
    print("[OK] Saved plots/fig6_five_method_eff_vs_dr.{pdf,png}")


def make_fig7_summary_and_bkg(sum_df: pd.DataFrame, bkg_df: pd.DataFrame, meta: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 6.8), gridspec_kw={"width_ratios": [1.32, 1.0]})

    methods = [
        ("M1_CMS2015", "M1: 旧 CMS 2015\n[移植・代理]"),
        ("M2a_CMS2026_TwoTrack", "M2a: 新 CMS 2026\nTwo-track のみ [移植・代理]"),
        ("M2b_CMS2026_Combined", "M2b: 新 CMS 2026\nTwo+Single [移植・代理]"),
        ("M3_ATLAS2021", "M3: ATLAS 2021\n[原論文事前選別＋代理]"),
        ("M4_ATLAS2023_Full", "M4: ATLAS 2023 App.A.1\n[小半径ジェット＋10/11代理]"),
        ("M5_ATLAS2026", "M5: ATLAS 2026\n[LightGBM相当代理]"),
    ]

    y_pos = np.arange(len(methods))
    h = 0.36

    def get_row(regime: str, mid: str, stage_sub: str):
        sub = sum_df[(sum_df["regime"] == regime) & (sum_df["method_id"] == mid) & (sum_df["stage"].str.contains(stage_sub))]
        return sub.iloc[0] if len(sub) > 0 else None

    res_low = get_row("low_mass", "M0_Resolved2e", "基準")
    res_high = get_row("high_pt_z", "M0_Resolved2e", "基準")
    base_low = float(res_low["eff_test"]) * 100.0
    base_high = float(res_high["eff_test"]) * 100.0

    # Plot base bars first
    ax1.barh(y_pos - h / 2, [base_low] * len(methods), height=h, color="#4C72B0", alpha=0.35, edgecolor="#4C72B0", label="低質量: 基準 Resolved 2e (LHMedium)")
    ax1.barh(y_pos + h / 2, [base_high] * len(methods), height=h, color="#DD8452", alpha=0.35, edgecolor="#DD8452", label="高$p_T$ $Z$: 基準 Resolved 2e (LHMedium)")

    # Dummy legend entries for solid (trained ID) vs hatched (preselection-only)
    ax1.barh([-10], [0], height=h, color="#0072B2", edgecolor="#004C77", label="低質量: 排他 Merged 最終代理ID (10% FPR較正)")
    ax1.barh([-10], [0], height=h, color="#D55E00", edgecolor="#8C3B00", label="高$p_T$ $Z$: 排他 Merged 最終代理ID (10% FPR較正)")
    ax1.barh([-10], [0], height=h, color="white", hatch="///", edgecolor="#444444", label="斜線: 事前選別のみ（背景残存極小で代理BDT未学習）")

    for idx, (mid, _) in enumerate(methods):
        # Low-mass bar
        rl_id = get_row("low_mass", mid, "最終代理ID")
        rl_pr = get_row("low_mass", mid, "追加候補回収")
        l_trained = (rl_id is not None) and pd.notna(rl_id["eff_test"]) and int(rl_id["k_test"]) > 0
        if l_trained:
            add_v = float(rl_id["eff_test"]) * 100.0
            elo = float(rl_id["comb_err_lo_test"]) * 100.0
            ehi = float(rl_id["comb_err_hi_test"]) * 100.0
            ax1.barh(y_pos[idx] - h / 2, add_v, left=base_low, height=h, color="#0072B2", edgecolor="#004C77")
            ax1.errorbar(base_low + add_v, y_pos[idx] - h / 2, xerr=[[elo], [ehi]], fmt="none", ecolor="#111", lw=1.0, capsize=2.5)
            ax1.text(base_low + add_v + ehi + 1.0, y_pos[idx] - h / 2, f"{base_low+add_v:.1f}% (+{add_v:.1f}%)", va="center", fontsize=8.0, color="#004C77")
        elif mid == "M4_ATLAS2023_Full":
            elo = float(res_low["err_lo_test"]) * 100.0
            ehi = float(res_low["err_hi_test"]) * 100.0
            ax1.errorbar(base_low, y_pos[idx] - h / 2, xerr=[[elo], [ehi]], fmt="none", ecolor="#111", lw=1.0, capsize=2.5)
            ax1.text(base_low + ehi + 1.0, y_pos[idx] - h / 2, f"{base_low:.1f}% (適用範囲外: +0.0%)", va="center", fontsize=8.0, color="#555555")
        else:
            # Preselection-only (e.g. M1 low-mass: background already <0.1%)
            add_v = float(rl_pr["eff_test"]) * 100.0
            elo = float(rl_pr["comb_err_lo_test"]) * 100.0
            ehi = float(rl_pr["comb_err_hi_test"]) * 100.0
            ax1.barh(y_pos[idx] - h / 2, add_v, left=base_low, height=h, color="#A6CEE3", hatch="///", edgecolor="#004C77")
            ax1.errorbar(base_low + add_v, y_pos[idx] - h / 2, xerr=[[elo], [ehi]], fmt="none", ecolor="#111", lw=1.0, capsize=2.5)
            ax1.text(base_low + add_v + ehi + 1.0, y_pos[idx] - h / 2, f"{base_low+add_v:.1f}% (+{add_v:.1f}%, 事前選別のみ)", va="center", fontsize=7.8, color="#004C77")

        # High-pT Z bar
        rh_id = get_row("high_pt_z", mid, "最終代理ID")
        rh_pr = get_row("high_pt_z", mid, "追加候補回収")
        h_trained = (rh_id is not None) and pd.notna(rh_id["eff_test"]) and int(rh_id["k_test"]) > 0
        if h_trained:
            add_v = float(rh_id["eff_test"]) * 100.0
            elo = float(rh_id["comb_err_lo_test"]) * 100.0
            ehi = float(rh_id["comb_err_hi_test"]) * 100.0
            ax1.barh(y_pos[idx] + h / 2, add_v, left=base_high, height=h, color="#D55E00", edgecolor="#8C3B00")
            ax1.errorbar(base_high + add_v, y_pos[idx] + h / 2, xerr=[[elo], [ehi]], fmt="none", ecolor="#111", lw=1.0, capsize=2.5)
            ax1.text(base_high + add_v + ehi + 1.0, y_pos[idx] + h / 2, f"{base_high+add_v:.1f}% (+{add_v:.1f}%)", va="center", fontsize=8.0, color="#8C3B00")
        elif mid == "M1_CMS2015":
            add_v = float(rh_pr["eff_test"]) * 100.0
            elo = float(rh_pr["comb_err_lo_test"]) * 100.0
            ehi = float(rh_pr["comb_err_hi_test"]) * 100.0
            ax1.barh(y_pos[idx] + h / 2, add_v, left=base_high, height=h, color="#FDBF6F", hatch="///", edgecolor="#8C3B00")
            ax1.errorbar(base_high + add_v, y_pos[idx] + h / 2, xerr=[[elo], [ehi]], fmt="none", ecolor="#111", lw=1.0, capsize=2.5)
            ax1.text(base_high + add_v + ehi + 1.0, y_pos[idx] + h / 2, f"{base_high+add_v:.1f}% (適用範囲外: +{add_v:.1f}%)", va="center", fontsize=7.8, color="#555555")
        else:
            # Preselection-only (M3 / M4 high-pT Z)
            add_v = float(rh_pr["eff_test"]) * 100.0
            elo = float(rh_pr["comb_err_lo_test"]) * 100.0
            ehi = float(rh_pr["comb_err_hi_test"]) * 100.0
            ax1.barh(y_pos[idx] + h / 2, add_v, left=base_high, height=h, color="#FDBF6F", hatch="///", edgecolor="#8C3B00")
            ax1.errorbar(base_high + add_v, y_pos[idx] + h / 2, xerr=[[elo], [ehi]], fmt="none", ecolor="#111", lw=1.0, capsize=2.5)
            tag = "事前選別のみ; 背景99.99%除去" if mid == "M4_ATLAS2023_Full" else "事前選別のみ"
            ax1.text(base_high + add_v + ehi + 1.0, y_pos[idx] + h / 2, f"{base_high+add_v:.1f}% (+{add_v:.1f}%, {tag})", va="center", fontsize=7.6, color="#8C3B00")

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([m[1] for m in methods], fontsize=8.8)
    ax1.set_ylim(-0.6, len(methods) - 0.4)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 130)
    ax1.set_xlabel("結合回収効率 [%]（Held-out 25% テスト、共通生成電子対分母）")
    ax1.set_title("(a) 2信号領域での結合回収効率（Resolved + 排他 Merged）", fontweight="bold", pad=8)
    ax1.grid(axis="x")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.48, -0.18), ncol=2, fontsize=7.5, frameon=True, facecolor="white")

    # --- Panel (b): Background FPR by distinct species (total candidate denominator; uses presel_rate if ID untrained) ---
    species_labels = {
        "single_electron": ("単独電子 ($W\\to e\\nu$)", "#0072B2", "o"),
        "qcd_jet": ("QCD ジェット (JZ2/JZ5)", "#D55E00", "s"),
        "prompt_photon": ("即発光子 ($\\gamma$+jets)", "#009E73", "^"),
    }
    x_idx = np.arange(len(methods))
    for sp_i, (sp, (sp_lab, col, mk)) in enumerate(species_labels.items()):
        y_low_sp, y_high_sp = [], []
        for mid, _ in methods:
            rl = bkg_df[(bkg_df["regime"] == "low_mass") & (bkg_df["method_id"] == mid) & (bkg_df["species"] == sp)]
            rh = bkg_df[(bkg_df["regime"] == "high_pt_z") & (bkg_df["method_id"] == mid) & (bkg_df["species"] == sp)]

            def pick_rate(row_df):
                if len(row_df) == 0:
                    return np.nan
                r = row_df.iloc[0]
                v = r["total_fpr"] if pd.notna(r["total_fpr"]) else r["presel_rate"]
                return max(float(v) * 100.0, 0.005) if pd.notna(v) else np.nan

            y_low_sp.append(pick_rate(rl))
            y_high_sp.append(pick_rate(rh))

        off = (sp_i - 1) * 0.16
        ax2.plot(x_idx + off, y_low_sp, marker=mk, ls="none", color=col, markersize=7.0, label=f"低質量背景: {sp_lab}")
        ax2.plot(x_idx + off, y_high_sp, marker=mk, ls="none", color=col, mfc="white", mew=1.5, markersize=7.0, label=f"高$p_T$背景: {sp_lab}")

    ax2.axhline(10.0, color="#666666", ls=":", lw=1.1, label="候補条件付き較正基準 (10% FPR)")
    ax2.set_yscale("log")
    ax2.set_ylim(0.003, 60.0)
    ax2.set_xticks(x_idx)
    ax2.set_xticklabels(["M1\n旧CMS", "M2a\n新CMS\n2trk", "M2b\n新CMS\n併用", "M3\nATLAS\n2021", "M4\nATLAS\n2023", "M5\nATLAS\n2026"], fontsize=8.3)
    ax2.set_ylabel("全背景候補に対する誤識別率 [%] (対数軸; 0% は 0.005% 位置)")
    ax2.set_title("(b) 背景種別ごとの誤識別率（単電子・ジェット・光子を分離）", fontweight="bold", pad=8)
    ax2.grid(True, which="both", axis="y")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), fontsize=7.5, ncol=2, frameon=True, facecolor="white")

    fig.suptitle(
        "5手法の信号回収効率と背景種別誤識別率のサマリー（ATLAS DAOD_PHYSLITE 実Geant4 MC, 3分割評価）",
        fontsize=11.8,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=[0.0, 0.16, 1.0, 0.955])
    for ext in ("pdf", "png"):
        out = PLOTS_DIR / f"fig7_five_method_summary_and_bkg.{ext}"
        fig.savefig(out, dpi=300 if ext == "png" else None)
    plt.close(fig)
    print("[OK] Saved plots/fig7_five_method_summary_and_bkg.{pdf,png}")


def main() -> None:
    sum_df = pd.read_csv(RESULTS_DIR / "five_method_summary.csv")
    dr_df = pd.read_csv(RESULTS_DIR / "five_method_eff_vs_dr.csv")
    bkg_df = pd.read_csv(RESULTS_DIR / "five_method_background_fpr.csv")
    meta = json.loads((RESULTS_DIR / "five_method_meta.json").read_text())
    make_fig6_eff_vs_dr(sum_df, dr_df, meta)
    make_fig7_summary_and_bkg(sum_df, bkg_df, meta)


if __name__ == "__main__":
    main()
