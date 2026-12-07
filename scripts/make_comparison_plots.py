#!/usr/bin/env python3
"""Generate publication-quality comparative figures (vector PDF + 300 dpi PNG).

Follows research-plot conventions:
  - Matplotlib OO API with local rc_context
  - Color + linestyle/marker redundancy (colorblind-safe Okabe-Ito palette)
  - Explicit axis units, efficiency denominators, and Clopper-Pearson 68% CL bars
  - Strict separation of exact published CMS models, real ATLAS Geant4 DAOD_PHYSLITE data,
    approximate PHYSLITE pointing-only ROC, and truth-level X->YY->4e benchmark kinematics.
"""

from __future__ import annotations

import csv
import json
import math
import pathlib
import sys
from typing import Dict, List

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

STYLE_RC = {
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
    "font.size": 10,
    "axes.labelsize": 11,
    "axes.titlesize": 11,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "legend.fontsize": 8.5,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.06,
}

# Okabe-Ito colorblind-safe palette
C_BLUE = "#0072B2"
C_ORANGE = "#D55E00"
C_PURPLE = "#882255"
C_TEAL = "#009E73"
C_YELLOW = "#E69F00"
C_SKY = "#56B4E9"
C_RED = "#CC3311"
C_GRAY = "#666666"
C_BLACK = "#111111"


def save_both(fig: mpl.figure.Figure, stem: pathlib.Path) -> None:
    stem.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(stem.with_suffix(".pdf"))
    fig.savefig(stem.with_suffix(".png"), dpi=300)
    plt.close(fig)


def read_csv_rows(path: pathlib.Path) -> List[Dict[str, str]]:
    with path.open() as f:
        return list(csv.DictReader(f))


def plot_fig1_cms_bdt_audit(res_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    audit = json.loads((res_dir / "cms_bdt_audit.json").read_text())
    prof = read_csv_rows(res_dir / "cms_bdt_1d_profiles.csv")

    with mpl.rc_context(STYLE_RC):
        fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.4))

        # Panel A: Split fraction comparison (20UL18 HasTrk vs NoneEt2)
        ax = axes[0]
        sf2 = audit["eras"]["20UL18"]["HasTrk"]["split_fractions"]
        sf1 = audit["eras"]["20UL18"]["NoneEt2"]["split_fractions"]
        labels2 = [
            r"$\alpha_{\mathrm{track}}$",
            r"$\Delta v/\Delta R$",
            r"$\mathrm{cov}^{5\times5}_{i\eta i\eta}$",
            r"$\Delta\phi_{\mathrm{in}}^{5\times5}$",
            r"$\alpha_{5\times5}$",
            r"$\Delta\eta_{\mathrm{in}}^{5\times5}$",
        ]
        keys2 = ["alphaTrack", "normalizedDParaIn", "union5x5covIeIe", "union5x5dPhiIn", "alphaCalo", "union5x5dEtaIn"]
        vals2 = [100.0 * sf2[k] for k in keys2]
        y2 = np.arange(len(labels2))
        ax.barh(y2, vals2, height=0.62, color=C_PURPLE, alpha=0.88, edgecolor=C_BLACK, linewidth=0.6)
        for yi, vi in zip(y2, vals2):
            ax.text(vi + 0.6, yi, f"{vi:.1f}%", va="center", fontsize=8.5)
        ax.set_yticks(y2)
        ax.set_yticklabels(labels2)
        ax.invert_yaxis()
        ax.set_xlim(0, 31)
        ax.set_xlabel("XML tree split fraction [%]")
        ax.set_title("(a) Published CMS 20UL18 Two-track BDT\n(125 trees, depth 4, WP = 0.595)")

        # Panel B: Single-track split fractions
        ax = axes[1]
        labels1 = [
            r"$\Delta\eta_{\mathrm{in}}^{\mathrm{seed}}$",
            r"$\Delta\phi_{\mathrm{in}}$",
            r"$E/p$",
            r"$E_{1\times5}/E_{5\times5}$",
            r"$\sigma_{i\eta i\eta}$ (full5x5)",
        ]
        keys1 = ["dEtaInSeed", "dPhiIn", "EOverP", "full5x5_E1x5oE5x5", "full5x5_sigIeIe"]
        vals1 = [100.0 * sf1[k] for k in keys1]
        y1 = np.arange(len(labels1))
        ax.barh(y1, vals1, height=0.58, color=C_ORANGE, alpha=0.88, edgecolor=C_BLACK, linewidth=0.6)
        for yi, vi in zip(y1, vals1):
            ax.text(vi + 0.6, yi, f"{vi:.1f}%", va="center", fontsize=8.5)
        ax.set_yticks(y1)
        ax.set_yticklabels(labels1)
        ax.invert_yaxis()
        ax.set_xlim(0, 31)
        ax.set_xlabel("XML tree split fraction [%]")
        ax.set_title("(b) Published CMS 20UL18 Single-track BDT\n(394 trees, depth 4, WP = 0.625)")

        # Panel C: 1D E/p response of Single-track BDT for merged vs single-electron shower baseline
        ax = axes[2]
        for bname, label, col, ls in [
            ("merged_ref", r"Merged-like shower ($E_{1\times5}/E_{5\times5}=0.72$, $\Delta\phi=0.004$)", C_ORANGE, "-"),
            ("single_ele_ref", r"Single-$e$-like shower ($E_{1\times5}/E_{5\times5}=0.84$, $\Delta\phi=0$)", C_BLUE, "--"),
        ]:
            sub = [r for r in prof if r["category"] == "NoneEt2" and r["feature"] == "EOverP" and r["baseline"] == bname]
            xs = [float(r["value"]) for r in sub]
            y18 = [float(r["score_20UL18"]) for r in sub]
            y16 = [float(r["score_20UL16"]) for r in sub]
            ax.plot(xs, y18, color=col, linestyle=ls, linewidth=2.0, label=f"20UL18: {label}")
            ax.plot(xs, y16, color=col, linestyle=":", linewidth=1.2, alpha=0.75)

        ax.axhline(0.625, color=C_RED, linestyle="-.", linewidth=1.3, label="20UL18 Single-track WP (0.625)")
        ax.axvline(1.5, color=C_GRAY, linestyle="--", linewidth=1.2, label="Legacy CMS 2017 cut ($E/p > 1.5$)")
        ax.set_xlim(0.5, 4.0)
        ax.set_ylim(0.0, 1.05)
        ax.set_xlabel(r"$E_{\mathrm{SC}} / p_{\mathrm{GSF}}$ [dimensionless]")
        ax.set_ylabel("Published CMS BDT score (sigmoid)")
        ax.set_title("(c) Single-track BDT score vs. $E/p$\n(dotted lines: 20UL16 era model)")
        ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=7.6)

        fig.suptitle(
            "Exact Audit of Published CMS Merged-Electron XML+CSV BDT Models (SanghyunKo/ZprimeTo4l @ 60cf035c)",
            y=1.03,
            fontsize=11.5,
            fontweight="bold",
        )
        fig.tight_layout()
        save_both(fig, out_dir / "fig1_cms_bdt_model_audit")


def plot_fig2_cms_decision_surfaces(res_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    d = np.load(res_dir / "cms_bdt_2d_surfaces.npz")
    wp2 = float(d["wp18_two"])
    wp1 = float(d["wp18_one"])

    with mpl.rc_context(STYLE_RC):
        fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.4), gridspec_kw={"wspace": 0.28})

        # (a) alphaTrack vs alphaCalo
        ax = axes[0]
        im0 = ax.pcolormesh(d["a_grid"], d["a_grid"], d["Z_alpha_18"], cmap="viridis", vmin=0.0, vmax=1.0, shading="auto", rasterized=True)
        cs0 = ax.contour(d["a_grid"], d["a_grid"], d["Z_alpha_18"], levels=[wp2], colors="white", linewidths=2.0)
        ax.clabel(cs0, fmt={wp2: f"WP={wp2:.3f}"}, fontsize=8.5, colors="white")
        ax.plot([-1.57, 1.57], [-1.57, 1.57], color=C_YELLOW, linestyle="--", linewidth=1.2, label=r"$\alpha_{5\times5} = \alpha_{\mathrm{track}}$")
        ax.axhline(0.0, color="white", linestyle=":", linewidth=0.9, alpha=0.7)
        ax.axvline(0.0, color="white", linestyle=":", linewidth=0.9, alpha=0.7)
        ax.set_xlabel(r"$\alpha_{\mathrm{track}}$ [rad]")
        ax.set_ylabel(r"$\alpha_{5\times5}$ [rad]")
        ax.set_title("(a) Two-track: track vs. cluster axis\n(fixed $\\Delta v/\\Delta R=0.5$, $\\mathrm{cov}_{i\\eta i\\eta}=2.5$)", fontsize=10.2)
        ax.legend(loc="upper left", frameon=True, framealpha=0.85, fontsize=8)

        # (b) normalizedDParaIn vs union5x5covIeIe
        ax = axes[1]
        im1 = ax.pcolormesh(d["dv_grid"], d["cov_grid"], d["Z_dvcov_18"], cmap="viridis", vmin=0.0, vmax=1.0, shading="auto", rasterized=True)
        cs1 = ax.contour(d["dv_grid"], d["cov_grid"], d["Z_dvcov_18"], levels=[wp2], colors="white", linewidths=2.0)
        ax.clabel(cs1, fmt={wp2: f"WP={wp2:.3f}"}, fontsize=8.5, colors="white")
        ax.axvline(0.0, color=C_YELLOW, linestyle=":", linewidth=1.1)
        ax.axvline(1.0, color=C_YELLOW, linestyle=":", linewidth=1.1, label=r"CoG between tracks ($0<\Delta v/\Delta R<1$)")
        ax.set_xlabel(r"$\Delta v / \Delta R$ [dimensionless]")
        ax.set_ylabel(r"$\mathrm{cov}^{5\times5}_{i\eta i\eta}$ [crystal$^2$]")
        ax.set_title("(b) Two-track: CoG proj. vs. $\\eta$ variance\n(fixed $\\alpha_{\\mathrm{track}}=\\alpha_{5\\times5}=\\pi/4$)", fontsize=10.2)
        ax.legend(loc="upper right", frameon=True, framealpha=0.85, fontsize=7.6)

        # (c) Single-track: E/p vs E1x5/E5x5
        ax = axes[2]
        im2 = ax.pcolormesh(d["ep_grid"], d["e15_grid"], d["Z_1trk_18"], cmap="viridis", vmin=0.0, vmax=1.0, shading="auto", rasterized=True)
        cs2 = ax.contour(d["ep_grid"], d["e15_grid"], d["Z_1trk_18"], levels=[wp1], colors="white", linewidths=2.0)
        ax.clabel(cs2, fmt={wp1: f"WP={wp1:.3f}"}, fontsize=8.5, colors="white")
        ax.axvline(1.5, color=C_YELLOW, linestyle="--", linewidth=1.4, label=r"Legacy CMS 2017 ($E/p > 1.5$)")
        ax.set_xlabel(r"$E_{\mathrm{SC}} / p_{\mathrm{GSF}}$ [dimensionless]")
        ax.set_ylabel(r"$E_{1\times5} / E_{5\times5}$ [dimensionless]")
        ax.set_title("(c) Single-track: $E/p$ vs. shower shape\n(fixed $\\sigma_{i\\eta i\\eta}=0.0091$, $\\Delta\\phi_{\\mathrm{in}}=0.002$)", fontsize=10.2)
        ax.legend(loc="lower right", frameon=True, framealpha=0.85, fontsize=7.8)

        cbar = fig.colorbar(im2, ax=axes.ravel().tolist(), shrink=0.88, pad=0.02)
        cbar.set_label("Published CMS 20UL18 BDT score")

        fig.suptitle(
            "2D Exact Decision Surfaces of Published CMS 20UL18 BDT Models (White Contour = Official 10% FPR Working Point)",
            y=1.03,
            fontsize=11.2,
            fontweight="bold",
        )
        save_both(fig, out_dir / "fig2_cms_bdt_decision_surfaces")


def plot_eff_curve(ax, rows, key, label, color, marker, ls="-", logx=False):
    xs, ys, elo, ehi = [], [], [], []
    for r in rows:
        n = int(float(r["n_truth"]))
        if n < 5:
            continue
        x = math.sqrt(float(r["bin_lo"]) * float(r["bin_hi"])) if logx else float(r["bin_center"])
        xs.append(x)
        ys.append(float(r[f"eff_{key}"]))
        elo.append(float(r[f"elo_{key}"]))
        ehi.append(float(r[f"ehi_{key}"]))
    ax.errorbar(
        xs,
        ys,
        yerr=[elo, ehi],
        label=label,
        color=color,
        marker=marker,
        linestyle=ls,
        linewidth=1.7,
        markersize=5.2,
        capsize=2.5,
    )


def plot_fig3_atlas_dr_and_topology(res_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    rows = read_csv_rows(res_dir / "atlas_eff_vs_dr.csv")

    with mpl.rc_context(STYLE_RC):
        fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.9))

        # Panel (a): Total efficiencies vs DeltaR(ee) (CMS Fig. 4 analogue on real ATLAS Geant4 MC)
        ax = axes[0]
        plot_eff_curve(ax, rows, "is_resolved_2e", "ATLAS Resolved 2e (Reco)", C_GRAY, "s", "-", logx=True)
        plot_eff_curve(ax, rows, "res_medium", "ATLAS Resolved 2e (LHMedium)", C_BLACK, "o", "--", logx=True)
        plot_eff_curve(ax, rows, "is_merged_2trk", "Merged 1e + 2-track OS (ATLAS-like presel.)", C_PURPLE, "^", "-", logx=True)
        plot_eff_curve(ax, rows, "is_merged_1trk", "Merged 1e + 1-track only (ablation)", C_ORANGE, "v", ":", logx=True)
        plot_eff_curve(ax, rows, "total_res_plus_2trk", "Total: Resolved + 2-track merged (incl. cluster+2trk)", C_BLUE, "D", "-.", logx=True)
        plot_eff_curve(ax, rows, "total_res_plus_2trk_1trk", "Total: Resolved + 2-track + 1-track merged", C_RED, "P", "-", logx=True)

        ax.set_xscale("log")
        ax.set_xlim(0.002, 0.50)
        ax.set_ylim(0.0, 1.32)
        ax.set_xlabel(r"Truth $\Delta R(e^+, e^-)$ [rad]")
        ax.set_ylabel("Selection / reconstruction efficiency (truth denom.)")
        ax.set_title("(a) ATLAS Geant4 FullSim ($H \\to \\gamma^*\\gamma \\to e^+e^-\\gamma$)\nTotal efficiency vs. $\\Delta R(e^+e^-)$ (68% CL Clopper-Pearson)")
        ax.legend(loc="upper center", ncol=2, frameon=True, framealpha=0.92, fontsize=7.2)

        # Panel (b): Exclusive topology composition (stacked bars / step)
        ax = axes[1]
        valid = [r for r in rows if int(float(r["n_truth"])) >= 5]
        centers = [math.sqrt(float(r["bin_lo"]) * float(r["bin_hi"])) for r in valid]
        widths_lo = [float(r["bin_lo"]) for r in valid]
        widths_hi = [float(r["bin_hi"]) for r in valid]
        cats = [
            ("is_resolved_2e", "Resolved 2e (Reco)", C_GRAY),
            ("is_merged_2trk", "Merged 1e + 2-track OS", C_PURPLE),
            ("is_merged_cl_2trk", "Cluster + 2-track (no Reco e)", C_SKY),
            ("is_merged_1trk", "Merged 1e + 1-track only", C_ORANGE),
            ("is_photon_only", "Reconstructed as Photon only", C_TEAL),
        ]
        bottom = np.zeros(len(valid))
        for key, label, col in cats:
            vals = np.asarray([float(r[f"eff_{key}"]) for r in valid])
            for j in range(len(valid)):
                ax.bar(
                    widths_lo[j],
                    vals[j],
                    width=widths_hi[j] - widths_lo[j],
                    bottom=bottom[j],
                    align="edge",
                    color=col,
                    alpha=0.85,
                    edgecolor="white",
                    linewidth=0.5,
                    label=label if j == 0 else None,
                )
            bottom += vals
        rem = np.clip(1.0 - bottom, 0.0, 1.0)
        for j in range(len(valid)):
            ax.bar(
                widths_lo[j],
                rem[j],
                width=widths_hi[j] - widths_lo[j],
                bottom=bottom[j],
                align="edge",
                color="#DDDDDD",
                edgecolor="white",
                linewidth=0.5,
                label="Other / Unreconstructed" if j == 0 else None,
            )
        ax.set_xscale("log")
        ax.set_xlim(0.002, 0.50)
        ax.set_ylim(0.0, 1.05)
        ax.set_xlabel(r"Truth $\Delta R(e^+, e^-)$ [rad]")
        ax.set_ylabel("Exclusive fraction of truth $e^+e^-$ pairs")
        ax.set_title("(b) Exclusive detector topology transition vs. $\\Delta R(e^+e^-)$\n(Real ATLAS Open Data DAOD_PHYSLITE, recid=80012)")
        ax.legend(loc="upper right", frameon=True, framealpha=0.92, fontsize=7.6)

        fig.suptitle(
            "Real ATLAS 13 TeV Geant4 Simulation (DAOD_PHYSLITE): Standard Reco Breakdown & Merged Topology Recovery",
            y=1.02,
            fontsize=11.2,
            fontweight="bold",
        )
        fig.tight_layout()
        save_both(fig, out_dir / "fig3_atlas_eff_vs_dr_and_topology")


def plot_fig4_atlas_kinematics_and_roc(res_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    rows_pt = read_csv_rows(res_dir / "atlas_eff_vs_pt.csv")
    rows_m = read_csv_rows(res_dir / "atlas_eff_vs_mass.csv")
    rows_z = read_csv_rows(res_dir / "atlas_eff_vs_z.csv")
    roc_rows = read_csv_rows(res_dir / "atlas_roc_points.csv")
    summary = json.loads((res_dir / "atlas_summary.json").read_text())

    with mpl.rc_context(STYLE_RC):
        fig, axes = plt.subplots(2, 2, figsize=(12.8, 9.2))

        # (a) vs pT(ee)
        ax = axes[0, 0]
        plot_eff_curve(ax, rows_pt, "is_resolved_2e", "Resolved 2e (Reco)", C_GRAY, "s", "-")
        plot_eff_curve(ax, rows_pt, "res_medium", "Resolved 2e (LHMedium)", C_BLACK, "o", "--")
        plot_eff_curve(ax, rows_pt, "is_merged_2trk", "Merged 1e + 2-trk OS", C_PURPLE, "^", "-")
        plot_eff_curve(ax, rows_pt, "is_merged_1trk", "Merged 1e + 1-trk", C_ORANGE, "v", ":")
        plot_eff_curve(ax, rows_pt, "total_res_plus_2trk_1trk", "Total (Res + 2trk + 1trk)", C_RED, "P", "-")
        ax.set_xlabel(r"Truth $p_T(e^+e^-)$ [GeV]")
        ax.set_ylabel("Efficiency (truth denominator)")
        ax.set_ylim(0.0, 1.12)
        ax.set_title("(a) Efficiency vs. dielectron $p_T$")
        ax.legend(loc="best", frameon=True, framealpha=0.9, fontsize=7.8)

        # (b) vs m(ee)
        ax = axes[0, 1]
        plot_eff_curve(ax, rows_m, "is_resolved_2e", "Resolved 2e (Reco)", C_GRAY, "s", "-", logx=True)
        plot_eff_curve(ax, rows_m, "res_medium", "Resolved 2e (LHMedium)", C_BLACK, "o", "--", logx=True)
        plot_eff_curve(ax, rows_m, "is_merged_2trk", "Merged 1e + 2-trk OS", C_PURPLE, "^", "-", logx=True)
        plot_eff_curve(ax, rows_m, "is_merged_1trk", "Merged 1e + 1-trk", C_ORANGE, "v", ":", logx=True)
        plot_eff_curve(ax, rows_m, "total_res_plus_2trk_1trk", "Total (Res + 2trk + 1trk)", C_RED, "P", "-", logx=True)
        ax.set_xscale("log")
        ax.set_xlabel(r"Truth invariant mass $m_{ee}$ [GeV]")
        ax.set_ylabel("Efficiency (truth denominator)")
        ax.set_ylim(0.0, 1.12)
        ax.set_title("(b) Efficiency vs. dielectron mass $m_{ee}$")
        ax.legend(loc="best", frameon=True, framealpha=0.9, fontsize=7.8)

        # (c) vs energy sharing z
        ax = axes[1, 0]
        plot_eff_curve(ax, rows_z, "is_resolved_2e", "Resolved 2e (Reco)", C_GRAY, "s", "-")
        plot_eff_curve(ax, rows_z, "res_medium", "Resolved 2e (LHMedium)", C_BLACK, "o", "--")
        plot_eff_curve(ax, rows_z, "is_merged_2trk", "Merged 1e + 2-trk OS", C_PURPLE, "^", "-")
        plot_eff_curve(ax, rows_z, "is_merged_1trk", "Merged 1e + 1-trk", C_ORANGE, "v", ":")
        plot_eff_curve(ax, rows_z, "total_res_plus_2trk_1trk", "Total (Res + 2trk + 1trk)", C_RED, "P", "-")
        ax.set_xlabel(r"Truth energy sharing $z = \min(E_1,E_2)/(E_1+E_2)$ [dimensionless]")
        ax.set_ylabel("Efficiency (truth denominator)")
        ax.set_ylim(0.0, 1.12)
        ax.set_title("(c) Efficiency vs. energy sharing $z$")
        ax.legend(loc="best", frameon=True, framealpha=0.9, fontsize=7.8)

        # (d) ROC curve (candidate conditional efficiency on held-out 50% test split)
        ax = axes[1, 1]
        roc_meta = summary["roc_summary"]
        styles = [
            ("PHYSLITE_Pointing_2trk_and_1trk_GBDT", "Approx. PHYSLITE 2-trk+1-trk pointing GBDT", C_BLUE, "-"),
            ("PHYSLITE_SingleTrack_Pointing_GBDT", "Approx. PHYSLITE 1-trk-only pointing GBDT", C_ORANGE, "--"),
            ("SingleVar_E_over_p1", r"Single-variable $E_{\mathrm{cl}}/p_1$ only", C_GRAY, "-."),
        ]
        for mkey, label, col, ls in styles:
            sub = [r for r in roc_rows if r["model"] == mkey]
            fpr = [float(r["fpr"]) for r in sub]
            tpr = [float(r["tpr"]) for r in sub]
            auc = roc_meta[mkey]["auc"]
            tpr10 = roc_meta[mkey]["tpr_at_fpr10"]
            ax.plot(fpr, tpr, color=col, linestyle=ls, linewidth=2.0, label=f"{label}\n(AUC={auc:.3f}, TPR@10%FPR={100*tpr10:.1f}%)")

        ops = roc_meta["discrete_operating_points"]
        op_os = ops["ATLAS_like_2trk_OS_preselection"]
        op_ep = ops["Legacy_EoverP_gt_1p5_cut"]
        ax.scatter([op_os["fpr"]], [op_os["tpr"]], color=C_PURPLE, marker="^", s=75, zorder=5,
                   label=f"ATLAS-like 2-trk OS presel. (FPR={100*op_os['fpr']:.1f}%, TPR={100*op_os['tpr']:.1f}%)")
        ax.scatter([op_ep["fpr"]], [op_ep["tpr"]], color=C_RED, marker="X", s=75, zorder=5,
                   label=f"Legacy $E/p > 1.5$ cut (FPR={100*op_ep['fpr']:.1f}%, TPR={100*op_ep['tpr']:.1f}%)")
        ax.axvline(0.10, color=C_BLACK, linestyle=":", linewidth=1.1, label="10% FPR reference")
        ax.set_xlim(0.0, 0.50)
        ax.set_ylim(0.0, 1.02)
        ax.set_xlabel(r"Background misidentification rate ($W \to e\nu$ single $e$ FPR)")
        ax.set_ylabel(r"Conditional merged-candidate signal efficiency (TPR)")
        ax.set_title("(d) Candidate-level ROC (50% held-out test set)\n*Approximate PHYSLITE pointing-only (no shower shapes)*")
        ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.2)

        fig.suptitle(
            "ATLAS 13 TeV Geant4 DAOD_PHYSLITE: Kinematic Dependence (Truth Denom.) & Approximate Pointing ROC (Candidate Denom.)",
            y=1.01,
            fontsize=11.0,
            fontweight="bold",
        )
        fig.tight_layout()
        save_both(fig, out_dir / "fig4_atlas_eff_kinematics_and_roc")


def plot_fig5_phase_space_map(res_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    kin = np.load(res_dir / "cms_signal_kinematics_pilot.npz")
    atlas_dr_rows = read_csv_rows(res_dir / "atlas_eff_vs_dr.csv")

    with mpl.rc_context(STYLE_RC):
        fig, ax = plt.subplots(figsize=(9.8, 5.2))

        bins = np.geomspace(0.001, 0.8, 55)
        specs = [
            ("X2000_Y1", r"CMS bench. $(m_X, m_Y)=(2000, 1)$ GeV", C_RED, "-"),
            ("X750_Y1", r"CMS bench. $(750, 1)$ GeV", C_ORANGE, "--"),
            ("X250_Y1", r"CMS bench. $(250, 1)$ GeV", C_PURPLE, "-."),
            ("X2000_Y10", r"CMS bench. $(2000, 10)$ GeV", C_BLUE, "-"),
            ("X750_Y10", r"CMS bench. $(750, 10)$ GeV", C_TEAL, "--"),
            ("X250_Y10", r"CMS bench. $(250, 10)$ GeV", C_GRAY, ":"),
        ]
        for key, label, col, ls in specs:
            vals = kin[f"{key}_dr_eb"]
            hist, edges = np.histogram(vals, bins=bins)
            frac = hist / max(len(vals), 1)
            ax.step(edges[:-1], frac, where="post", color=col, linestyle=ls, linewidth=1.9, label=label)

        # Overlay real ATLAS ggH125_gamstargam truth dR distribution (normalized to bin-width/count)
        a_lo = np.asarray([float(r["bin_lo"]) for r in atlas_dr_rows])
        a_hi = np.asarray([float(r["bin_hi"]) for r in atlas_dr_rows])
        a_n = np.asarray([float(r["n_truth"]) for r in atlas_dr_rows])
        a_frac = a_n / max(np.sum(a_n), 1.0)
        # Scale ATLAS bar height for visual overlay on same normalized axis
        ax.bar(
            a_lo,
            a_frac * 0.45,
            width=a_hi - a_lo,
            align="edge",
            color=C_SKY,
            alpha=0.30,
            edgecolor=C_BLUE,
            linewidth=0.8,
            label=r"ATLAS Geant4 $H\to\gamma^*\gamma\to e^+e^-\gamma$ (scaled $\times 0.45$)",
        )

        # Shaded CMS PRD Fig. 4 physical regimes
        ax.axvspan(0.001, 0.01, color=C_ORANGE, alpha=0.09)
        ax.axvspan(0.01, 0.05, color=C_PURPLE, alpha=0.08)
        ax.axvspan(0.10, 0.80, color=C_GRAY, alpha=0.07)
        ax.text(0.0031, 0.225, "Single-track\ndominant\n($\\Delta R<0.01$)", fontsize=8.3, color=C_ORANGE, ha="center", fontweight="bold")
        ax.text(0.0225, 0.225, "Two-track\nmerged core\n($0.01-0.05$)", fontsize=8.3, color=C_PURPLE, ha="center", fontweight="bold")
        ax.text(0.32, 0.225, "Standard\nresolved $2e$\n($\\Delta R\\geq 0.10$)", fontsize=8.3, color=C_GRAY, ha="center", fontweight="bold")

        ax.set_xscale("log")
        ax.set_xlim(0.001, 0.8)
        ax.set_ylim(0.0, 0.37)
        ax.set_xlabel(r"Truth opening angle $\Delta R(e^+, e^-)$ [rad]")
        ax.set_ylabel("Normalized fraction per log-$\\Delta R$ bin [a.u.]")
        ax.set_title(
            "Truth-Level Phase-Space Comparison: CMS $pp\\to X\\to YY\\to 4e$ Benchmarks (1,000 pilot evts/pt, EB)\n"
            "vs. Real ATLAS $H\\to\\gamma^*\\gamma\\to e^+e^-\\gamma$ Open Data & CMS PRD Fig. 4 Detector Regimes"
        )
        ax.legend(loc="upper center", ncol=3, frameon=True, framealpha=0.94, fontsize=7.6)
        fig.tight_layout()
        save_both(fig, out_dir / "fig5_phase_space_map")


def main() -> int:
    res_dir = pathlib.Path("results")
    out_dir = pathlib.Path("plots")
    plot_fig1_cms_bdt_audit(res_dir, out_dir)
    plot_fig2_cms_decision_surfaces(res_dir, out_dir)
    plot_fig3_atlas_dr_and_topology(res_dir, out_dir)
    plot_fig4_atlas_kinematics_and_roc(res_dir, out_dir)
    plot_fig5_phase_space_map(res_dir, out_dir)
    print(f"Generated 5 publication figures (PDF + 300 dpi PNG) in {out_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
