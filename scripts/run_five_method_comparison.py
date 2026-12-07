#!/usr/bin/env python3
"""Unified 5-method comparative study on real ATLAS 13 TeV Geant4 DAOD_PHYSLITE MC.

Compares 5 boosted/merged dielectron identification methods across TWO strictly
separated signal regimes using real CERN Open Data (ATLAS mc20_13TeV DAOD_PHYSLITE)
plus verified CMS Phase 2 ICEPP CMSSW background results:

  Regime 1 (Low-mass, m_ee < 30 GeV):
    - Signal: ggH125 -> gamma* gamma -> e+e- gamma (recid=80012, 50k events)
    - Backgrounds (tracked strictly separately by species):
        * Single electron: Sh_2211_Wenu_maxHTpTV2_CVetoBVeto (recid=80010)
        * QCD Jet:         Pythia8EvtGen_A14NNPDF23LO_jetjet_JZ2WithSW (recid=80014)
        * Prompt Photon:   Sherpa_222_NNPDF30NNLO_SinglePhoton_pty_35_70 (recid=80014)

  Regime 2 (High-pT on-shell Z -> e+e-, 66 < m_ee < 116 GeV, pT_ee > 450 GeV):
    - Signal: Sh_2211_Zee_maxHTpTV2_CVetoBVeto (recid=80010, 6 files = 300k events scanned)
    - Backgrounds (tracked strictly separately by species):
        * Single electron: Sh_2211_Wenu_maxHTpTV2_CVetoBVeto (high-ET >= 200 GeV, 3 files = 150k events)
        * QCD Jet:         Pythia8EvtGen_A14NNPDF23LO_jetjet_JZ5WithSW (recid=80014)
        * Prompt Photon:   Sherpa_222_NNPDF30NNLO_SinglePhoton_pty_500_1000 (recid=80014)

Methods evaluated on identical truth denominators (excluding overlap with Resolved 2e LHMedium):
  M1:  Legacy CMS 2015 (arXiv:1507.03031) — ported preselection + PHYSLITE surrogate
  M2a: New CMS 2026 Two-track only (arXiv:2604.13320) — ported preselection + PHYSLITE surrogate
  M2b: New CMS 2026 Two-track + Single-track (arXiv:2604.13320) — ported preselection + PHYSLITE surrogate
       (+ native CMS public ZprimeTo4l background results from results/icepp_pilot/)
  M3:  ATLAS 2021 (arXiv:2103.10322, Sec. 4) — paper preselection + PHYSLITE surrogate
  M4:  ATLAS 2023 (arXiv:2209.15345, App. A.1) — small-R jet preselection + 10/11-feature surrogate BDT
       (evaluated both in-domain on Regime 2 and out-of-domain on Regime 1, separating mass/pT-window
        loss from candidate identification failure)
  M5:  ATLAS 2026 (arXiv:2608.03369, Sec. 4) — paper preselection (track pT > 0.5 GeV) + HistGBDT
       (LightGBM-equivalent histogram GBDT) surrogate on the 5 published pointing variables

Strict 3-way event split for all surrogate models:
  50% Train / 25% Threshold Calibration (matched 10% FPR) / 25% Held-Out Test.
"""

from __future__ import annotations

import json
import math
import pathlib
import time
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import ROOT
from scipy.stats import beta as beta_dist
from sklearn.ensemble import GradientBoostingClassifier, HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

ROOT.gErrorIgnoreLevel = ROOT.kError

SEED = 20261207
ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT_DIR / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Verified CERN Open Data ATLAS mc20_13TeV DAOD_PHYSLITE XRootD URIs
URIS = {
    "sig_low": [
        "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.38191334._000001.pool.root.1",
    ],
    "bkg_low_wenu": [
        "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37621631._000001.pool.root.1",
    ],
    "bkg_low_jet": [
        "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.38191856._000069.pool.root.1",
    ],
    "bkg_low_photon": [
        "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37322576._000001.pool.root.1",
    ],
    "sig_highZ": [
        f"root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37621320._{i:06d}.pool.root.1"
        for i in range(1, 4)
    ],
    "bkg_high_wenu": [
        f"root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37621631._{i:06d}.pool.root.1"
        for i in range(1, 3)
    ],
    "bkg_high_jet": [
        "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.38191781._000011.pool.root.1",
    ],
    "bkg_high_photon": [
        "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37322602._000021.pool.root.1",
    ],
}

# Pilot event caps (balanced for ~3-4 min runtime with solid statistics)
CAPS = {
    "sig_low": 50000,          # full file -> ~10,912 truth pairs
    "bkg_low_wenu": 15000,
    "bkg_low_jet": 15000,
    "bkg_low_photon": 15000,
    "sig_highZ_per_file": 50000,  # 6 files = 300k events fast truth-filtered -> ~1,500+ Z (pT>450)
    "bkg_high_wenu_per_file": 50000,  # 3 files = 150k events fast reco-filtered -> high-ET W->enu
    "bkg_high_jet": 15000,     # JZ5 (400-800 GeV jets)
    "bkg_high_photon": 15000,  # SinglePhoton (500-1000 GeV)
}


def delta_phi(a: float, b: float) -> float:
    return math.atan2(math.sin(a - b), math.cos(a - b))


def delta_r(eta1: float, phi1: float, eta2: float, phi2: float) -> float:
    return math.hypot(eta1 - eta2, delta_phi(phi1, phi2))


def clopper_pearson(k: int, n: int, alpha: float = 0.31731050786291415) -> Tuple[float, float, float]:
    """Return (eff, err_lo, err_hi) for 68.27% (1-sigma) Clopper-Pearson interval."""
    if n <= 0:
        return float("nan"), float("nan"), float("nan")
    eff = k / n
    lo = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2.0, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    return eff, max(0.0, eff - lo), max(0.0, hi - eff)


def in_atlas_em_acc(eta: float) -> bool:
    a = abs(eta)
    return a < 2.37 and not (1.37 < a < 1.52)


def byte_to_int(x) -> int:
    if isinstance(x, (bytes, str)):
        return ord(x)
    return int(x)


def p4_to_pt_eta_phi(px: float, py: float, pz: float) -> Tuple[float, float, float]:
    pt = math.hypot(px, py)
    p = math.sqrt(px * px + py * py + pz * pz)
    if pt < 1e-9 or p <= abs(pz):
        return 0.0, 0.0, 0.0
    eta = 0.5 * math.log((p + pz) / max(1e-12, p - pz))
    phi = math.atan2(py, px)
    return pt, eta, phi


def inv_mass_two_tracks(t1: Dict[str, float], t2: Dict[str, float]) -> float:
    e = t1["p"] + t2["p"]
    px = t1["px"] + t2["px"]
    py = t1["py"] + t2["py"]
    pz = t1["pz"] + t2["pz"]
    m2 = max(0.0, e * e - (px * px + py * py + pz * pz))
    return math.sqrt(m2)


def enable_branches(tree, names: List[str]) -> None:
    for b in names:
        if tree.GetBranch(b):
            tree.SetBranchStatus(b, 1)


RECO_BRANCHES = [
    "PrimaryVerticesAuxDyn.z",
    "PrimaryVerticesAuxDyn.vertexType",
    "AnalysisElectronsAuxDyn.pt",
    "AnalysisElectronsAuxDyn.eta",
    "AnalysisElectronsAuxDyn.phi",
    "AnalysisElectronsAuxDyn.charge",
    "AnalysisElectronsAuxDyn.f1",
    "AnalysisElectronsAuxDyn.DFCommonElectronsLHLoose",
    "AnalysisElectronsAuxDyn.DFCommonElectronsLHMedium",
    "AnalysisElectronsAuxDyn.DFCommonElectronsLHTight",
    "AnalysisElectronsAuxDyn.topoetcone20",
    "AnalysisElectronsAuxDyn.ptvarcone30_Nonprompt_All_MaxWeightTTVALooseCone_pt1000",
    "AnalysisPhotonsAuxDyn.pt",
    "AnalysisPhotonsAuxDyn.eta",
    "AnalysisPhotonsAuxDyn.phi",
    "AnalysisPhotonsAuxDyn.f1",
    "egammaClustersAuxDyn.calE",
    "egammaClustersAuxDyn.calEta",
    "egammaClustersAuxDyn.calPhi",
    "egammaClustersAuxDyn.ETA2CALOFRAME",
    "egammaClustersAuxDyn.PHI2CALOFRAME",
    "egammaClustersAuxDyn.ETACALOFRAME",
    "egammaClustersAuxDyn.PHICALOFRAME",
    "egammaClustersAuxDyn.eta_sampl",
    "GSFTrackParticlesAuxDyn.qOverP",
    "GSFTrackParticlesAuxDyn.theta",
    "GSFTrackParticlesAuxDyn.phi",
    "GSFTrackParticlesAuxDyn.z0",
    "GSFTrackParticlesAuxDyn.vz",
    "GSFTrackParticlesAuxDyn.d0",
    "GSFTrackParticlesAuxDyn.definingParametersCovMatrixDiag",
    "GSFTrackParticlesAuxDyn.numberOfInnermostPixelLayerHits",
    "GSFTrackParticlesAuxDyn.numberOfPixelHits",
    "GSFTrackParticlesAuxDyn.numberOfSCTHits",
    "InDetTrackParticlesAuxDyn.qOverP",
    "InDetTrackParticlesAuxDyn.theta",
    "InDetTrackParticlesAuxDyn.phi",
    "InDetTrackParticlesAuxDyn.z0",
    "InDetTrackParticlesAuxDyn.vz",
    "InDetTrackParticlesAuxDyn.d0",
    "InDetTrackParticlesAuxDyn.definingParametersCovMatrixDiag",
    "InDetTrackParticlesAuxDyn.numberOfInnermostPixelLayerHits",
    "InDetTrackParticlesAuxDyn.numberOfPixelHits",
    "InDetTrackParticlesAuxDyn.numberOfSCTHits",
    "InDetTrackParticlesAuxDyn.numberOfTRTHits",
    "GSFConversionVerticesAuxDyn.x",
    "GSFConversionVerticesAuxDyn.y",
    "GSFConversionVerticesAuxDyn.px",
    "GSFConversionVerticesAuxDyn.py",
    "GSFConversionVerticesAuxDyn.pz",
    "AnalysisJetsAuxDyn.pt",
    "AnalysisJetsAuxDyn.eta",
    "AnalysisJetsAuxDyn.phi",
    "AnalysisJetsAuxDyn.m",
    "AnalysisJetsAuxDyn.EMFrac",
    "AnalysisJetsAuxDyn.EnergyPerSampling",
    "AnalysisJetsAuxDyn.NumTrkPt500",
    "AnalysisJetsAuxDyn.NumTrkPt1000",
    "AnalysisJetsAuxDyn.Width",
]

TRUTH_ELE_BRANCHES = [
    "TruthElectronsAuxDyn.px",
    "TruthElectronsAuxDyn.py",
    "TruthElectronsAuxDyn.pz",
    "TruthElectronsAuxDyn.e",
    "TruthElectronsAuxDyn.pdgId",
    "TruthElectronsAuxDyn.classifierParticleOrigin",
    "TruthElectronsAuxDyn.classifierParticleType",
]

TRUTH_BOSON_BRANCHES = [
    "TruthBosonsWithDecayParticlesAuxDyn.pdgId",
    "TruthBosonsWithDecayParticlesAuxDyn.status",
    "TruthBosonsWithDecayParticlesAuxDyn.px",
    "TruthBosonsWithDecayParticlesAuxDyn.py",
    "TruthBosonsWithDecayParticlesAuxDyn.pz",
    "TruthBosonsWithDecayParticlesAuxDyn.e",
]


def get_primary_vertex(t) -> Tuple[int, float]:
    """Return (pv_idx, pv_z_mm) for the hard-scatter primary vertex (vertexType == 1)."""
    pv_z = getattr(t, "PrimaryVerticesAuxDyn.z")
    pv_type = getattr(t, "PrimaryVerticesAuxDyn.vertexType")
    for idx in range(len(pv_type)):
        if byte_to_int(pv_type[idx]) == 1:
            return idx, float(pv_z[idx])
    if len(pv_z) > 0:
        return 0, float(pv_z[0])
    return 0, 0.0


def extract_tracks(t, prefix: str, pv_z: float) -> List[Dict[str, float]]:
    qop = getattr(t, f"{prefix}AuxDyn.qOverP")
    theta = getattr(t, f"{prefix}AuxDyn.theta")
    phi = getattr(t, f"{prefix}AuxDyn.phi")
    z0 = getattr(t, f"{prefix}AuxDyn.z0")
    vz = getattr(t, f"{prefix}AuxDyn.vz")
    d0 = getattr(t, f"{prefix}AuxDyn.d0")
    cov = getattr(t, f"{prefix}AuxDyn.definingParametersCovMatrixDiag")
    n_ibl = getattr(t, f"{prefix}AuxDyn.numberOfInnermostPixelLayerHits")
    n_pix = getattr(t, f"{prefix}AuxDyn.numberOfPixelHits")
    n_sct = getattr(t, f"{prefix}AuxDyn.numberOfSCTHits")
    has_trt = prefix == "InDetTrackParticles"
    n_trt = getattr(t, f"{prefix}AuxDyn.numberOfTRTHits") if has_trt else None

    out = []
    for i in range(len(qop)):
        q = float(qop[i])
        if abs(q) < 1e-12:
            continue
        th = float(theta[i])
        if th <= 1e-4 or th >= math.pi - 1e-4:
            continue
        p_gev = abs(1.0 / q) / 1000.0
        sin_th = math.sin(th)
        pt_gev = p_gev * sin_th
        if pt_gev < 0.5:
            continue
        eta = -math.log(math.tan(0.5 * th))
        charge = 1 if q > 0 else -1
        ibl = byte_to_int(n_ibl[i])
        pix = byte_to_int(n_pix[i])
        sct = byte_to_int(n_sct[i])
        si_hits = pix + sct
        trt_hits = byte_to_int(n_trt[i]) if has_trt else 0
        dz0 = float(z0[i]) + float(vz[i]) - pv_z
        dz0_sin = abs(dz0 * sin_th)
        d0_val = float(d0[i])
        cvec = cov[i]
        d0_sig = abs(d0_val) / math.sqrt(max(float(cvec[0]), 1e-12)) if len(cvec) >= 1 else 0.0
        dpt_over_pt = (
            math.sqrt(max(float(cvec[4]), 0.0)) / abs(q) if len(cvec) >= 5 else 0.1
        )
        out.append(
            {
                "pt": pt_gev,
                "p": p_gev,
                "eta": eta,
                "phi": float(phi[i]),
                "theta": th,
                "charge": charge,
                "z0": float(z0[i]),
                "dz0": dz0,
                "dz0_sin": dz0_sin,
                "d0": d0_val,
                "d0_sig": d0_sig,
                "dpt_over_pt": min(dpt_over_pt, 5.0),
                "ibl": ibl,
                "pix": pix,
                "si_hits": si_hits,
                "trt_hits": trt_hits,
                "src": "GSF" if prefix == "GSFTrackParticles" else "ID",
                "px": pt_gev * math.cos(float(phi[i])),
                "py": pt_gev * math.sin(float(phi[i])),
                "pz": p_gev * math.cos(th),
            }
        )
    return out


def extract_clusters(t) -> List[Dict[str, float]]:
    ce = getattr(t, "egammaClustersAuxDyn.calE")
    ceta = getattr(t, "egammaClustersAuxDyn.calEta")
    cphi = getattr(t, "egammaClustersAuxDyn.calPhi")
    eta2 = getattr(t, "egammaClustersAuxDyn.ETA2CALOFRAME")
    phi2 = getattr(t, "egammaClustersAuxDyn.PHI2CALOFRAME")
    eta_cf = getattr(t, "egammaClustersAuxDyn.ETACALOFRAME")
    eta_s = getattr(t, "egammaClustersAuxDyn.eta_sampl")
    out = []
    for i in range(len(ce)):
        e_gev = float(ce[i]) / 1000.0
        eta_v = float(ceta[i])
        pt_gev = e_gev / math.cosh(eta_v) if abs(eta_v) < 6.0 else 0.0
        if pt_gev < 4.5:
            continue
        es = eta_s[i]
        eta_l1 = float(es[1]) if len(es) > 1 and abs(float(es[1])) < 5.0 else float(eta_cf[i])
        out.append(
            {
                "e": e_gev,
                "pt": pt_gev,
                "eta": eta_v,
                "phi": float(cphi[i]),
                "eta1": eta_l1,
                "eta2": float(eta2[i]),
                "phi2": float(phi2[i]),
            }
        )
    return out


def extract_electrons(t) -> List[Dict[str, float]]:
    pt = getattr(t, "AnalysisElectronsAuxDyn.pt")
    eta = getattr(t, "AnalysisElectronsAuxDyn.eta")
    phi = getattr(t, "AnalysisElectronsAuxDyn.phi")
    chg = getattr(t, "AnalysisElectronsAuxDyn.charge")
    f1 = getattr(t, "AnalysisElectronsAuxDyn.f1")
    lhl = getattr(t, "AnalysisElectronsAuxDyn.DFCommonElectronsLHLoose")
    lhm = getattr(t, "AnalysisElectronsAuxDyn.DFCommonElectronsLHMedium")
    lht = getattr(t, "AnalysisElectronsAuxDyn.DFCommonElectronsLHTight")
    iso_calo = getattr(t, "AnalysisElectronsAuxDyn.topoetcone20")
    iso_trk = getattr(t, "AnalysisElectronsAuxDyn.ptvarcone30_Nonprompt_All_MaxWeightTTVALooseCone_pt1000")
    out = []
    for i in range(len(pt)):
        pt_gev = float(pt[i]) / 1000.0
        out.append(
            {
                "pt": pt_gev,
                "eta": float(eta[i]),
                "phi": float(phi[i]),
                "charge": float(chg[i]),
                "f1": float(f1[i]),
                "lh_loose": int(byte_to_int(lhl[i]) != 0),
                "lh_medium": int(byte_to_int(lhm[i]) != 0),
                "lh_tight": int(byte_to_int(lht[i]) != 0),
                "calo_iso_rel": float(iso_calo[i]) / max(float(pt[i]), 1000.0),
                "trk_iso_rel": float(iso_trk[i]) / max(float(pt[i]), 1000.0),
            }
        )
    return out


def extract_conversions(t) -> List[Dict[str, float]]:
    cx = getattr(t, "GSFConversionVerticesAuxDyn.x")
    cy = getattr(t, "GSFConversionVerticesAuxDyn.y")
    px = getattr(t, "GSFConversionVerticesAuxDyn.px")
    py = getattr(t, "GSFConversionVerticesAuxDyn.py")
    pz = getattr(t, "GSFConversionVerticesAuxDyn.pz")
    out = []
    for i in range(len(cx)):
        r_mm = math.hypot(float(cx[i]), float(cy[i]))
        p_gev = math.sqrt(float(px[i]) ** 2 + float(py[i]) ** 2 + float(pz[i]) ** 2) / 1000.0
        pt_gev, eta, phi = p4_to_pt_eta_phi(float(px[i]) / 1000.0, float(py[i]) / 1000.0, float(pz[i]) / 1000.0)
        out.append({"r_mm": r_mm, "p": p_gev, "pt": pt_gev, "eta": eta, "phi": phi})
    return out


def extract_jets(t, pv_idx: int) -> List[Dict[str, float]]:
    jpt = getattr(t, "AnalysisJetsAuxDyn.pt")
    jeta = getattr(t, "AnalysisJetsAuxDyn.eta")
    jphi = getattr(t, "AnalysisJetsAuxDyn.phi")
    jm = getattr(t, "AnalysisJetsAuxDyn.m")
    jem = getattr(t, "AnalysisJetsAuxDyn.EMFrac")
    jeps = getattr(t, "AnalysisJetsAuxDyn.EnergyPerSampling")
    jnt500 = getattr(t, "AnalysisJetsAuxDyn.NumTrkPt500")
    jnt1000 = getattr(t, "AnalysisJetsAuxDyn.NumTrkPt1000")
    jwid = getattr(t, "AnalysisJetsAuxDyn.Width")

    out = []
    for i in range(len(jpt)):
        pt_gev = float(jpt[i]) / 1000.0
        if pt_gev < 20.0:
            continue
        eta_v = float(jeta[i])
        phi_v = float(jphi[i])
        m_gev = float(jm[i]) / 1000.0
        e_gev = math.sqrt((pt_gev * math.cosh(eta_v)) ** 2 + m_gev * m_gev) if abs(eta_v) < 6.0 else pt_gev
        eps = [float(x) for x in jeps[i]]
        sum_eps = sum(eps)
        max_layer_frac = max(eps) / sum_eps if sum_eps > 0 else 0.0
        nt500_vec = jnt500[i]
        nt1000_vec = jnt1000[i]
        nt500 = int(nt500_vec[pv_idx]) if pv_idx < len(nt500_vec) else (int(nt500_vec[0]) if len(nt500_vec) > 0 else 0)
        nt1000 = int(nt1000_vec[pv_idx]) if pv_idx < len(nt1000_vec) else (int(nt1000_vec[0]) if len(nt1000_vec) > 0 else 0)
        out.append(
            {
                "pt": pt_gev,
                "eta": eta_v,
                "phi": phi_v,
                "m": m_gev,
                "e": e_gev,
                "emfrac": float(jem[i]),
                "max_layer_frac": max_layer_frac,
                "ntrk500": nt500,
                "ntrk1000": nt1000,
                "width": float(jwid[i]),
            }
        )
    return out


def pick_best_os_pair(tracks: List[Dict[str, float]]) -> Optional[Tuple[Dict[str, float], Dict[str, float]]]:
    """Select opposite-charge pair with largest di-track pT (ATLAS 2608.03369 rule)."""
    best = None
    best_pt = -1.0
    for i in range(len(tracks)):
        for j in range(i + 1, len(tracks)):
            if tracks[i]["charge"] * tracks[j]["charge"] >= 0:
                continue
            pt_pair = math.hypot(tracks[i]["px"] + tracks[j]["px"], tracks[i]["py"] + tracks[j]["py"])
            if pt_pair > best_pt:
                best_pt = pt_pair
                best = (tracks[i], tracks[j])
    return best


def merge_gsf_and_id_tracks(
    gsf_trks: List[Dict[str, float]],
    id_trks: List[Dict[str, float]],
    ref_eta: float,
    ref_phi: float,
    dr_max: float,
    pt_min: float,
    require_atlas_quality: bool,
    gsf_only: bool = False,
) -> List[Dict[str, float]]:
    """Return deduplicated tracks around (ref_eta, ref_phi), enriching GSF tracks with matched ID TRT hits."""
    selected: List[Dict[str, float]] = []
    sources = [("GSF", gsf_trks)] if gsf_only else [("GSF", gsf_trks), ("ID", id_trks)]
    for src, tlist in sources:
        for trk in tlist:
            if trk["pt"] < pt_min or abs(trk["eta"]) > 2.5:
                continue
            if delta_r(trk["eta"], trk["phi"], ref_eta, ref_phi) > dr_max:
                continue
            if require_atlas_quality:
                if trk["si_hits"] < 7 or trk["ibl"] < 1:
                    continue
                if trk["dz0_sin"] >= 0.5 or trk["d0_sig"] >= 5.0:
                    continue
            if src == "ID" and any(
                delta_r(trk["eta"], trk["phi"], s["eta"], s["phi"]) < 0.015 for s in selected
            ):
                continue
            item = dict(trk)
            if src == "GSF":
                # Borrow TRT hits from geometrically matching InDet track if available
                best_trt = 0
                best_dr = 0.02
                for idt in id_trks:
                    d = delta_r(trk["eta"], trk["phi"], idt["eta"], idt["phi"])
                    if d < best_dr:
                        best_dr = d
                        best_trt = idt["trt_hits"]
                item["trt_hits"] = best_trt
            selected.append(item)
    selected.sort(key=lambda x: -x["pt"])
    return selected


def evaluate_candidate_all_methods(
    ref_eta: float,
    ref_phi: float,
    eles: List[Dict[str, float]],
    clusters: List[Dict[str, float]],
    gsf_trks: List[Dict[str, float]],
    id_trks: List[Dict[str, float]],
    convs: List[Dict[str, float]],
    jets: List[Dict[str, float]],
    regime: str,
) -> Dict[str, float]:
    """Evaluate all 5 methods' candidate preselections & PHYSLITE features around a reference direction."""
    # Nearest reconstructed electron, egamma cluster, and small-R jet
    near_eles = [e for e in eles if delta_r(e["eta"], e["phi"], ref_eta, ref_phi) < 0.15]
    near_eles.sort(key=lambda e: -e["pt"])
    lead_ele = near_eles[0] if near_eles else None

    near_cls = [c for c in clusters if delta_r(c["eta"], c["phi"], ref_eta, ref_phi) < 0.15]
    near_cls.sort(key=lambda c: -c["pt"])
    lead_cl = near_cls[0] if near_cls else None

    near_jets = [j for j in jets if delta_r(j["eta"], j["phi"], ref_eta, ref_phi) < 0.2]
    near_jets.sort(key=lambda j: delta_r(j["eta"], j["phi"], ref_eta, ref_phi))
    lead_jet = near_jets[0] if near_jets else None

    rec: Dict[str, float] = {
        "has_cl": int(lead_cl is not None),
        "has_ele": int(lead_ele is not None),
        "has_jet": int(lead_jet is not None),
        "cl_pt": lead_cl["pt"] if lead_cl else 0.0,
        "cl_eta": lead_cl["eta"] if lead_cl else 9.9,
        "ele_pt": lead_ele["pt"] if lead_ele else 0.0,
        "ele_eta": lead_ele["eta"] if lead_ele else 9.9,
        "ele_f1": lead_ele["f1"] if lead_ele else 0.0,
        "ele_calo_iso_rel": lead_ele["calo_iso_rel"] if lead_ele else 9.9,
        "ele_trk_iso_rel": lead_ele["trk_iso_rel"] if lead_ele else 9.9,
    }

    # --- Helper for pointing features given cluster + pair (t1, t2) ---
    def pair_pointing(cl: Dict[str, float], t1: Dict[str, float], t2: Dict[str, float]) -> Dict[str, float]:
        px = t1["px"] + t2["px"]
        py = t1["py"] + t2["py"]
        pz = t1["pz"] + t2["pz"]
        p12 = math.sqrt(px * px + py * py + pz * pz)
        _, eta12, phi12 = p4_to_pt_eta_phi(px, py, pz)
        t_lead, t_sub = (t1, t2) if t1["pt"] >= t2["pt"] else (t2, t1)
        deta_12 = t_lead["eta"] - t_sub["eta"]
        dr_12 = max(delta_r(t_lead["eta"], t_lead["phi"], t_sub["eta"], t_sub["phi"]), 1e-6)
        return {
            "e_over_p12": min(cl["e"] / max(p12, 0.1), 20.0),
            "e_over_p1": min(cl["e"] / max(t_lead["p"], 0.1), 20.0),
            "deta_l1_lead": cl["eta1"] - t_lead["eta"],
            "deta_l2_pair": cl["eta2"] - eta12,
            "dphi_l2_pair": delta_phi(cl["phi2"], phi12),
            "deta_cl_t1": cl["eta2"] - t_lead["eta"],
            "dphi_cl_t1": delta_phi(cl["phi2"], t_lead["phi"]),
            "dz0_pair": min(abs(t1["dz0"] - t2["dz0"]), 50.0),
            "dr_t12": dr_12,
            "alpha_track": math.asin(max(-1.0, min(1.0, deta_12 / dr_12))),
            "m_trk12": inv_mass_two_tracks(t1, t2),
            "pt_sum12": t1["pt"] + t2["pt"],
            "pt_asym": min(t1["pt"], t2["pt"]) / max(t1["pt"] + t2["pt"], 0.1),
            "trt_sum": float(t1["trt_hits"] + t2["trt_hits"]),
        }

    # Default invalid features
    for pfx in ("m1", "m2a", "m2b_1trk", "m3", "m5"):
        rec[f"{pfx}_presel"] = 0

    # =====================================================================
    # M1: Legacy CMS 2015 (arXiv:1507.03031) — ported onto ATLAS PHYSLITE
    # 1 SC (pT > 30, |eta| < 1.44) + 2 OS GSF tracks (ibl>=1, |d0|<0.2mm, |dz|<1mm, pT1+pT2>44, m_ee<1.5)
    # =====================================================================
    rec["m1_presel_nomass"] = 0
    if lead_cl is not None and lead_cl["pt"] > 30.0 and abs(lead_cl["eta"]) < 1.44:
        m1_trks = []
        for trk in gsf_trks:
            if delta_r(trk["eta"], trk["phi"], lead_cl["eta"], lead_cl["phi"]) > 0.4:
                continue
            if trk["ibl"] < 1 or abs(trk["d0"]) >= 0.2 or abs(trk["dz0"]) >= 1.0:
                continue
            m1_trks.append(trk)
        m1_pair = pick_best_os_pair(m1_trks)
        if m1_pair is not None:
            t1, t2 = m1_pair
            if (t1["pt"] + t2["pt"]) > 44.0:
                m_trk = inv_mass_two_tracks(t1, t2)
                rec["m1_presel_nomass"] = 1
                pf = pair_pointing(lead_cl, t1, t2)
                for k, v in pf.items():
                    rec[f"m1_{k}"] = v
                if m_trk < 1.5:
                    rec["m1_presel"] = 1

    # =====================================================================
    # M2a / M2b: New CMS 2026 (arXiv:2604.13320) — ported onto ATLAS PHYSLITE
    # Barrel reco electron (|eta|<1.4442, ET>20 GeV) + primary GSF track
    #   M2a (HasTrk): secondary track (GSF then ID) pT>10, dR<0.4, |dz|<1mm, si>=8, pix>=1
    #   M2b (HasTrk + NoneEt2): M2a OR single-track with dPt/pT < 0.5
    # =====================================================================
    if lead_ele is not None and abs(lead_ele["eta"]) < 1.4442 and lead_ele["pt"] >= 20.0:
        # Primary GSF track nearest to reco electron
        cand_prim = [
            trk for trk in gsf_trks
            if delta_r(trk["eta"], trk["phi"], lead_ele["eta"], lead_ele["phi"]) < 0.15
        ]
        cand_prim.sort(key=lambda trk: delta_r(trk["eta"], trk["phi"], lead_ele["eta"], lead_ele["phi"]))
        if cand_prim and lead_cl is not None:
            t_prim = cand_prim[0]
            # Search secondary track (GSF first, then deduplicated ID)
            sec_cands = []
            for src, tlist in [("GSF", gsf_trks), ("ID", id_trks)]:
                for trk in tlist:
                    d_prim = delta_r(trk["eta"], trk["phi"], t_prim["eta"], t_prim["phi"])
                    if d_prim < 0.005 or d_prim >= 0.4:
                        continue
                    if trk["pt"] <= 10.0 or trk["si_hits"] < 8 or trk["pix"] < 1:
                        continue
                    if abs(trk["dz0"] - t_prim["dz0"]) >= 1.0:
                        continue
                    if src == "ID" and any(
                        delta_r(trk["eta"], trk["phi"], s["eta"], s["phi"]) < 0.015 for s in sec_cands
                    ):
                        continue
                    sec_cands.append(trk)
            sec_cands.sort(key=lambda trk: abs(trk["dz0"] - t_prim["dz0"]))  # proxy for vertex compatibility
            if sec_cands:
                rec["m2a_presel"] = 1
                pf = pair_pointing(lead_cl, t_prim, sec_cands[0])
                for k, v in pf.items():
                    rec[f"m2a_{k}"] = v
                rec["m2a_f1"] = lead_ele["f1"]
                rec["m2a_calo_iso_rel"] = lead_ele["calo_iso_rel"]
            else:
                if t_prim["dpt_over_pt"] < 0.5:
                    rec["m2b_1trk_presel"] = 1
                    rec["m2b_1trk_e_over_p1"] = min(lead_cl["e"] / max(t_prim["p"], 0.1), 20.0)
                    rec["m2b_1trk_deta_cl_t1"] = lead_cl["eta2"] - t_prim["eta"]
                    rec["m2b_1trk_dphi_cl_t1"] = delta_phi(lead_cl["phi2"], t_prim["phi"])
                    rec["m2b_1trk_f1"] = lead_ele["f1"]
                    rec["m2b_1trk_dpt_over_pt"] = t_prim["dpt_over_pt"]
                    rec["m2b_1trk_calo_iso_rel"] = lead_ele["calo_iso_rel"]
                    rec["m2b_1trk_trk_iso_rel"] = lead_ele["trk_iso_rel"]

    # =====================================================================
    # M3: ATLAS 2021 (arXiv:2103.10322, Sec. 4) — Native ATLAS PHYSLITE
    # Cluster pT>20, |eta|<2.37 excl crack + 2 OS tracks pT>5, |eta|<2.5, Si>=7, IBL>=1,
    # |dz0*sin(th)|<0.5mm, |d0|/sig<5, conversion vertex r>20mm veto
    # =====================================================================
    if lead_cl is not None and lead_cl["pt"] > 20.0 and in_atlas_em_acc(lead_cl["eta"]):
        trks_2021 = merge_gsf_and_id_tracks(
            gsf_trks, id_trks, lead_cl["eta"], lead_cl["phi"],
            dr_max=0.4, pt_min=5.0, require_atlas_quality=True,
        )
        pair_2021 = pick_best_os_pair(trks_2021)
        if pair_2021 is not None:
            t1, t2 = pair_2021
            # Conversion vertex veto (r > 20 mm matching cluster better than best track)
            best_trk = min(trks_2021, key=lambda trk: delta_r(trk["eta"], trk["phi"], lead_cl["eta"], lead_cl["phi"]))
            conv_veto = False
            for cv in convs:
                if cv["r_mm"] > 20.0 and delta_r(cv["eta"], cv["phi"], lead_cl["eta"], lead_cl["phi"]) < 0.1:
                    if abs(lead_cl["e"] - cv["p"]) < abs(lead_cl["e"] - best_trk["p"]):
                        conv_veto = True
                        break
            if not conv_veto:
                rec["m3_presel"] = 1
                pf = pair_pointing(lead_cl, t1, t2)
                for k, v in pf.items():
                    rec[f"m3_{k}"] = v
                rec["m3_f1"] = lead_ele["f1"] if lead_ele else 0.0
                rec["m3_calo_iso_rel"] = lead_ele["calo_iso_rel"] if lead_ele else 0.0
                rec["m3_trk_iso_rel"] = lead_ele["trk_iso_rel"] if lead_ele else 0.0

    # =====================================================================
    # M5: ATLAS 2026 (arXiv:2608.03369, Sec. 4.1-4.2) — Native ATLAS PHYSLITE
    # Cluster pT>20 (final), |eta|<2.37 excl crack + 2 OS tracks pT>0.5, |eta|<2.5,
    # Si>=7, IBL>=1, |dz0*sin(th)|<0.5mm, |d0|/sig<5, max di-track pT pair
    # =====================================================================
    if lead_cl is not None and lead_cl["pt"] > 20.0 and in_atlas_em_acc(lead_cl["eta"]):
        trks_2026 = merge_gsf_and_id_tracks(
            gsf_trks, id_trks, lead_cl["eta"], lead_cl["phi"],
            dr_max=0.4, pt_min=0.5, require_atlas_quality=True,
        )
        pair_2026 = pick_best_os_pair(trks_2026)
        if pair_2026 is not None:
            t1, t2 = pair_2026
            rec["m5_presel"] = 1
            pf = pair_pointing(lead_cl, t1, t2)
            for k, v in pf.items():
                rec[f"m5_{k}"] = v
            rec["m5_f1"] = lead_ele["f1"] if lead_ele else 0.0
            rec["m5_calo_iso_rel"] = lead_ele["calo_iso_rel"] if lead_ele else 0.0
            rec["m5_trk_iso_rel"] = lead_ele["trk_iso_rel"] if lead_ele else 0.0

    # =====================================================================
    # M4: ATLAS 2023 Appendix A.1 (arXiv:2209.15345) — Native ATLAS PHYSLITE
    # Small-R jet + 10/11 exact published BDT features + strict breakdown of
    # kinematic/mass window vs candidate identification!
    # =====================================================================
    rec["m4_has_jet_in_eta"] = 0
    rec["m4_pass_pt450"] = 0
    rec["m4_pass_mjet_60_120"] = 0
    rec["m4_pass_mcls_60"] = 0
    rec["m4_presel_full"] = 0
    rec["m4_presel_relaxed_no_zwindow"] = 0  # Out-of-domain diagnostic (removes pT>450, 60<m<120, m_cls>60, GSF pT>50->5)

    if lead_jet is not None and abs(lead_jet["eta"]) < 2.47:
        rec["m4_has_jet_in_eta"] = 1
        gsf_in_jet_50 = [
            trk for trk in gsf_trks
            if trk["pt"] > 50.0 and delta_r(trk["eta"], trk["phi"], lead_jet["eta"], lead_jet["phi"]) < 0.4
        ]
        gsf_in_jet_5 = [
            trk for trk in gsf_trks
            if trk["pt"] > 5.0 and delta_r(trk["eta"], trk["phi"], lead_jet["eta"], lead_jet["phi"]) < 0.4
        ]
        cl_in_jet_25 = [
            c for c in clusters
            if c["pt"] > 25.0 and delta_r(c["eta"], c["phi"], lead_jet["eta"], lead_jet["phi"]) < 0.4
        ]
        cl_in_jet_15 = [
            c for c in clusters
            if c["pt"] > 15.0 and delta_r(c["eta"], c["phi"], lead_jet["eta"], lead_jet["phi"]) < 0.4
        ]
        cl_in_jet_25.sort(key=lambda c: -c["pt"])
        cl_in_jet_15.sort(key=lambda c: -c["pt"])

        lead_cl_j = cl_in_jet_25[0] if cl_in_jet_25 else (cl_in_jet_15[0] if cl_in_jet_15 else None)
        z_frac = (lead_cl_j["e"] / max(lead_jet["e"], 1.0)) if lead_cl_j else 0.5
        z_clipped = max(0.01, min(0.99, z_frac))
        # Exact Appendix A.1 p.27 formula: m_cls = 0.5 * width * pT_jet / sqrt(z * (1 - z))
        m_cls = 0.5 * lead_jet["width"] * lead_jet["pt"] / math.sqrt(z_clipped * (1.0 - z_clipped))

        pass_pt = lead_jet["pt"] > 450.0
        pass_mjet = 60.0 < lead_jet["m"] < 120.0
        pass_mcls = m_cls > 60.0
        pass_em = lead_jet["emfrac"] > 0.5  # fixed proxy for unpublished pT-dependent f_EM cut
        pass_ntrk = 1 <= lead_jet["ntrk500"] <= 7
        pass_gsf = len(gsf_in_jet_50) >= 1
        pass_pfo_gsf = (lead_jet["ntrk1000"] - len(gsf_in_jet_50)) < 2
        pass_cl = len(cl_in_jet_25) >= 1

        rec["m4_pass_pt450"] = int(pass_pt)
        rec["m4_pass_mjet_60_120"] = int(pass_mjet)
        rec["m4_pass_mcls_60"] = int(pass_mcls)

        # Store all 10 PHYSLITE-available Appendix A.1 features
        rec["m4_jet_pt"] = lead_jet["pt"]
        rec["m4_jet_eta"] = lead_jet["eta"]
        rec["m4_jet_m"] = lead_jet["m"]
        rec["m4_jet_emfrac"] = lead_jet["emfrac"]
        rec["m4_jet_max_layer_frac"] = lead_jet["max_layer_frac"]
        rec["m4_jet_ntrk500"] = float(lead_jet["ntrk500"])
        rec["m4_width_pt_over_m"] = lead_jet["width"] * lead_jet["pt"] / max(lead_jet["m"], 0.5)
        rec["m4_n_gsf_50"] = float(len(gsf_in_jet_50))
        rec["m4_sum_q_gsf_50"] = float(sum(t["charge"] for t in gsf_in_jet_50))
        rec["m4_n_eg_cl_25"] = float(len(cl_in_jet_25))
        rec["m4_m_cls"] = m_cls
        rec["m4_n_gsf_5"] = float(len(gsf_in_jet_5))
        rec["m4_sum_q_gsf_5"] = float(sum(t["charge"] for t in gsf_in_jet_5))
        rec["m4_n_eg_cl_15"] = float(len(cl_in_jet_15))

        if pass_pt and pass_mjet and pass_em and pass_ntrk and pass_gsf and pass_pfo_gsf and pass_cl and pass_mcls:
            rec["m4_presel_full"] = 1

        # Out-of-domain relaxed preselection (removes Z mass & 450 GeV pT window to isolate non-mass ID)
        pass_gsf_rel = len(gsf_in_jet_5) >= 1
        pass_pfo_rel = (lead_jet["ntrk1000"] - len(gsf_in_jet_5)) < 2
        pass_cl_rel = len(cl_in_jet_15) >= 1
        if pass_em and pass_ntrk and pass_gsf_rel and pass_pfo_rel and pass_cl_rel:
            rec["m4_presel_relaxed_no_zwindow"] = 1

    return rec


def extract_low_mass_signal() -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Stream ggH125 -> gamma* gamma -> e+e- gamma (50k events) and evaluate all 5 methods."""
    t0 = time.time()
    tf = ROOT.TFile.Open(URIS["sig_low"][0])
    tree = tf.Get("CollectionTree")
    tree.SetBranchStatus("*", 0)
    enable_branches(tree, TRUTH_ELE_BRANCHES + TRUTH_BOSON_BRANCHES + RECO_BRANCHES)
    n_tot = min(CAPS["sig_low"], int(tree.GetEntries()))

    rows: List[Dict[str, float]] = []
    n_has_pair = 0
    n_in_acc = 0

    for i in range(n_tot):
        tree.GetEntry(i)
        # Find truth gamma* -> e+e- pair (origin == 5)
        t_px = getattr(tree, "TruthElectronsAuxDyn.px")
        t_py = getattr(tree, "TruthElectronsAuxDyn.py")
        t_pz = getattr(tree, "TruthElectronsAuxDyn.pz")
        t_e = getattr(tree, "TruthElectronsAuxDyn.e")
        t_pdg = getattr(tree, "TruthElectronsAuxDyn.pdgId")
        t_orig = getattr(tree, "TruthElectronsAuxDyn.classifierParticleOrigin")

        ep, em = [], []
        for k in range(len(t_pdg)):
            if int(t_orig[k]) != 5:
                continue
            pt_k, eta_k, phi_k = p4_to_pt_eta_phi(t_px[k] / 1000.0, t_py[k] / 1000.0, t_pz[k] / 1000.0)
            item = (pt_k, eta_k, phi_k, t_px[k] / 1000.0, t_py[k] / 1000.0, t_pz[k] / 1000.0, t_e[k] / 1000.0)
            if int(t_pdg[k]) == -11:
                ep.append(item)
            elif int(t_pdg[k]) == 11:
                em.append(item)
        if not ep or not em:
            continue

        # Match to status-23 photon if present
        b_pdg = getattr(tree, "TruthBosonsWithDecayParticlesAuxDyn.pdgId")
        b_st = getattr(tree, "TruthBosonsWithDecayParticlesAuxDyn.status")
        b_px = getattr(tree, "TruthBosonsWithDecayParticlesAuxDyn.px")
        b_py = getattr(tree, "TruthBosonsWithDecayParticlesAuxDyn.py")
        b_pz = getattr(tree, "TruthBosonsWithDecayParticlesAuxDyn.pz")
        gstars = []
        for k in range(len(b_pdg)):
            if int(b_pdg[k]) == 22 and int(b_st[k]) == 23:
                gstars.append(p4_to_pt_eta_phi(b_px[k] / 1000.0, b_py[k] / 1000.0, b_pz[k] / 1000.0))

        best_pair = None
        best_score = 999.0
        for p1 in ep:
            for p2 in em:
                spx, spy, spz, se = p1[3] + p2[3], p1[4] + p2[4], p1[5] + p2[5], p1[6] + p2[6]
                pt_ee, eta_ee, phi_ee = p4_to_pt_eta_phi(spx, spy, spz)
                m_ee = math.sqrt(max(0.0, se * se - spx * spx - spy * spy - spz * spz))
                if m_ee < 0.05 or m_ee >= 30.0:
                    continue
                if gstars:
                    d_g = min(delta_r(eta_ee, phi_ee, g[1], g[2]) for g in gstars)
                    if d_g < 0.2 and d_g < best_score:
                        best_score = d_g
                        best_pair = (p1, p2, pt_ee, eta_ee, phi_ee, m_ee)
                else:
                    best_pair = (p1, p2, pt_ee, eta_ee, phi_ee, m_ee)
                    break

        if best_pair is None:
            continue
        n_has_pair += 1
        p1, p2, pt_ee, eta_ee, phi_ee, m_ee = best_pair
        if not (in_atlas_em_acc(p1[1]) and in_atlas_em_acc(p2[1]) and pt_ee > 20.0):
            continue
        n_in_acc += 1

        dr_ee = delta_r(p1[1], p1[2], p2[1], p2[2])
        z_share = min(p1[6], p2[6]) / max(p1[6] + p2[6], 1e-6)

        pv_idx, pv_z = get_primary_vertex(tree)
        eles = extract_electrons(tree)
        clusters = extract_clusters(tree)
        gsf_trks = extract_tracks(tree, "GSFTrackParticles", pv_z)
        id_trks = extract_tracks(tree, "InDetTrackParticles", pv_z)
        convs = extract_conversions(tree)
        jets = extract_jets(tree, pv_idx)

        # Standard Resolved 2-electron baseline (match 2 distinct reco electrons within dR < 0.1)
        m1_cands = [idx for idx, e in enumerate(eles) if e["pt"] > 4.5 and delta_r(e["eta"], e["phi"], p1[1], p1[2]) < 0.1]
        m2_cands = [idx for idx, e in enumerate(eles) if e["pt"] > 4.5 and delta_r(e["eta"], e["phi"], p2[1], p2[2]) < 0.1]
        res_reco = 0
        res_med = 0
        res_loose = 0
        for i1 in m1_cands:
            for i2 in m2_cands:
                if i1 == i2:
                    continue
                if eles[i1]["charge"] * eles[i2]["charge"] < 0:
                    res_reco = 1
                    if eles[i1]["lh_loose"] and eles[i2]["lh_loose"]:
                        res_loose = 1
                    if eles[i1]["lh_medium"] and eles[i2]["lh_medium"]:
                        res_med = 1

        rec = evaluate_candidate_all_methods(
            eta_ee, phi_ee, eles, clusters, gsf_trks, id_trks, convs, jets, regime="low_mass"
        )
        rec.update(
            {
                "event_id": i,
                "is_signal": 1,
                "species": "sig_low_gamstar",
                "truth_dr": dr_ee,
                "truth_pt": pt_ee,
                "truth_eta": eta_ee,
                "truth_m": m_ee,
                "truth_z": z_share,
                "in_barrel_pt30": int(abs(eta_ee) < 1.44 and pt_ee > 30.0),
                "resolved_2e_reco": res_reco,
                "resolved_2e_lhloose": res_loose,
                "resolved_2e_lhmedium": res_med,
            }
        )
        rows.append(rec)

    tf.Close()
    print(f"[sig_low] processed={n_tot}, pairs={n_has_pair}, in_acc={n_in_acc} in {time.time()-t0:.1f}s")
    return pd.DataFrame(rows), {"processed": n_tot, "has_pair": n_has_pair, "in_acc": n_in_acc}


def extract_high_pt_z_signal() -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Single-pass sequential scan of Sh_2211_Zee_maxHTpTV2 files (150k events) for pT(Z)>450 GeV, 66<m<116."""
    t0 = time.time()
    rows: List[Dict[str, float]] = []
    total_scanned = 0
    total_highz = 0
    total_in_acc = 0

    for f_idx, uri in enumerate(URIS["sig_highZ"]):
        tf_t0 = time.time()
        tf = ROOT.TFile.Open(uri)
        if not tf or tf.IsZombie():
            print(f"[sig_highZ] WARN failed to open {uri}", flush=True)
            continue
        tree = tf.Get("CollectionTree")
        n_file = min(CAPS["sig_highZ_per_file"], int(tree.GetEntries()))
        total_scanned += n_file

        # Plain sequential tree.GetEntry(i) leverages ROOT's 30 MB TTreeCache prefetching over XRootD (~1,300 evt/s)
        tree.SetBranchStatus("*", 0)
        enable_branches(tree, TRUTH_ELE_BRANCHES + RECO_BRANCHES)

        n_sel_file = 0
        for i in range(n_file):
            tree.GetEntry(i)
            t_px = getattr(tree, "TruthElectronsAuxDyn.px")
            if len(t_px) < 2:
                continue
            t_py = getattr(tree, "TruthElectronsAuxDyn.py")
            t_pz = getattr(tree, "TruthElectronsAuxDyn.pz")
            t_e = getattr(tree, "TruthElectronsAuxDyn.e")
            t_pdg = getattr(tree, "TruthElectronsAuxDyn.pdgId")
            ep = [k for k in range(len(t_pdg)) if int(t_pdg[k]) == -11]
            em = [k for k in range(len(t_pdg)) if int(t_pdg[k]) == 11]
            if not ep or not em:
                continue
            kp = max(ep, key=lambda k: t_px[k] ** 2 + t_py[k] ** 2)
            km = max(em, key=lambda k: t_px[k] ** 2 + t_py[k] ** 2)
            spx = (t_px[kp] + t_px[km]) / 1000.0
            spy = (t_py[kp] + t_py[km]) / 1000.0
            spz = (t_pz[kp] + t_pz[km]) / 1000.0
            se = (t_e[kp] + t_e[km]) / 1000.0
            pt_ee, eta_ee, phi_ee = p4_to_pt_eta_phi(spx, spy, spz)
            m_ee = math.sqrt(max(0.0, se * se - spx * spx - spy * spy - spz * spz))
            if not (pt_ee > 450.0 and 66.0 < m_ee < 116.0):
                continue
            total_highz += 1
            p1 = p4_to_pt_eta_phi(t_px[kp] / 1000.0, t_py[kp] / 1000.0, t_pz[kp] / 1000.0)
            p2 = p4_to_pt_eta_phi(t_px[km] / 1000.0, t_py[km] / 1000.0, t_pz[km] / 1000.0)
            if not (in_atlas_em_acc(eta_ee) and in_atlas_em_acc(p1[1]) and in_atlas_em_acc(p2[1])):
                continue
            total_in_acc += 1
            n_sel_file += 1
            e1, e2 = t_e[kp] / 1000.0, t_e[km] / 1000.0
            z_share = min(e1, e2) / max(e1 + e2, 1e-6)
            dr_ee = delta_r(p1[1], p1[2], p2[1], p2[2])

            pv_idx, pv_z = get_primary_vertex(tree)
            eles = extract_electrons(tree)
            clusters = extract_clusters(tree)
            gsf_trks = extract_tracks(tree, "GSFTrackParticles", pv_z)
            id_trks = extract_tracks(tree, "InDetTrackParticles", pv_z)
            convs = extract_conversions(tree)
            jets = extract_jets(tree, pv_idx)

            # ATLAS 2023 Sec. 4 standard electron baseline: pT > 25 GeV, MediumLH, opposite sign
            m1_cands = [idx for idx, e in enumerate(eles) if e["pt"] > 25.0 and delta_r(e["eta"], e["phi"], p1[1], p1[2]) < 0.1]
            m2_cands = [idx for idx, e in enumerate(eles) if e["pt"] > 25.0 and delta_r(e["eta"], e["phi"], p2[1], p2[2]) < 0.1]
            res_reco = 0
            res_loose = 0
            res_med = 0
            for i1 in m1_cands:
                for i2 in m2_cands:
                    if i1 == i2:
                        continue
                    if eles[i1]["charge"] * eles[i2]["charge"] < 0:
                        res_reco = 1
                        if eles[i1]["lh_loose"] and eles[i2]["lh_loose"]:
                            res_loose = 1
                        if eles[i1]["lh_medium"] and eles[i2]["lh_medium"]:
                            res_med = 1

            rec = evaluate_candidate_all_methods(
                eta_ee, phi_ee, eles, clusters, gsf_trks, id_trks, convs, jets, regime="high_pt_z"
            )
            rec.update(
                {
                    "event_id": f_idx * 100000 + i,
                    "is_signal": 1,
                    "species": "sig_high_z",
                    "truth_dr": dr_ee,
                    "truth_pt": pt_ee,
                    "truth_eta": eta_ee,
                    "truth_m": m_ee,
                    "truth_z": z_share,
                    "in_barrel": int(abs(eta_ee) < 1.4442),
                    "resolved_2e_reco": res_reco,
                    "resolved_2e_lhloose": res_loose,
                    "resolved_2e_lhmedium": res_med,
                }
            )
            rows.append(rec)
        tf.Close()
        print(f"  [sig_highZ] file {f_idx+1}/{len(URIS['sig_highZ'])}: selected={n_sel_file} (cum={len(rows)}) in {time.time()-tf_t0:.1f}s", flush=True)

    print(f"[sig_highZ] scanned={total_scanned}, highZ={total_highz}, in_acc={total_in_acc} in {time.time()-t0:.1f}s", flush=True)
    return pd.DataFrame(rows), {"scanned": total_scanned, "highZ": total_highz, "in_acc": total_in_acc}


def extract_background_sample(
    sample_key: str,
    species: str,
    regime: str,
    pt_min: float,
    max_events_per_file: int,
    fast_filter_highpt: bool = False,
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Extract background candidates (distinct by species: single_electron, qcd_jet, prompt_photon)."""
    t0 = time.time()
    rows: List[Dict[str, float]] = []
    n_scanned = 0
    n_candidates = 0

    for f_idx, uri in enumerate(URIS[sample_key]):
        tf = ROOT.TFile.Open(uri)
        if not tf or tf.IsZombie():
            print(f"[{sample_key}] WARN failed to open {uri}")
            continue
        tree = tf.Get("CollectionTree")
        n_file = min(max_events_per_file, int(tree.GetEntries()))
        n_scanned += n_file

        if fast_filter_highpt:
            # Plain sequential tree.GetEntry(i) leverages ROOT's TTreeCache over XRootD
            tree.SetBranchStatus("*", 0)
            enable_branches(tree, TRUTH_ELE_BRANCHES + RECO_BRANCHES)
            for i in range(n_file):
                tree.GetEntry(i)
                t_px = getattr(tree, "TruthElectronsAuxDyn.px")
                t_py = getattr(tree, "TruthElectronsAuxDyn.py")
                t_pz = getattr(tree, "TruthElectronsAuxDyn.pz")
                t_orig = getattr(tree, "TruthElectronsAuxDyn.classifierParticleOrigin")
                prompt_truth = []
                for k in range(len(t_px)):
                    if int(t_orig[k]) in (10, 12, 13):
                        pt_k, eta_k, phi_k = p4_to_pt_eta_phi(t_px[k] / 1000.0, t_py[k] / 1000.0, t_pz[k] / 1000.0)
                        if pt_k >= pt_min and in_atlas_em_acc(eta_k):
                            prompt_truth.append((pt_k, eta_k, phi_k))
                if not prompt_truth:
                    continue
                prompt_truth.sort(key=lambda x: -x[0])
                pv_idx, pv_z = get_primary_vertex(tree)
                eles = extract_electrons(tree)
                clusters = extract_clusters(tree)
                gsf_trks = extract_tracks(tree, "GSFTrackParticles", pv_z)
                id_trks = extract_tracks(tree, "InDetTrackParticles", pv_z)
                convs = extract_conversions(tree)
                jets = extract_jets(tree, pv_idx)
                n_candidates += 1
                ref_pt, ref_eta, ref_phi = prompt_truth[0]
                rec = evaluate_candidate_all_methods(
                    ref_eta, ref_phi, eles, clusters, gsf_trks, id_trks, convs, jets, regime=regime
                )
                rec.update(
                    {
                        "event_id": f_idx * 100000 + i,
                        "is_signal": 0,
                        "species": species,
                        "truth_dr": -1.0,
                        "truth_pt": ref_pt,
                        "truth_eta": ref_eta,
                        "truth_m": -1.0,
                        "truth_z": -1.0,
                        "resolved_2e_reco": 0,
                        "resolved_2e_lhloose": 0,
                        "resolved_2e_lhmedium": 0,
                    }
                )
                rows.append(rec)
            tf.Close()
            continue

        tree.SetBranchStatus("*", 0)
        enable_branches(tree, TRUTH_ELE_BRANCHES + RECO_BRANCHES)
        iter_indices = range(n_file)

        for i in iter_indices:
            tree.GetEntry(i)
            pv_idx, pv_z = get_primary_vertex(tree)
            eles = extract_electrons(tree)
            clusters = extract_clusters(tree)
            gsf_trks = extract_tracks(tree, "GSFTrackParticles", pv_z)
            id_trks = extract_tracks(tree, "InDetTrackParticles", pv_z)
            convs = extract_conversions(tree)
            jets = extract_jets(tree, pv_idx)

            # Define reference candidate object cleanly per background species!
            ref_obj = None
            if species == "single_electron":
                # Truth-matched prompt single electron from W -> e nu
                t_px = getattr(tree, "TruthElectronsAuxDyn.px")
                t_py = getattr(tree, "TruthElectronsAuxDyn.py")
                t_pz = getattr(tree, "TruthElectronsAuxDyn.pz")
                t_orig = getattr(tree, "TruthElectronsAuxDyn.classifierParticleOrigin")
                prompt_truth = []
                for k in range(len(t_px)):
                    if int(t_orig[k]) in (10, 12, 13):  # prompt W/Z/top electron
                        pt_k, eta_k, phi_k = p4_to_pt_eta_phi(t_px[k] / 1000.0, t_py[k] / 1000.0, t_pz[k] / 1000.0)
                        if pt_k >= pt_min and in_atlas_em_acc(eta_k):
                            prompt_truth.append((pt_k, eta_k, phi_k))
                if not prompt_truth:
                    continue
                prompt_truth.sort(key=lambda x: -x[0])
                ref_obj = prompt_truth[0]
            elif species == "qcd_jet":
                # Leading small-R jet in EM acceptance with pT >= pt_min
                cand_jets = [j for j in jets if j["pt"] >= pt_min and abs(j["eta"]) < 2.37]
                if not cand_jets:
                    continue
                cand_jets.sort(key=lambda j: -j["pt"])
                ref_obj = (cand_jets[0]["pt"], cand_jets[0]["eta"], cand_jets[0]["phi"])
            elif species == "prompt_photon":
                # Leading reconstructed photon in EM acceptance with pT >= pt_min
                p_pt = getattr(tree, "AnalysisPhotonsAuxDyn.pt")
                p_eta = getattr(tree, "AnalysisPhotonsAuxDyn.eta")
                p_phi = getattr(tree, "AnalysisPhotonsAuxDyn.phi")
                cand_ph = [
                    (float(p_pt[k]) / 1000.0, float(p_eta[k]), float(p_phi[k]))
                    for k in range(len(p_pt))
                    if float(p_pt[k]) / 1000.0 >= pt_min and in_atlas_em_acc(float(p_eta[k]))
                ]
                if not cand_ph:
                    continue
                cand_ph.sort(key=lambda x: -x[0])
                ref_obj = cand_ph[0]

            if ref_obj is None:
                continue
            n_candidates += 1
            ref_pt, ref_eta, ref_phi = ref_obj
            rec = evaluate_candidate_all_methods(
                ref_eta, ref_phi, eles, clusters, gsf_trks, id_trks, convs, jets, regime=regime
            )
            rec.update(
                {
                    "event_id": f_idx * 100000 + i,
                    "is_signal": 0,
                    "species": species,
                    "truth_dr": -1.0,
                    "truth_pt": ref_pt,
                    "truth_eta": ref_eta,
                    "truth_m": -1.0,
                    "truth_z": -1.0,
                    "resolved_2e_reco": 0,
                    "resolved_2e_lhloose": 0,
                    "resolved_2e_lhmedium": 0,
                }
            )
            rows.append(rec)
        tf.Close()

    print(f"[{sample_key} ({species})] scanned={n_scanned}, candidates={n_candidates} in {time.time()-t0:.1f}s")
    return pd.DataFrame(rows), {"scanned": n_scanned, "candidates": n_candidates}


def assign_splits(df: pd.DataFrame, seed: int) -> pd.Series:
    """Deterministic event-level 3-way split: 50% train, 25% cal (threshold), 25% test."""
    rng = np.random.default_rng(seed)
    n = len(df)
    perm = rng.permutation(n)
    split = np.empty(n, dtype=object)
    n_tr = int(0.50 * n)
    n_cal = int(0.25 * n)
    split[perm[:n_tr]] = "train"
    split[perm[n_tr : n_tr + n_cal]] = "cal"
    split[perm[n_tr + n_cal :]] = "test"
    return pd.Series(split, index=df.index)


def train_and_calibrate_surrogate(
    sig_df: pd.DataFrame,
    bkg_df: pd.DataFrame,
    presel_col: str,
    features: List[str],
    model_kind: str,
    target_fpr: float,
    cal_bkg_species: Optional[List[str]],
    seed: int,
) -> Dict[str, object]:
    """Train on 50% train split, calibrate threshold on 25% cal split for target_fpr, evaluate on 25% test split."""
    # Filter to preselected candidates (for signal, exclude resolved_2e_lhmedium to match merged recovery!)
    sig_cand = sig_df[(sig_df[presel_col] == 1) & (sig_df["resolved_2e_lhmedium"] == 0)].copy()
    bkg_cand = bkg_df[bkg_df[presel_col] == 1].copy()

    def clean_x(d: pd.DataFrame) -> np.ndarray:
        x = d[features].fillna(-999.0).replace([np.inf, -np.inf], -999.0).to_numpy(dtype=np.float64)
        return x

    s_tr = sig_cand[sig_cand["split"] == "train"]
    b_tr = bkg_cand[bkg_cand["split"] == "train"]
    s_cal = sig_cand[sig_cand["split"] == "cal"]
    b_cal = bkg_cand[bkg_cand["split"] == "cal"]
    if cal_bkg_species:
        b_cal_ref = b_cal[b_cal["species"].isin(cal_bkg_species)]
        if len(b_cal_ref) < 20:
            b_cal_ref = b_cal
    else:
        b_cal_ref = b_cal
    s_te = sig_cand[sig_cand["split"] == "test"]
    b_te = bkg_cand[bkg_cand["split"] == "test"]

    if len(s_tr) < 20 or len(b_tr) < 20 or len(b_cal_ref) < 10 or len(s_te) < 5:
        return {
            "trained": False,
            "reason": f"insufficient_candidates (s_tr={len(s_tr)}, b_tr={len(b_tr)}, b_cal={len(b_cal_ref)}, s_te={len(s_te)})",
            "n_s_tr": len(s_tr),
            "n_b_tr": len(b_tr),
            "n_b_cal": len(b_cal_ref),
            "n_s_te": len(s_te),
            "n_b_te": len(b_te),
        }

    x_tr = np.vstack([clean_x(s_tr), clean_x(b_tr)])
    y_tr = np.concatenate([np.ones(len(s_tr), dtype=int), np.zeros(len(b_tr), dtype=int)])
    # Balance sample weights between signal and background in training
    w_tr = np.concatenate(
        [np.full(len(s_tr), 0.5 / len(s_tr)), np.full(len(b_tr), 0.5 / len(b_tr))]
    )

    if model_kind == "histgbdt":
        clf = HistGradientBoostingClassifier(
            max_iter=150, max_depth=4, learning_rate=0.06, min_samples_leaf=15, random_state=seed
        )
    else:
        clf = GradientBoostingClassifier(
            n_estimators=150, max_depth=3, learning_rate=0.06, subsample=0.8, random_state=seed
        )
    clf.fit(x_tr, y_tr, sample_weight=w_tr)

    # Calibrate threshold on validation background split for target_fpr
    b_cal_scores = clf.predict_proba(clean_x(b_cal_ref))[:, 1]
    threshold = float(np.quantile(b_cal_scores, 1.0 - target_fpr))

    # Evaluate on untouched 25% test split
    s_te_scores = clf.predict_proba(clean_x(s_te))[:, 1]
    b_te_scores = clf.predict_proba(clean_x(b_te))[:, 1] if len(b_te) > 0 else np.array([])

    s_te_pass = s_te_scores > threshold
    auc = float(roc_auc_score(
        np.concatenate([np.ones(len(s_te)), np.zeros(len(b_te))]),
        np.concatenate([s_te_scores, b_te_scores]),
    )) if len(b_te) >= 5 else float("nan")

    # Per-species background FPR on test split (both conditional on preselection and vs all species candidates)
    bkg_fpr_by_species = {}
    for sp in sorted(bkg_df["species"].unique()):
        sp_all_te = bkg_df[(bkg_df["species"] == sp) & (bkg_df["split"] == "test")]
        sp_cand_te = b_te[b_te["species"] == sp]
        n_all = len(sp_all_te)
        n_cand = len(sp_cand_te)
        if n_cand > 0:
            sc = clf.predict_proba(clean_x(sp_cand_te))[:, 1]
            k_pass = int(np.sum(sc > threshold))
        else:
            k_pass = 0
        bkg_fpr_by_species[sp] = {
            "n_all_test": n_all,
            "n_presel_test": n_cand,
            "k_pass_id_test": k_pass,
            "presel_rate": (n_cand / n_all) if n_all > 0 else float("nan"),
            "cond_fpr": (k_pass / n_cand) if n_cand > 0 else float("nan"),
            "total_fpr": (k_pass / n_all) if n_all > 0 else float("nan"),
        }

    # Also return test-set boolean pass mask aligned to sig_df test rows for DeltaR plotting!
    pass_idx_set = set(s_te.index[s_te_pass].tolist())
    bkg_pass_idx_set = set()
    if len(b_te) > 0:
        bkg_pass_idx_set = set(b_te.index[b_te_scores > threshold].tolist())
    return {
        "trained": True,
        "threshold": threshold,
        "target_fpr": target_fpr,
        "auc_test": auc,
        "n_s_tr": len(s_tr),
        "n_b_tr": len(b_tr),
        "n_b_cal": len(b_cal_ref),
        "n_s_te_presel": len(s_te),
        "k_s_te_pass": int(np.sum(s_te_pass)),
        "cond_eff_test": float(np.mean(s_te_pass)),
        "bkg_fpr_by_species": bkg_fpr_by_species,
        "pass_sig_indices": pass_idx_set,
        "pass_bkg_indices": bkg_pass_idx_set,
    }


def compute_regime_results(
    regime_name: str,
    sig_df: pd.DataFrame,
    bkg_df: pd.DataFrame,
    cal_bkg_species: List[str],
    dr_bins: List[float],
) -> Tuple[List[Dict[str, object]], List[Dict[str, object]], List[Dict[str, object]]]:
    """Run all 5 methods on one signal regime and return (summary_rows, dr_curve_rows, bkg_rows)."""
    sig_df = sig_df.copy()
    bkg_df = bkg_df.copy()
    sig_df["split"] = assign_splits(sig_df, SEED + (1 if regime_name == "low_mass" else 2))
    # Split each background species independently 50/25/25 so all species are evenly represented
    bkg_splits = []
    for sp_i, sp in enumerate(sorted(bkg_df["species"].unique())):
        sub = bkg_df[bkg_df["species"] == sp]
        bkg_splits.append(assign_splits(sub, SEED + 100 + sp_i + (0 if regime_name == "low_mass" else 50)))
    bkg_df["split"] = pd.concat(bkg_splits).reindex(bkg_df.index)

    sig_te = sig_df[sig_df["split"] == "test"]
    n_all = len(sig_df)
    n_te = len(sig_te)
    k_res_all = int(sig_df["resolved_2e_lhmedium"].sum())
    k_res_te = int(sig_te["resolved_2e_lhmedium"].sum())

    summary_rows: List[Dict[str, object]] = []
    bkg_rows: List[Dict[str, object]] = []
    dr_rows: List[Dict[str, object]] = []

    # Baseline row: Standard Resolved 2e (LHMedium)
    e_res, lo_res, hi_res = clopper_pearson(k_res_all, n_all)
    e_res_te, lo_res_te, hi_res_te = clopper_pearson(k_res_te, n_te)
    summary_rows.append(
        {
            "regime": regime_name,
            "method_id": "M0_Resolved2e",
            "method_label": "標準2電子再構成 (ATLAS Resolved 2e LHMedium)",
            "repro_level": "公開実装を実行（PHYSLITE 公式フラグ）",
            "stage": "基準（Resolved 2e LHMedium）",
            "k_full": k_res_all,
            "n_full": n_all,
            "eff_full": e_res,
            "err_lo_full": lo_res,
            "err_hi_full": hi_res,
            "k_test": k_res_te,
            "n_test": n_te,
            "eff_test": e_res_te,
            "err_lo_test": lo_res_te,
            "err_hi_test": hi_res_te,
            "cond_k_test": k_res_te,
            "cond_n_test": int(sig_te["resolved_2e_reco"].sum()),
            "cond_eff_test": (k_res_te / int(sig_te["resolved_2e_reco"].sum())) if int(sig_te["resolved_2e_reco"].sum()) > 0 else float("nan"),
            "comb_k_test": k_res_te,
            "comb_eff_test": e_res_te,
            "comb_err_lo_test": lo_res_te,
            "comb_err_hi_test": hi_res_te,
            "auc_test": float("nan"),
            "notes": "共通 truth 分母に対する標準 resolved 2e 基準",
        }
    )

    # Feature specifications per method
    method_specs = [
        (
            "M1_CMS2015",
            "旧 CMS 2015 (1507.03031) [ATLAS PHYSLITE 移植]",
            "論文記載の事前選別を再実装（移植）＋公開変数代理モデル",
            "m1_presel",
            ["m1_e_over_p12", "m1_deta_l2_pair", "m1_dphi_l2_pair", "m1_dr_t12", "m1_pt_asym", "m1_m_trk12", "cl_pt", "ele_f1"],
            "gbdt",
            "SC pT>30, |eta|<1.44, 2 OS GSF (pT1+pT2>44, m_ee<1.5 GeV); 横方向シャワー形状・rho 欠落",
        ),
        (
            "M2a_CMS2026_TwoTrack",
            "新 CMS 2026 Two-track のみ (2604.13320) [ATLAS PHYSLITE 移植]",
            "論文記載の事前選別を再実装（移植）＋公開変数代理モデル",
            "m2a_presel",
            ["m2a_alpha_track", "m2a_deta_cl_t1", "m2a_dphi_cl_t1", "m2a_deta_l2_pair", "m2a_dphi_l2_pair", "m2a_e_over_p12", "m2a_dr_t12", "m2a_f1"],
            "gbdt",
            "Barrel |eta|<1.4442, 2nd track pT>10, dR<0.4; ECAL結晶 U5x5 共分散欠落（公開XMLはCMS背景で別途実行済）",
        ),
        (
            "M2b_CMS2026_1TrkPart",
            "新 CMS 2026 Single-track 部分 (NoneEt2 相当) [ATLAS PHYSLITE 移植]",
            "論文記載の事前選別を再実装（移植）＋公開変数代理モデル",
            "m2b_1trk_presel",
            ["m2b_1trk_e_over_p1", "m2b_1trk_deta_cl_t1", "m2b_1trk_dphi_cl_t1", "m2b_1trk_f1", "m2b_1trk_dpt_over_pt", "m2b_1trk_calo_iso_rel"],
            "gbdt",
            "M2a 非該当の barrel 1-track + dPt/pT<0.5; full5x5_sigIeIe / E1x5oE5x5 欠落",
        ),
        (
            "M3_ATLAS2021",
            "ATLAS 2021 (2103.10322) [原論文事前選別＋代理モデル]",
            "論文記載の事前選別を再実装＋公開変数代理モデル",
            "m3_presel",
            ["m3_e_over_p12", "m3_e_over_p1", "m3_deta_l2_pair", "m3_dphi_l2_pair", "m3_dr_t12", "m3_dz0_pair", "m3_trt_sum", "m3_f1", "m3_calo_iso_rel", "m3_trk_iso_rel", "cl_pt"],
            "gbdt",
            "原論文 Sec.4: 2 OS tracks pT>5, Si>=7, IBL>=1, conv veto + MVA(shower+TRT+kin); shower shape & eProbabilityHT 欠落",
        ),
        (
            "M4_ATLAS2023_Full",
            "ATLAS 2023 App. A.1 (2209.15345) [完全事前選別＋10/11変数代理BDT]",
            "論文記載の事前選別を再実装＋公開変数代理モデル",
            "m4_presel_full",
            ["m4_jet_pt", "m4_jet_eta", "m4_jet_m", "m4_jet_emfrac", "m4_jet_max_layer_frac", "m4_jet_ntrk500", "m4_width_pt_over_m", "m4_n_gsf_50", "m4_sum_q_gsf_50", "m4_n_eg_cl_25"],
            "gbdt",
            "Small-R jet pT>450, 60<m_jet<120, m_cls>60, 1<=Ntrk<=7, GSF pT>50; n_constituent 欠落・pT依存f_EM/BDT閾値非公開",
        ),
        (
            "M5_ATLAS2026",
            "ATLAS 2026 LightGBM (2608.03369) [事前選別＋5 pointing代理HistGBDT]",
            "論文記載の事前選別を再実装＋公開変数代理モデル",
            "m5_presel",
            ["m5_e_over_p12", "m5_deta_l1_lead", "m5_deta_l2_pair", "m5_dphi_l2_pair", "m5_dz0_pair", "m5_f1", "m5_calo_iso_rel", "m5_trk_iso_rel"],
            "histgbdt",
            "Track pT>0.5, max di-track pT + 5 pointing 変数 (LightGBM相当 HistGBDT); shower shapes 欠落",
        ),
    ]

    # Out-of-domain diagnostic rows:
    # - In low_mass: M4_Relaxed (removing Z pT>450 & mass 60-120 window)
    # - In high_pt_z: M1_NoMass (removing m_ee < 1.5 GeV cut)
    if regime_name == "low_mass":
        method_specs.append(
            (
                "M4_ATLAS2023_NoZWindow_OOD",
                "ATLAS 2023 App. A.1 [適用範囲外診断: Z質量・pT窓解除]",
                "適用範囲外診断（質量窓脱落 vs 識別失敗の分離）",
                "m4_presel_relaxed_no_zwindow",
                ["m4_jet_pt", "m4_jet_eta", "m4_jet_m", "m4_jet_emfrac", "m4_jet_max_layer_frac", "m4_jet_ntrk500", "m4_width_pt_over_m", "m4_n_gsf_5", "m4_sum_q_gsf_5", "m4_n_eg_cl_15"],
                "gbdt",
                "低質量信号への適用範囲外テスト: pT>450 / 60<m<120 / m_cls>60 / GSF pT>50 を外し、非質量ジェット識別能を分離",
            )
        )
    else:
        method_specs.append(
            (
                "M1_CMS2015_NoMassCut_OOD",
                "旧 CMS 2015 [適用範囲外診断: m_ee<1.5 GeV 窓解除]",
                "適用範囲外診断（低質量窓脱落の分離）",
                "m1_presel_nomass",
                ["m1_e_over_p12", "m1_deta_l2_pair", "m1_dphi_l2_pair", "m1_dr_t12", "m1_pt_asym", "m1_m_trk12", "cl_pt", "ele_f1"],
                "gbdt",
                "オンシェルZへの適用範囲外テスト: m_ee<1.5 GeV 窓を外した場合の2-GSF事前選別回収率",
            )
        )

    # Store test-set pass index sets for combining M2a + M2b and for DeltaR curves
    pass_sets: Dict[str, set] = {}
    bkg_pass_sets: Dict[str, set] = {}
    presel_cols_map: Dict[str, str] = {}

    for mid, mlabel, rlevel, pcol, feats, mkind, note in method_specs:
        presel_cols_map[mid] = pcol
        excl_presel_full = (sig_df["resolved_2e_lhmedium"] == 0) & (sig_df[pcol] == 1)
        excl_presel_te = (sig_te["resolved_2e_lhmedium"] == 0) & (sig_te[pcol] == 1)
        k_pf = int(excl_presel_full.sum())
        k_pt = int(excl_presel_te.sum())
        e_pf, lo_pf, hi_pf = clopper_pearson(k_pf, n_all)
        e_pt, lo_pt, hi_pt = clopper_pearson(k_pt, n_te)
        c_pf, clo_pf, chi_pf = clopper_pearson(k_res_all + k_pf, n_all)
        c_pt, clo_pt, chi_pt = clopper_pearson(k_res_te + k_pt, n_te)

        # Row A: Exclusive Merged Candidate Preselection
        summary_rows.append(
            {
                "regime": regime_name,
                "method_id": mid,
                "method_label": mlabel,
                "repro_level": rlevel,
                "stage": "追加候補回収（事前選別、Resolved重複除外）",
                "k_full": k_pf,
                "n_full": n_all,
                "eff_full": e_pf,
                "err_lo_full": lo_pf,
                "err_hi_full": hi_pf,
                "k_test": k_pt,
                "n_test": n_te,
                "eff_test": e_pt,
                "err_lo_test": lo_pt,
                "err_hi_test": hi_pt,
                "cond_k_test": k_pt,
                "cond_n_test": k_pt,
                "cond_eff_test": 1.0 if k_pt > 0 else float("nan"),
                "comb_k_test": k_res_te + k_pt,
                "comb_eff_test": c_pt,
                "comb_err_lo_test": clo_pt,
                "comb_err_hi_test": chi_pt,
                "auc_test": float("nan"),
                "notes": note,
            }
        )

        # Train + calibrate surrogate at 10% FPR
        res = train_and_calibrate_surrogate(
            sig_df, bkg_df, pcol, feats, mkind, target_fpr=0.10, cal_bkg_species=cal_bkg_species, seed=SEED
        )
        if res["trained"]:
            pass_sets[mid] = res["pass_sig_indices"]
            bkg_pass_sets[mid] = res["pass_bkg_indices"]
            k_id_te = res["k_s_te_pass"]
            e_id_te, lo_id_te, hi_id_te = clopper_pearson(k_id_te, n_te)
            comb_k = k_res_te + k_id_te
            comb_e, comb_lo, comb_hi = clopper_pearson(comb_k, n_te)
            summary_rows.append(
                {
                    "regime": regime_name,
                    "method_id": mid,
                    "method_label": mlabel,
                    "repro_level": rlevel,
                    "stage": "最終代理ID通過（10% FPR較正、Resolved重複除外）",
                    "k_full": -1,
                    "n_full": -1,
                    "eff_full": float("nan"),
                    "err_lo_full": float("nan"),
                    "err_hi_full": float("nan"),
                    "k_test": k_id_te,
                    "n_test": n_te,
                    "eff_test": e_id_te,
                    "err_lo_test": lo_id_te,
                    "err_hi_test": hi_id_te,
                    "cond_k_test": k_id_te,
                    "cond_n_test": res["n_s_te_presel"],
                    "cond_eff_test": res["cond_eff_test"],
                    "comb_k_test": comb_k,
                    "comb_eff_test": comb_e,
                    "comb_err_lo_test": comb_lo,
                    "comb_err_hi_test": comb_hi,
                    "auc_test": res["auc_test"],
                    "notes": f"3分割評価(50/25/25); val閾値={res['threshold']:.3f} (target 10% FPR); {note}",
                }
            )
            for sp, st in res["bkg_fpr_by_species"].items():
                cfpr, clo, chi = clopper_pearson(st["k_pass_id_test"], st["n_presel_test"])
                tfpr, tlo, thi = clopper_pearson(st["k_pass_id_test"], st["n_all_test"])
                bkg_rows.append(
                    {
                        "regime": regime_name,
                        "method_id": mid,
                        "species": sp,
                        "n_all_test": st["n_all_test"],
                        "n_presel_test": st["n_presel_test"],
                        "k_pass_id_test": st["k_pass_id_test"],
                        "presel_rate": st["presel_rate"],
                        "cond_fpr": cfpr,
                        "cond_fpr_lo": clo,
                        "cond_fpr_hi": chi,
                        "total_fpr": tfpr,
                        "total_fpr_lo": tlo,
                        "total_fpr_hi": thi,
                    }
                )
        else:
            pass_sets[mid] = set()
            bkg_pass_sets[mid] = set()
            summary_rows.append(
                {
                    "regime": regime_name,
                    "method_id": mid,
                    "method_label": mlabel,
                    "repro_level": rlevel,
                    "stage": "最終代理ID通過（10% FPR較正、Resolved重複除外）",
                    "k_full": -1,
                    "n_full": -1,
                    "eff_full": float("nan"),
                    "err_lo_full": float("nan"),
                    "err_hi_full": float("nan"),
                    "k_test": 0,
                    "n_test": n_te,
                    "eff_test": 0.0 if k_pt == 0 else float("nan"),
                    "err_lo_test": 0.0,
                    "err_hi_test": clopper_pearson(0, n_te)[2] if k_pt == 0 else float("nan"),
                    "cond_k_test": 0,
                    "cond_n_test": k_pt,
                    "cond_eff_test": float("nan"),
                    "comb_k_test": k_res_te,
                    "comb_eff_test": e_res_te,
                    "comb_err_lo_test": lo_res_te,
                    "comb_err_hi_test": hi_res_te,
                    "auc_test": float("nan"),
                    "notes": f"適用範囲外または候補数不足: {res['reason']}; {note}",
                }
            )
            # Still log preselection background rates per species
            for sp in sorted(bkg_df["species"].unique()):
                sp_all_te = bkg_df[(bkg_df["species"] == sp) & (bkg_df["split"] == "test")]
                n_all_sp = len(sp_all_te)
                n_pr_sp = int((sp_all_te[pcol] == 1).sum())
                bkg_rows.append(
                    {
                        "regime": regime_name,
                        "method_id": mid,
                        "species": sp,
                        "n_all_test": n_all_sp,
                        "n_presel_test": n_pr_sp,
                        "k_pass_id_test": 0,
                        "presel_rate": (n_pr_sp / n_all_sp) if n_all_sp > 0 else float("nan"),
                        "cond_fpr": float("nan"),
                        "cond_fpr_lo": float("nan"),
                        "cond_fpr_hi": float("nan"),
                        "total_fpr": 0.0 if n_pr_sp == 0 else float("nan"),
                        "total_fpr_lo": 0.0,
                        "total_fpr_hi": clopper_pearson(0, n_all_sp)[2] if n_pr_sp == 0 else float("nan"),
                    }
                )

    # Combine M2b_CMS2026_Combined = M2a_CMS2026_TwoTrack (exclusive) + M2b_CMS2026_1TrkPart (exclusive)
    # Note: m2a_presel and m2b_1trk_presel are mutually exclusive by construction!
    excl_m2comb_full = (sig_df["resolved_2e_lhmedium"] == 0) & ((sig_df["m2a_presel"] == 1) | (sig_df["m2b_1trk_presel"] == 1))
    excl_m2comb_te = (sig_te["resolved_2e_lhmedium"] == 0) & ((sig_te["m2a_presel"] == 1) | (sig_te["m2b_1trk_presel"] == 1))
    k_m2c_pf = int(excl_m2comb_full.sum())
    k_m2c_pt = int(excl_m2comb_te.sum())
    e_m2c_pf, lo_m2c_pf, hi_m2c_pf = clopper_pearson(k_m2c_pf, n_all)
    e_m2c_pt, lo_m2c_pt, hi_m2c_pt = clopper_pearson(k_m2c_pt, n_te)
    c_m2c_pt, clo_m2c_pt, chi_m2c_pt = clopper_pearson(k_res_te + k_m2c_pt, n_te)
    summary_rows.append(
        {
            "regime": regime_name,
            "method_id": "M2b_CMS2026_Combined",
            "method_label": "新 CMS 2026 Two-track + Single-track 併用 (2604.13320) [ATLAS PHYSLITE 移植]",
            "repro_level": "論文記載の事前選別を再実装（移植）＋公開変数代理モデル",
            "stage": "追加候補回収（事前選別、Resolved重複除外）",
            "k_full": k_m2c_pf,
            "n_full": n_all,
            "eff_full": e_m2c_pf,
            "err_lo_full": lo_m2c_pf,
            "err_hi_full": hi_m2c_pf,
            "k_test": k_m2c_pt,
            "n_test": n_te,
            "eff_test": e_m2c_pt,
            "err_lo_test": lo_m2c_pt,
            "err_hi_test": hi_m2c_pt,
            "cond_k_test": k_m2c_pt,
            "cond_n_test": k_m2c_pt,
            "cond_eff_test": 1.0 if k_m2c_pt > 0 else float("nan"),
            "comb_k_test": k_res_te + k_m2c_pt,
            "comb_eff_test": c_m2c_pt,
            "comb_err_lo_test": clo_m2c_pt,
            "comb_err_hi_test": chi_m2c_pt,
            "auc_test": float("nan"),
            "notes": "Two-track (M2a) と排他 Single-track (NoneEt2 相当) の併用",
        }
    )
    pass_sets["M2b_CMS2026_Combined"] = pass_sets["M2a_CMS2026_TwoTrack"] | pass_sets["M2b_CMS2026_1TrkPart"]
    bkg_pass_sets["M2b_CMS2026_Combined"] = bkg_pass_sets["M2a_CMS2026_TwoTrack"] | bkg_pass_sets["M2b_CMS2026_1TrkPart"]
    for sp in sorted(bkg_df["species"].unique()):
        sp_te = bkg_df[(bkg_df["species"] == sp) & (bkg_df["split"] == "test")]
        sp_pr = sp_te[(sp_te["m2a_presel"] == 1) | (sp_te["m2b_1trk_presel"] == 1)]
        k_p = int(sp_pr.index.isin(bkg_pass_sets["M2b_CMS2026_Combined"]).sum())
        cfpr, clo, chi = clopper_pearson(k_p, len(sp_pr))
        tfpr, tlo, thi = clopper_pearson(k_p, len(sp_te))
        bkg_rows.append(
            {
                "regime": regime_name,
                "method_id": "M2b_CMS2026_Combined",
                "species": sp,
                "n_all_test": len(sp_te),
                "n_presel_test": len(sp_pr),
                "k_pass_id_test": k_p,
                "presel_rate": (len(sp_pr) / len(sp_te)) if len(sp_te) > 0 else float("nan"),
                "cond_fpr": cfpr,
                "cond_fpr_lo": clo,
                "cond_fpr_hi": chi,
                "total_fpr": tfpr,
                "total_fpr_lo": tlo,
                "total_fpr_hi": thi,
            }
        )
    k_m2c_id = len(pass_sets["M2b_CMS2026_Combined"])
    e_m2c_id, lo_m2c_id, hi_m2c_id = clopper_pearson(k_m2c_id, n_te)
    comb_m2c_e, comb_m2c_lo, comb_m2c_hi = clopper_pearson(k_res_te + k_m2c_id, n_te)
    summary_rows.append(
        {
            "regime": regime_name,
            "method_id": "M2b_CMS2026_Combined",
            "method_label": "新 CMS 2026 Two-track + Single-track 併用 (2604.13320) [ATLAS PHYSLITE 移植]",
            "repro_level": "論文記載の事前選別を再実装（移植）＋公開変数代理モデル",
            "stage": "最終代理ID通過（10% FPR較正、Resolved重複除外）",
            "k_full": -1,
            "n_full": -1,
            "eff_full": float("nan"),
            "err_lo_full": float("nan"),
            "err_hi_full": float("nan"),
            "k_test": k_m2c_id,
            "n_test": n_te,
            "eff_test": e_m2c_id,
            "err_lo_test": lo_m2c_id,
            "err_hi_test": hi_m2c_id,
            "cond_k_test": k_m2c_id,
            "cond_n_test": k_m2c_pt,
            "cond_eff_test": (k_m2c_id / k_m2c_pt) if k_m2c_pt > 0 else float("nan"),
            "comb_k_test": k_res_te + k_m2c_id,
            "comb_eff_test": comb_m2c_e,
            "comb_err_lo_test": comb_m2c_lo,
            "comb_err_hi_test": comb_m2c_hi,
            "auc_test": float("nan"),
            "notes": "M2a (Two-track) + M2b_1Trk (Single-track) 排他併用（各々10% FPR較正）",
        }
    )

    # Also compute binned efficiency vs truth DeltaR_ee (both preselection on full sample and final ID on test split!)
    curve_methods = [
        "M0_Resolved2e",
        "M1_CMS2015",
        "M2a_CMS2026_TwoTrack",
        "M2b_CMS2026_Combined",
        "M3_ATLAS2021",
        "M4_ATLAS2023_Full",
        "M5_ATLAS2026",
    ]
    if regime_name == "low_mass":
        curve_methods.append("M4_ATLAS2023_NoZWindow_OOD")

    for b_idx in range(len(dr_bins) - 1):
        lo_b, hi_b = dr_bins[b_idx], dr_bins[b_idx + 1]
        sub_full = sig_df[(sig_df["truth_dr"] >= lo_b) & (sig_df["truth_dr"] < hi_b)]
        sub_te = sig_te[(sig_te["truth_dr"] >= lo_b) & (sig_te["truth_dr"] < hi_b)]
        nf = len(sub_full)
        nt = len(sub_te)
        for mid in curve_methods:
            if mid == "M0_Resolved2e":
                kf = int(sub_full["resolved_2e_lhmedium"].sum())
                kt = int(sub_te["resolved_2e_lhmedium"].sum())
                kt_id = kt
            elif mid == "M2b_CMS2026_Combined":
                pf_mask = (sub_full["resolved_2e_lhmedium"] == 1) | (sub_full["m2a_presel"] == 1) | (sub_full["m2b_1trk_presel"] == 1)
                pt_mask = (sub_te["resolved_2e_lhmedium"] == 1) | (sub_te["m2a_presel"] == 1) | (sub_te["m2b_1trk_presel"] == 1)
                id_mask = (sub_te["resolved_2e_lhmedium"] == 1) | sub_te.index.isin(pass_sets[mid])
                kf = int(pf_mask.sum())
                kt = int(pt_mask.sum())
                kt_id = int(id_mask.sum())
            else:
                pcol = presel_cols_map[mid]
                pf_mask = (sub_full["resolved_2e_lhmedium"] == 1) | (sub_full[pcol] == 1)
                pt_mask = (sub_te["resolved_2e_lhmedium"] == 1) | (sub_te[pcol] == 1)
                id_mask = (sub_te["resolved_2e_lhmedium"] == 1) | sub_te.index.isin(pass_sets[mid])
                kf = int(pf_mask.sum())
                kt = int(pt_mask.sum())
                kt_id = int(id_mask.sum())

            ef, elof, ehif = clopper_pearson(kf, nf)
            et, elot, ehit = clopper_pearson(kt, nt)
            eid, eloid, ehiid = clopper_pearson(kt_id, nt)
            dr_rows.append(
                {
                    "regime": regime_name,
                    "method_id": mid,
                    "dr_lo": lo_b,
                    "dr_hi": hi_b,
                    "dr_mid": 0.5 * (lo_b + hi_b),
                    "n_full": nf,
                    "comb_presel_k_full": kf,
                    "comb_presel_eff_full": ef,
                    "comb_presel_lo_full": elof,
                    "comb_presel_hi_full": ehif,
                    "n_test": nt,
                    "comb_presel_k_test": kt,
                    "comb_presel_eff_test": et,
                    "comb_id_k_test": kt_id,
                    "comb_id_eff_test": eid,
                    "comb_id_lo_test": eloid,
                    "comb_id_hi_test": ehiid,
                }
            )

    return summary_rows, dr_rows, bkg_rows


def main() -> None:
    t_start = time.time()
    cache_dir = RESULTS_DIR / "five_method_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    meta: Dict[str, object] = {"seed": SEED, "samples": {}}

    # 1. Extract or load cached Regime 1 (Low-mass) datasets
    print("=== Regime 1: Low-mass H -> gamma* gamma -> e+e- gamma ===")
    sig_low, m = extract_low_mass_signal()
    meta["samples"]["sig_low"] = m
    bkg_low_wenu, m = extract_background_sample("bkg_low_wenu", "single_electron", "low_mass", 20.0, CAPS["bkg_low_wenu"])
    meta["samples"]["bkg_low_wenu"] = m
    bkg_low_jet, m = extract_background_sample("bkg_low_jet", "qcd_jet", "low_mass", 20.0, CAPS["bkg_low_jet"])
    meta["samples"]["bkg_low_jet"] = m
    bkg_low_photon, m = extract_background_sample("bkg_low_photon", "prompt_photon", "low_mass", 20.0, CAPS["bkg_low_photon"])
    meta["samples"]["bkg_low_photon"] = m
    bkg_low = pd.concat([bkg_low_wenu, bkg_low_jet, bkg_low_photon], ignore_index=True)

    # 2. Extract Regime 2 (High-pT on-shell Z -> e+e-) datasets
    print("\n=== Regime 2: High-pT on-shell Z -> e+e- (pT > 450 GeV, 66 < m < 116 GeV) ===")
    sig_highz, m = extract_high_pt_z_signal()
    meta["samples"]["sig_highZ"] = m
    bkg_high_wenu, m = extract_background_sample(
        "bkg_high_wenu", "single_electron", "high_pt_z", 200.0, CAPS["bkg_high_wenu_per_file"], fast_filter_highpt=True
    )
    meta["samples"]["bkg_high_wenu"] = m
    bkg_high_jet, m = extract_background_sample("bkg_high_jet", "qcd_jet", "high_pt_z", 450.0, CAPS["bkg_high_jet"])
    meta["samples"]["bkg_high_jet"] = m
    bkg_high_photon, m = extract_background_sample("bkg_high_photon", "prompt_photon", "high_pt_z", 450.0, CAPS["bkg_high_photon"])
    meta["samples"]["bkg_high_photon"] = m
    bkg_high = pd.concat([bkg_high_wenu, bkg_high_jet, bkg_high_photon], ignore_index=True)

    # Save cached DataFrames as CSV for fast inspection & re-analysis
    sig_low.to_csv(cache_dir / "sig_low.csv", index=False)
    sig_highz.to_csv(cache_dir / "sig_highz.csv", index=False)

    # 3. Evaluate all 5 methods in both regimes
    dr_bins_low = [0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.15, 0.20, 0.30, 0.50]
    dr_bins_high = [0.0, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50]

    sum_low, dr_low, bkg_r_low = compute_regime_results(
        "low_mass", sig_low, bkg_low, cal_bkg_species=["single_electron"], dr_bins=dr_bins_low
    )
    sum_high, dr_high, bkg_r_high = compute_regime_results(
        "high_pt_z", sig_highz, bkg_high, cal_bkg_species=["qcd_jet", "prompt_photon", "single_electron"], dr_bins=dr_bins_high
    )

    # Also compute matched Barrel-only sub-denominator diagnostics (|eta|<1.44, pT>30 in low_mass; |eta|<1.4442 in high_pt_z)
    barrel_diag = {}
    for name, df_sub, mask in [
        ("low_mass_barrel_pt30", sig_low, (sig_low["truth_eta"].abs() < 1.44) & (sig_low["truth_pt"] > 30.0)),
        ("high_pt_z_barrel", sig_highz, sig_highz["truth_eta"].abs() < 1.4442),
    ]:
        sub = df_sub[mask]
        n = len(sub)
        res_k = int(sub["resolved_2e_lhmedium"].sum())
        not_res = sub["resolved_2e_lhmedium"] == 0
        barrel_diag[name] = {
            "n_truth": n,
            "resolved_2e_lhmedium_k": res_k,
            "resolved_2e_lhmedium_eff": res_k / n if n else 0.0,
            "M1_CMS2015_excl_presel_k": int((not_res & (sub["m1_presel"] == 1)).sum()),
            "M2a_CMS2026_2trk_excl_presel_k": int((not_res & (sub["m2a_presel"] == 1)).sum()),
            "M2b_CMS2026_comb_excl_presel_k": int((not_res & ((sub["m2a_presel"] == 1) | (sub["m2b_1trk_presel"] == 1))).sum()),
            "M3_ATLAS2021_excl_presel_k": int((not_res & (sub["m3_presel"] == 1)).sum()),
            "M4_ATLAS2023_full_excl_presel_k": int((not_res & (sub["m4_presel_full"] == 1)).sum()),
            "M5_ATLAS2026_excl_presel_k": int((not_res & (sub["m5_presel"] == 1)).sum()),
        }

    # Explicit ATLAS 2023 OOD cut-by-cut breakdown on low_mass (separating mass/pT window vs ID!)
    not_res_low = sig_low[sig_low["resolved_2e_lhmedium"] == 0]
    m4_ood_breakdown = {
        "n_non_resolved_low_mass": int(len(not_res_low)),
        "has_smallR_jet_in_eta2p47": int(not_res_low["m4_has_jet_in_eta"].sum()),
        "pass_jet_pt450": int(not_res_low["m4_pass_pt450"].sum()),
        "pass_jet_m_60_120": int(not_res_low["m4_pass_mjet_60_120"].sum()),
        "pass_mcls_60": int(not_res_low["m4_pass_mcls_60"].sum()),
        "pass_full_appA1_presel": int(not_res_low["m4_presel_full"].sum()),
        "pass_relaxed_no_zwindow_presel": int(not_res_low["m4_presel_relaxed_no_zwindow"].sum()),
    }

    # Kinematics overlap diagnostics between low_mass and high_pt_z
    kin_summary = {}
    for nm, df_s in [("low_mass", sig_low), ("high_pt_z", sig_highz)]:
        kin_summary[nm] = {
            "n_truth": int(len(df_s)),
            "dr_q10_q50_q90": [float(np.quantile(df_s["truth_dr"], q)) for q in (0.1, 0.5, 0.9)],
            "pt_q10_q50_q90": [float(np.quantile(df_s["truth_pt"], q)) for q in (0.1, 0.5, 0.9)],
            "m_q10_q50_q90": [float(np.quantile(df_s["truth_m"], q)) for q in (0.1, 0.5, 0.9)],
            "z_q10_q50_q90": [float(np.quantile(df_s["truth_z"], q)) for q in (0.1, 0.5, 0.9)],
            "abs_eta_q50_q90": [float(np.quantile(df_s["truth_eta"].abs(), q)) for q in (0.5, 0.9)],
        }

    # Write CSV & JSON artifacts
    pd.DataFrame(sum_low + sum_high).to_csv(RESULTS_DIR / "five_method_summary.csv", index=False)
    pd.DataFrame(dr_low + dr_high).to_csv(RESULTS_DIR / "five_method_eff_vs_dr.csv", index=False)
    pd.DataFrame(bkg_r_low + bkg_r_high).to_csv(RESULTS_DIR / "five_method_background_fpr.csv", index=False)

    meta["barrel_matched_diagnostics"] = barrel_diag
    meta["m4_atlas2023_ood_breakdown_low_mass"] = m4_ood_breakdown
    meta["signal_kinematics"] = kin_summary
    meta["elapsed_sec"] = round(time.time() - t_start, 1)

    (RESULTS_DIR / "five_method_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"\n[DONE] Saved five_method_{{summary,eff_vs_dr,background_fpr}}.csv and five_method_meta.json in {time.time()-t_start:.1f}s")
    print("\n--- Barrel-matched diagnostics ---")
    print(json.dumps(barrel_diag, indent=2))
    print("\n--- ATLAS 2023 OOD breakdown on Low-Mass ---")
    print(json.dumps(m4_ood_breakdown, indent=2))


if __name__ == "__main__":
    main()
