#!/usr/bin/env python3
"""Quantitative comparative analysis on real ATLAS 13 TeV Geant4 DAOD_PHYSLITE Open Data.

Streams real ATLAS Run 2 MC over XRootD from CERN Open Data:
  - Signal: mc20_13TeV ggH125 -> gamma* gamma -> e+e- gamma (recid=80012, DOI 10.7483/OPENDATA.ATLAS.Z2J9.709J)
  - Background: mc20_13TeV Sherpa 2.2.11 W -> e nu (recid=80010, DOI 10.7483/OPENDATA.ATLAS.K5SU.X65Y)

Measures on a common truth-level denominator:
  1. Standard ATLAS resolved 2-electron reco and LHLoose/LHMedium/LHTight efficiencies
     vs. DeltaR(ee), pT(ee), m(ee), and energy sharing z = min(E1,E2)/(E1+E2).
  2. Exclusive topology breakdown: Resolved 2e, Merged 1e+2trk (ATLAS-like preselection),
     Merged 1e+1trk (single-track merged), Photon-only, and Lost.
  3. Conditional ID efficiency vs. total efficiency (truth denominator).
  4. Approximate PHYSLITE-only pointing/E-over-p ROC comparison (strict 50/50 train/test split,
     explicitly distinguished from official ATLAS MVA which requires stripped shower shapes).
"""

from __future__ import annotations

import csv
import json
import math
import pathlib
import sys
import time
from typing import Dict, List, Tuple

import numpy as np
import ROOT
from scipy.stats import beta as beta_dist
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, roc_curve

ROOT.gErrorIgnoreLevel = ROOT.kError

SIG_URI = "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.38191334._000001.pool.root.1"
BKG_URI = "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37621631._000001.pool.root.1"

MAX_SIG_EVENTS = 50000
MAX_BKG_EVENTS = 20000
SEED = 20261207


def delta_phi(a: float, b: float) -> float:
    return math.atan2(math.sin(a - b), math.cos(a - b))


def delta_r(eta1: float, phi1: float, eta2: float, phi2: float) -> float:
    return math.hypot(eta1 - eta2, delta_phi(phi1, phi2))


def clopper_pearson(k: int, n: int, alpha: float = 0.31731050786291415) -> Tuple[float, float, float]:
    """Return (eff, err_lo, err_hi) for 68.27% (1-sigma) Clopper-Pearson interval."""
    if n <= 0:
        return float("nan"), 0.0, 0.0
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


def extract_tracks(t, prefix: str) -> List[Dict[str, float]]:
    qop = getattr(t, f"{prefix}AuxDyn.qOverP")
    theta = getattr(t, f"{prefix}AuxDyn.theta")
    phi = getattr(t, f"{prefix}AuxDyn.phi")
    z0 = getattr(t, f"{prefix}AuxDyn.z0")
    d0 = getattr(t, f"{prefix}AuxDyn.d0")
    n_ibl = getattr(t, f"{prefix}AuxDyn.numberOfInnermostPixelLayerHits")
    n_pix = getattr(t, f"{prefix}AuxDyn.numberOfPixelHits")
    n_sct = getattr(t, f"{prefix}AuxDyn.numberOfSCTHits")
    out = []
    for i in range(len(qop)):
        q = float(qop[i])
        if abs(q) < 1e-12:
            continue
        th = float(theta[i])
        if th <= 1e-4 or th >= math.pi - 1e-4:
            continue
        p_gev = abs(1.0 / q) / 1000.0
        pt_gev = p_gev * math.sin(th)
        eta = -math.log(math.tan(0.5 * th))
        charge = 1 if q > 0 else -1
        ibl = byte_to_int(n_ibl[i])
        si_hits = byte_to_int(n_pix[i]) + byte_to_int(n_sct[i])
        out.append(
            {
                "pt": pt_gev,
                "p": p_gev,
                "eta": eta,
                "phi": float(phi[i]),
                "theta": th,
                "charge": charge,
                "z0": float(z0[i]),
                "d0": float(d0[i]),
                "ibl": ibl,
                "si_hits": si_hits,
                "px": pt_gev * math.cos(float(phi[i])),
                "py": pt_gev * math.sin(float(phi[i])),
                "pz": p_gev * math.cos(th),
            }
        )
    return out


def setup_branches(tree, is_sig: bool) -> None:
    tree.SetBranchStatus("*", 0)
    branches = [
        "TruthElectronsAuxDyn.px",
        "TruthElectronsAuxDyn.py",
        "TruthElectronsAuxDyn.pz",
        "TruthElectronsAuxDyn.e",
        "TruthElectronsAuxDyn.pdgId",
        "TruthElectronsAuxDyn.classifierParticleOrigin",
        "TruthElectronsAuxDyn.classifierParticleType",
        "AnalysisElectronsAuxDyn.pt",
        "AnalysisElectronsAuxDyn.eta",
        "AnalysisElectronsAuxDyn.phi",
        "AnalysisElectronsAuxDyn.charge",
        "AnalysisElectronsAuxDyn.f1",
        "AnalysisElectronsAuxDyn.DFCommonElectronsLHLoose",
        "AnalysisElectronsAuxDyn.DFCommonElectronsLHMedium",
        "AnalysisElectronsAuxDyn.DFCommonElectronsLHTight",
        "AnalysisElectronsAuxDyn.topoetcone20",
        "AnalysisPhotonsAuxDyn.pt",
        "AnalysisPhotonsAuxDyn.eta",
        "AnalysisPhotonsAuxDyn.phi",
        "egammaClustersAuxDyn.calE",
        "egammaClustersAuxDyn.calEta",
        "egammaClustersAuxDyn.calPhi",
        "egammaClustersAuxDyn.ETA2CALOFRAME",
        "egammaClustersAuxDyn.PHI2CALOFRAME",
        "GSFTrackParticlesAuxDyn.qOverP",
        "GSFTrackParticlesAuxDyn.theta",
        "GSFTrackParticlesAuxDyn.phi",
        "GSFTrackParticlesAuxDyn.z0",
        "GSFTrackParticlesAuxDyn.d0",
        "GSFTrackParticlesAuxDyn.numberOfInnermostPixelLayerHits",
        "GSFTrackParticlesAuxDyn.numberOfPixelHits",
        "GSFTrackParticlesAuxDyn.numberOfSCTHits",
        "InDetTrackParticlesAuxDyn.qOverP",
        "InDetTrackParticlesAuxDyn.theta",
        "InDetTrackParticlesAuxDyn.phi",
        "InDetTrackParticlesAuxDyn.z0",
        "InDetTrackParticlesAuxDyn.d0",
        "InDetTrackParticlesAuxDyn.numberOfInnermostPixelLayerHits",
        "InDetTrackParticlesAuxDyn.numberOfPixelHits",
        "InDetTrackParticlesAuxDyn.numberOfSCTHits",
    ]
    if is_sig:
        branches += [
            "TruthBosonsWithDecayParticlesAuxDyn.pdgId",
            "TruthBosonsWithDecayParticlesAuxDyn.status",
            "TruthBosonsWithDecayParticlesAuxDyn.px",
            "TruthBosonsWithDecayParticlesAuxDyn.py",
            "TruthBosonsWithDecayParticlesAuxDyn.pz",
            "TruthBosonsWithDecayParticlesAuxDyn.e",
            "TruthBosonsWithDecayParticlesAuxDyn.m",
        ]
    for b in branches:
        if tree.GetBranch(b):
            tree.SetBranchStatus(b, 1)


def select_tracks_near_cluster(
    gsf_trks: List[Dict[str, float]],
    id_trks: List[Dict[str, float]],
    ref_eta: float,
    ref_phi: float,
    dr_max: float = 0.4,
) -> List[Dict[str, float]]:
    """Select ATLAS-like merged-ee candidate tracks (2103.10322 / 2608.03369 criteria)."""
    # Prefer GSF tracks, supplement with distinct InDet tracks (dR > 0.01 deduplication)
    selected: List[Dict[str, float]] = []
    for src, trk_list in [("GSF", gsf_trks), ("ID", id_trks)]:
        for trk in trk_list:
            if trk["pt"] < 5.0 or abs(trk["eta"]) > 2.5:
                continue
            if trk["si_hits"] < 7 or trk["ibl"] < 1:
                continue
            if delta_r(trk["eta"], trk["phi"], ref_eta, ref_phi) > dr_max:
                continue
            # Deduplicate ID tracks that overlap an already-selected GSF track
            if src == "ID" and any(
                delta_r(trk["eta"], trk["phi"], s["eta"], s["phi"]) < 0.015 for s in selected
            ):
                continue
            item = dict(trk)
            item["src"] = src
            selected.append(item)
    selected.sort(key=lambda x: -x["pt"])
    return selected


def pick_best_os_pair(tracks: List[Dict[str, float]]) -> Tuple[Dict[str, float], Dict[str, float]] | None:
    """ATLAS 2608.03369 rule: among opposite-charge pairs, pick the pair with largest di-track pT."""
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


def compute_pointing_features(
    cl_e_gev: float,
    cl_eta: float,
    cl_phi: float,
    ele_f1: float,
    tracks: List[Dict[str, float]],
) -> Dict[str, float]:
    """Compute PHYSLITE-available pointing & E/p features for a merged/single candidate."""
    os_pair = pick_best_os_pair(tracks)
    has_os_pair = os_pair is not None
    t1 = os_pair[0] if os_pair is not None else (tracks[0] if tracks else None)
    t2 = os_pair[1] if os_pair is not None else None

    if t1 is None:
        return {
            "has_os_pair": 0,
            "n_tracks": len(tracks),
            "e_over_p1": -1.0,
            "e_over_p12": -1.0,
            "deta_cl_t1": 9.9,
            "dphi_cl_t1": 9.9,
            "deta_cl_pair": 9.9,
            "dphi_cl_pair": 9.9,
            "dz0_pair": 99.0,
            "dr_t12": -1.0,
            "f1": ele_f1,
        }

    e_over_p1 = cl_e_gev / max(t1["p"], 0.1)
    deta_t1 = cl_eta - t1["eta"]
    dphi_t1 = delta_phi(cl_phi, t1["phi"])

    if t2 is not None:
        px = t1["px"] + t2["px"]
        py = t1["py"] + t2["py"]
        pz = t1["pz"] + t2["pz"]
        p12 = math.sqrt(px * px + py * py + pz * pz)
        _, eta12, phi12 = p4_to_pt_eta_phi(px, py, pz)
        e_over_p12 = cl_e_gev / max(p12, 0.1)
        deta_pair = cl_eta - eta12
        dphi_pair = delta_phi(cl_phi, phi12)
        dz0_pair = abs(t1["z0"] - t2["z0"])
        dr_t12 = delta_r(t1["eta"], t1["phi"], t2["eta"], t2["phi"])
    else:
        e_over_p12 = e_over_p1
        deta_pair = deta_t1
        dphi_pair = dphi_t1
        dz0_pair = 99.0
        dr_t12 = -1.0

    return {
        "has_os_pair": int(has_os_pair),
        "n_tracks": len(tracks),
        "e_over_p1": float(min(e_over_p1, 20.0)),
        "e_over_p12": float(min(e_over_p12, 20.0)),
        "deta_cl_t1": float(deta_t1),
        "dphi_cl_t1": float(dphi_t1),
        "deta_cl_pair": float(deta_pair),
        "dphi_cl_pair": float(dphi_pair),
        "dz0_pair": float(min(dz0_pair, 50.0)),
        "dr_t12": float(dr_t12),
        "f1": float(ele_f1),
    }


def run_signal(max_events: int) -> Tuple[List[Dict[str, float]], Dict[str, int]]:
    t0 = time.time()
    tf = ROOT.TFile.Open(SIG_URI)
    tree = tf.Get("CollectionTree")
    setup_branches(tree, is_sig=True)
    n_tot = min(max_events, int(tree.GetEntries()))

    records: List[Dict[str, float]] = []
    cutflow = {
        "events_processed": n_tot,
        "has_truth_gamstar_ee_pair": 0,
        "truth_in_acceptance_pt_cuts": 0,
        "resolved_2e_reco": 0,
        "resolved_2e_lhloose": 0,
        "resolved_2e_lhmedium": 0,
        "resolved_2e_lhtight": 0,
        "merged_1e_any": 0,
        "merged_1e_two_track_os": 0,
        "merged_1e_single_track": 0,
        "merged_cluster_no_ele_two_track": 0,
        "photon_only_no_ele": 0,
        "lost_no_em_object": 0,
    }

    for i in range(n_tot):
        tree.GetEntry(i)
        # 1. Find Higgs decay photons (gamma* / gamma) in TruthBosonsWithDecayParticles (pdgId==22, status==23)
        # Note: in mc20 ggH125_gamstargam DAOD_PHYSLITE, TruthBosonsWithDecayParticles stores nominal m=0 for pdgId=22;
        # we therefore match the opposite-sign TruthElectrons pair (origin==5) whose 4-vector sum matches a status-23 photon
        # and has m_ee > 0.05 GeV (excluding material conversions of the real photon which sit near 2*m_e).
        bpdg = tree.__getattr__("TruthBosonsWithDecayParticlesAuxDyn.pdgId")
        bstat = tree.__getattr__("TruthBosonsWithDecayParticlesAuxDyn.status")
        bpx = tree.__getattr__("TruthBosonsWithDecayParticlesAuxDyn.px")
        bpy = tree.__getattr__("TruthBosonsWithDecayParticlesAuxDyn.py")
        bpz = tree.__getattr__("TruthBosonsWithDecayParticlesAuxDyn.pz")
        bm = tree.__getattr__("TruthBosonsWithDecayParticlesAuxDyn.m")

        gamstars = []
        for k in range(len(bpdg)):
            if int(bpdg[k]) == 22 and int(bstat[k]) == 23:
                gpt, geta, gphi = p4_to_pt_eta_phi(float(bpx[k]), float(bpy[k]), float(bpz[k]))
                gamstars.append((gpt / 1000.0, geta, gphi, float(bm[k]) / 1000.0))

        # 2. Match opposite-sign TruthElectrons (origin==5 from gamma*->ee)
        epx = tree.__getattr__("TruthElectronsAuxDyn.px")
        epy = tree.__getattr__("TruthElectronsAuxDyn.py")
        epz = tree.__getattr__("TruthElectronsAuxDyn.pz")
        ee = tree.__getattr__("TruthElectronsAuxDyn.e")
        epdg = tree.__getattr__("TruthElectronsAuxDyn.pdgId")
        eorig = tree.__getattr__("TruthElectronsAuxDyn.classifierParticleOrigin")

        teles = []
        for k in range(len(epx)):
            if int(eorig[k]) != 5:
                continue
            pt, eta, phi = p4_to_pt_eta_phi(float(epx[k]), float(epy[k]), float(epz[k]))
            if pt < 2000.0:
                continue
            teles.append(
                {
                    "pt": pt / 1000.0,
                    "eta": eta,
                    "phi": phi,
                    "px": float(epx[k]) / 1000.0,
                    "py": float(epy[k]) / 1000.0,
                    "pz": float(epz[k]) / 1000.0,
                    "e": float(ee[k]) / 1000.0,
                    "pdg": int(epdg[k]),
                }
            )

        matched_pair = None
        if len(teles) >= 2 and gamstars:
            best_diff = 1e9
            for a in range(len(teles)):
                for b in range(a + 1, len(teles)):
                    if teles[a]["pdg"] * teles[b]["pdg"] >= 0:
                        continue
                    spx = teles[a]["px"] + teles[b]["px"]
                    spy = teles[a]["py"] + teles[b]["py"]
                    spz = teles[a]["pz"] + teles[b]["pz"]
                    se = teles[a]["e"] + teles[b]["e"]
                    spt, seta, sphi = p4_to_pt_eta_phi(spx, spy, spz)
                    sm2 = max(0.0, se * se - (spx * spx + spy * spy + spz * spz))
                    sm = math.sqrt(sm2)
                    if sm < 0.05:
                        continue
                    for gpt, geta, gphi, gm in gamstars:
                        dr_g = delta_r(seta, sphi, geta, gphi)
                        dpt_rel = abs(spt - gpt) / max(gpt, 1.0)
                        if dr_g < 0.15 and dpt_rel < 0.25:
                            score = dr_g + dpt_rel
                            if score < best_diff:
                                best_diff = score
                                e1, e2 = (teles[a], teles[b]) if teles[a]["pt"] >= teles[b]["pt"] else (teles[b], teles[a])
                                matched_pair = (e1, e2, spt, seta, sphi, sm)
        if matched_pair is None:
            continue
        cutflow["has_truth_gamstar_ee_pair"] += 1

        e1, e2, pt_ee, eta_ee, phi_ee, m_ee = matched_pair
        if not (in_atlas_em_acc(e1["eta"]) and in_atlas_em_acc(e2["eta"])):
            continue
        if e1["pt"] < 10.0 or e2["pt"] < 5.0 or pt_ee < 20.0:
            continue
        cutflow["truth_in_acceptance_pt_cuts"] += 1

        dr_ee = delta_r(e1["eta"], e1["phi"], e2["eta"], e2["phi"])
        z_share = min(e1["e"], e2["e"]) / max(e1["e"] + e2["e"], 1e-6)

        # 3. Match AnalysisElectrons
        ae_pt = tree.__getattr__("AnalysisElectronsAuxDyn.pt")
        ae_eta = tree.__getattr__("AnalysisElectronsAuxDyn.eta")
        ae_phi = tree.__getattr__("AnalysisElectronsAuxDyn.phi")
        ae_f1 = tree.__getattr__("AnalysisElectronsAuxDyn.f1")
        ae_l = tree.__getattr__("AnalysisElectronsAuxDyn.DFCommonElectronsLHLoose")
        ae_m = tree.__getattr__("AnalysisElectronsAuxDyn.DFCommonElectronsLHMedium")
        ae_t = tree.__getattr__("AnalysisElectronsAuxDyn.DFCommonElectronsLHTight")

        matched_eles = []
        for idx in range(len(ae_pt)):
            eta = float(ae_eta[idx])
            phi = float(ae_phi[idx])
            pt = float(ae_pt[idx]) / 1000.0
            if pt < 4.5 or not in_atlas_em_acc(eta):
                continue
            d1 = delta_r(eta, phi, e1["eta"], e1["phi"])
            d2 = delta_r(eta, phi, e2["eta"], e2["phi"])
            if min(d1, d2) < 0.15:
                matched_eles.append(
                    {
                        "pt": pt,
                        "eta": eta,
                        "phi": phi,
                        "f1": float(ae_f1[idx]),
                        "loose": byte_to_int(ae_l[idx]) > 0,
                        "medium": byte_to_int(ae_m[idx]) > 0,
                        "tight": byte_to_int(ae_t[idx]) > 0,
                        "d1": d1,
                        "d2": d2,
                    }
                )
        matched_eles.sort(key=lambda x: -x["pt"])

        # Check resolved 2-electron (two distinct AnalysisElectrons)
        is_resolved_2e = len(matched_eles) >= 2
        res_loose = is_resolved_2e and matched_eles[0]["loose"] and matched_eles[1]["loose"]
        res_medium = is_resolved_2e and matched_eles[0]["medium"] and matched_eles[1]["medium"]
        res_tight = is_resolved_2e and matched_eles[0]["tight"] and matched_eles[1]["tight"]

        if is_resolved_2e:
            cutflow["resolved_2e_reco"] += 1
        if res_loose:
            cutflow["resolved_2e_lhloose"] += 1
        if res_medium:
            cutflow["resolved_2e_lhmedium"] += 1
        if res_tight:
            cutflow["resolved_2e_lhtight"] += 1

        # Match nearest egammaCluster and nearby tracks
        cl_e = tree.__getattr__("egammaClustersAuxDyn.calE")
        cl_eta = tree.__getattr__("egammaClustersAuxDyn.calEta")
        cl_phi = tree.__getattr__("egammaClustersAuxDyn.calPhi")
        cl_eta2 = tree.__getattr__("egammaClustersAuxDyn.ETA2CALOFRAME")
        cl_phi2 = tree.__getattr__("egammaClustersAuxDyn.PHI2CALOFRAME")

        best_cl = None
        best_cl_dr = 0.2
        for cidx in range(len(cl_e)):
            ceta = float(cl_eta[cidx])
            cphi = float(cl_phi[cidx])
            cdr = delta_r(ceta, cphi, eta_ee, phi_ee)
            if cdr < best_cl_dr:
                best_cl_dr = cdr
                ce_gev = float(cl_e[cidx]) / 1000.0
                cet_gev = ce_gev / math.cosh(ceta)
                best_cl = {
                    "e": ce_gev,
                    "et": cet_gev,
                    "eta": ceta,
                    "phi": cphi,
                    "eta2": float(cl_eta2[cidx]),
                    "phi2": float(cl_phi2[cidx]),
                }

        gsf_trks = extract_tracks(tree, "GSFTrackParticles")
        id_trks = extract_tracks(tree, "InDetTrackParticles")

        # Determine exclusive merged topology when NOT resolved 2-electron
        is_merged_1e = len(matched_eles) == 1 and matched_eles[0]["pt"] > 20.0
        is_merged_2trk = False
        is_merged_1trk = False
        is_merged_cl_2trk = False
        is_photon_only = False
        pointing = None

        if not is_resolved_2e:
            if is_merged_1e:
                cutflow["merged_1e_any"] += 1
                ele0 = matched_eles[0]
                near_trks = select_tracks_near_cluster(gsf_trks, id_trks, ele0["eta"], ele0["phi"], dr_max=0.4)
                cl_e_val = best_cl["e"] if best_cl is not None else ele0["pt"] * math.cosh(ele0["eta"])
                cl_eta_val = best_cl["eta2"] if best_cl is not None else ele0["eta"]
                cl_phi_val = best_cl["phi2"] if best_cl is not None else ele0["phi"]
                pointing = compute_pointing_features(cl_e_val, cl_eta_val, cl_phi_val, ele0["f1"], near_trks)
                if pointing["has_os_pair"]:
                    is_merged_2trk = True
                    cutflow["merged_1e_two_track_os"] += 1
                elif pointing["n_tracks"] >= 1:
                    is_merged_1trk = True
                    cutflow["merged_1e_single_track"] += 1
            else:
                # Check if cluster + 2 tracks exists even without AnalysisElectron (e.g., reconstructed as photon)
                if best_cl is not None and best_cl["et"] > 20.0:
                    near_trks = select_tracks_near_cluster(gsf_trks, id_trks, best_cl["eta"], best_cl["phi"], dr_max=0.4)
                    pointing = compute_pointing_features(best_cl["e"], best_cl["eta2"], best_cl["phi2"], -1.0, near_trks)
                    if pointing["has_os_pair"]:
                        is_merged_cl_2trk = True
                        cutflow["merged_cluster_no_ele_two_track"] += 1

                # Check AnalysisPhotons (strictly exclusive of merged_cluster_no_ele_two_track so categories partition truth)
                ph_pt = tree.__getattr__("AnalysisPhotonsAuxDyn.pt")
                ph_eta = tree.__getattr__("AnalysisPhotonsAuxDyn.eta")
                ph_phi = tree.__getattr__("AnalysisPhotonsAuxDyn.phi")
                has_ph = any(
                    float(ph_pt[k]) > 20000.0 and delta_r(float(ph_eta[k]), float(ph_phi[k]), eta_ee, phi_ee) < 0.15
                    for k in range(len(ph_pt))
                )
                if not is_merged_cl_2trk:
                    if has_ph:
                        is_photon_only = True
                        cutflow["photon_only_no_ele"] += 1
                    else:
                        cutflow["lost_no_em_object"] += 1

        row = {
            "event_idx": i,
            "dr_ee": dr_ee,
            "pt_ee": pt_ee,
            "m_ee": m_ee,
            "z_share": z_share,
            "e1_pt": e1["pt"],
            "e2_pt": e2["pt"],
            "is_resolved_2e": int(is_resolved_2e),
            "res_loose": int(res_loose),
            "res_medium": int(res_medium),
            "res_tight": int(res_tight),
            "is_merged_1e": int(is_merged_1e),
            "is_merged_2trk": int(is_merged_2trk),
            "is_merged_1trk": int(is_merged_1trk),
            "is_merged_cl_2trk": int(is_merged_cl_2trk),
            "is_photon_only": int(is_photon_only),
        }
        if pointing is not None:
            row.update(pointing)
        else:
            row.update(
                {
                    "has_os_pair": 0,
                    "n_tracks": 0,
                    "e_over_p1": -1.0,
                    "e_over_p12": -1.0,
                    "deta_cl_t1": 9.9,
                    "dphi_cl_t1": 9.9,
                    "deta_cl_pair": 9.9,
                    "dphi_cl_pair": 9.9,
                    "dz0_pair": 99.0,
                    "dr_t12": -1.0,
                    "f1": -1.0,
                }
            )
        records.append(row)

    tf.Close()
    print(f"[SIG] Processed {n_tot} events in {time.time()-t0:.1f}s -> {len(records)} truth ee pairs in acceptance.")
    return records, cutflow


def run_background(max_events: int) -> Tuple[List[Dict[str, float]], Dict[str, int]]:
    """Extract prompt single electrons from ATLAS W->ev DAOD_PHYSLITE."""
    t0 = time.time()
    tf = ROOT.TFile.Open(BKG_URI)
    tree = tf.Get("CollectionTree")
    setup_branches(tree, is_sig=False)
    n_tot = min(max_events, int(tree.GetEntries()))

    records: List[Dict[str, float]] = []
    stats = {
        "events_processed": n_tot,
        "truth_w_ele_in_acc": 0,
        "reco_ele_pt20": 0,
        "has_fake_os_pair": 0,
        "single_track_only": 0,
    }

    for i in range(n_tot):
        tree.GetEntry(i)
        epx = tree.__getattr__("TruthElectronsAuxDyn.px")
        epy = tree.__getattr__("TruthElectronsAuxDyn.py")
        epz = tree.__getattr__("TruthElectronsAuxDyn.pz")
        eorig = tree.__getattr__("TruthElectronsAuxDyn.classifierParticleOrigin")
        etyp = tree.__getattr__("TruthElectronsAuxDyn.classifierParticleType")

        w_ele = None
        for k in range(len(epx)):
            if int(eorig[k]) == 12 and int(etyp[k]) == 2:
                pt, eta, phi = p4_to_pt_eta_phi(float(epx[k]), float(epy[k]), float(epz[k]))
                pt_gev = pt / 1000.0
                if pt_gev > 20.0 and in_atlas_em_acc(eta):
                    w_ele = (pt_gev, eta, phi)
                    break
        if w_ele is None:
            continue
        stats["truth_w_ele_in_acc"] += 1

        ae_pt = tree.__getattr__("AnalysisElectronsAuxDyn.pt")
        ae_eta = tree.__getattr__("AnalysisElectronsAuxDyn.eta")
        ae_phi = tree.__getattr__("AnalysisElectronsAuxDyn.phi")
        ae_f1 = tree.__getattr__("AnalysisElectronsAuxDyn.f1")
        ae_m = tree.__getattr__("AnalysisElectronsAuxDyn.DFCommonElectronsLHMedium")

        best_ele = None
        best_dr = 0.1
        for idx in range(len(ae_pt)):
            pt = float(ae_pt[idx]) / 1000.0
            eta = float(ae_eta[idx])
            phi = float(ae_phi[idx])
            if pt < 20.0 or not in_atlas_em_acc(eta):
                continue
            dr = delta_r(eta, phi, w_ele[1], w_ele[2])
            if dr < best_dr:
                best_dr = dr
                best_ele = {
                    "pt": pt,
                    "eta": eta,
                    "phi": phi,
                    "f1": float(ae_f1[idx]),
                    "medium": byte_to_int(ae_m[idx]) > 0,
                }
        if best_ele is None:
            continue
        stats["reco_ele_pt20"] += 1

        cl_e = tree.__getattr__("egammaClustersAuxDyn.calE")
        cl_eta = tree.__getattr__("egammaClustersAuxDyn.calEta")
        cl_phi = tree.__getattr__("egammaClustersAuxDyn.calPhi")
        cl_eta2 = tree.__getattr__("egammaClustersAuxDyn.ETA2CALOFRAME")
        cl_phi2 = tree.__getattr__("egammaClustersAuxDyn.PHI2CALOFRAME")
        best_cl = None
        best_cl_dr = 0.15
        for cidx in range(len(cl_e)):
            cdr = delta_r(float(cl_eta[cidx]), float(cl_phi[cidx]), best_ele["eta"], best_ele["phi"])
            if cdr < best_cl_dr:
                best_cl_dr = cdr
                best_cl = (float(cl_e[cidx]) / 1000.0, float(cl_eta2[cidx]), float(cl_phi2[cidx]))

        gsf_trks = extract_tracks(tree, "GSFTrackParticles")
        id_trks = extract_tracks(tree, "InDetTrackParticles")
        near_trks = select_tracks_near_cluster(gsf_trks, id_trks, best_ele["eta"], best_ele["phi"], dr_max=0.4)
        cl_e_val = best_cl[0] if best_cl else best_ele["pt"] * math.cosh(best_ele["eta"])
        cl_eta_val = best_cl[1] if best_cl else best_ele["eta"]
        cl_phi_val = best_cl[2] if best_cl else best_ele["phi"]
        pointing = compute_pointing_features(cl_e_val, cl_eta_val, cl_phi_val, best_ele["f1"], near_trks)

        if pointing["has_os_pair"]:
            stats["has_fake_os_pair"] += 1
        elif pointing["n_tracks"] >= 1:
            stats["single_track_only"] += 1

        row = {"event_idx": i, "pt": best_ele["pt"], "eta": best_ele["eta"], "lh_medium": int(best_ele["medium"])}
        row.update(pointing)
        records.append(row)

    tf.Close()
    print(f"[BKG] Processed {n_tot} W->ev events in {time.time()-t0:.1f}s -> {len(records)} prompt single-e candidates.")
    return records, stats


def bin_efficiencies(
    records: List[Dict[str, float]],
    var_name: str,
    edges: List[float],
    out_csv: pathlib.Path,
) -> List[Dict[str, float]]:
    arr = np.asarray([r[var_name] for r in records], dtype=np.float64)
    rows = []
    keys = [
        "is_resolved_2e",
        "res_loose",
        "res_medium",
        "res_tight",
        "is_merged_2trk",
        "is_merged_1trk",
        "is_merged_cl_2trk",
        "is_photon_only",
    ]
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (arr >= lo) & (arr < hi)
        idxs = np.nonzero(mask)[0]
        n = int(len(idxs))
        row: Dict[str, float] = {
            "bin_lo": lo,
            "bin_hi": hi,
            "bin_center": 0.5 * (lo + hi),
            "n_truth": n,
        }
        # Individual categories
        for k in keys:
            cnt = sum(int(records[j][k]) for j in idxs)
            eff, elo, ehi = clopper_pearson(cnt, n)
            row[f"n_{k}"] = cnt
            row[f"eff_{k}"] = eff
            row[f"elo_{k}"] = elo
            row[f"ehi_{k}"] = ehi
        # Cumulative combinations (exclusive union!)
        cnt_res_plus_2trk = sum(
            int(records[j]["is_resolved_2e"] or records[j]["is_merged_2trk"] or records[j]["is_merged_cl_2trk"])
            for j in idxs
        )
        cnt_res_plus_2trk_1trk = sum(
            int(
                records[j]["is_resolved_2e"]
                or records[j]["is_merged_2trk"]
                or records[j]["is_merged_cl_2trk"]
                or records[j]["is_merged_1trk"]
            )
            for j in idxs
        )
        for name, cnt in [
            ("total_res_plus_2trk", cnt_res_plus_2trk),
            ("total_res_plus_2trk_1trk", cnt_res_plus_2trk_1trk),
        ]:
            eff, elo, ehi = clopper_pearson(cnt, n)
            row[f"n_{name}"] = cnt
            row[f"eff_{name}"] = eff
            row[f"elo_{name}"] = elo
            row[f"ehi_{name}"] = ehi
        rows.append(row)

    with out_csv.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def run_pointing_roc_study(
    sig_records: List[Dict[str, float]],
    bkg_records: List[Dict[str, float]],
    results_dir: pathlib.Path,
) -> Dict[str, object]:
    """Evaluate PHYSLITE-available pointing/E-over-p separation (strict 50/50 split)."""
    # Pool merged 1-electron candidates (signal: is_merged_1e==1; bkg: all prompt W->ev reco ele)
    sig_1e = [r for r in sig_records if r["is_merged_1e"] == 1 and r["n_tracks"] >= 1]
    bkg_1e = [r for r in bkg_records if r["n_tracks"] >= 1]

    feat_cols = [
        "has_os_pair",
        "e_over_p1",
        "e_over_p12",
        "deta_cl_t1",
        "dphi_cl_t1",
        "deta_cl_pair",
        "dphi_cl_pair",
        "dz0_pair",
        "f1",
    ]

    def to_xy(recs, label):
        X = np.asarray([[abs(r[c]) if "deta" in c or "dphi" in c else r[c] for c in feat_cols] for r in recs], dtype=np.float64)
        y = np.full(len(recs), label, dtype=np.int32)
        return X, y

    Xs, ys = to_xy(sig_1e, 1)
    Xb, yb = to_xy(bkg_1e, 0)

    rng = np.random.default_rng(SEED)
    idx_s = rng.permutation(len(Xs))
    idx_b = rng.permutation(len(Xb))
    ms = len(idx_s) // 2
    mb = len(idx_b) // 2

    X_train = np.vstack([Xs[idx_s[:ms]], Xb[idx_b[:mb]]])
    y_train = np.concatenate([ys[idx_s[:ms]], yb[idx_b[:mb]]])
    X_test = np.vstack([Xs[idx_s[ms:]], Xb[idx_b[mb:]]])
    y_test = np.concatenate([ys[idx_s[ms:]], yb[idx_b[mb:]]])

    # Balance class weights in training
    w_train = np.where(y_train == 1, len(y_train) / (2.0 * np.sum(y_train == 1)), len(y_train) / (2.0 * np.sum(y_train == 0)))

    clf_all = GradientBoostingClassifier(
        n_estimators=120, max_depth=3, learning_rate=0.06, subsample=0.7, random_state=SEED
    )
    clf_all.fit(X_train, y_train, sample_weight=w_train)
    p_all_test = clf_all.predict_proba(X_test)[:, 1]

    # Single-track-only subset (ablation: candidates with has_os_pair == 0)
    # Single-variable E/p_1 score on test set
    ep1_test = X_test[:, feat_cols.index("e_over_p1")]

    # Pointing-only without has_os_pair (to isolate kinematic+pointing vs track-multiplicity)
    no_trk_cols = [i for i, c in enumerate(feat_cols) if c not in ("has_os_pair", "dz0_pair", "e_over_p12", "deta_cl_pair", "dphi_cl_pair")]
    clf_1trk = GradientBoostingClassifier(
        n_estimators=120, max_depth=3, learning_rate=0.06, subsample=0.7, random_state=SEED
    )
    clf_1trk.fit(X_train[:, no_trk_cols], y_train, sample_weight=w_train)
    p_1trk_test = clf_1trk.predict_proba(X_test[:, no_trk_cols])[:, 1]

    roc_out = {}
    roc_csv_rows = []
    for name, scores in [
        ("PHYSLITE_Pointing_2trk_and_1trk_GBDT", p_all_test),
        ("PHYSLITE_SingleTrack_Pointing_GBDT", p_1trk_test),
        ("SingleVar_E_over_p1", ep1_test),
    ]:
        fpr, tpr, thr = roc_curve(y_test, scores)
        auc = float(roc_auc_score(y_test, scores))
        tpr_at_fpr10 = float(np.interp(0.10, fpr, tpr))
        tpr_at_fpr05 = float(np.interp(0.05, fpr, tpr))
        roc_out[name] = {
            "auc": auc,
            "tpr_at_fpr10": tpr_at_fpr10,
            "tpr_at_fpr05": tpr_at_fpr05,
        }
        # Downsample ROC curve to ~200 points for clean CSV
        step = max(1, len(fpr) // 200)
        for fval, tval, thval in zip(fpr[::step], tpr[::step], thr[::step]):
            roc_csv_rows.append({"model": name, "fpr": float(fval), "tpr": float(tval), "threshold": float(thval)})

    # Also compute exact discrete operating point for simple cut: has_os_pair==1 (2-track preselection)
    os_test = X_test[:, 0] > 0.5
    sig_os = int(np.sum(os_test & (y_test == 1)))
    sig_n = int(np.sum(y_test == 1))
    bkg_os = int(np.sum(os_test & (y_test == 0)))
    bkg_n = int(np.sum(y_test == 0))
    # Legacy E/p > 1.5 discrete cut
    ep15_test = ep1_test > 1.5
    sig_ep15 = int(np.sum(ep15_test & (y_test == 1)))
    bkg_ep15 = int(np.sum(ep15_test & (y_test == 0)))

    roc_out["discrete_operating_points"] = {
        "n_test_sig_merged1e": sig_n,
        "n_test_bkg_Wenu": bkg_n,
        "ATLAS_like_2trk_OS_preselection": {
            "tpr": sig_os / max(sig_n, 1),
            "fpr": bkg_os / max(bkg_n, 1),
            "sig_pass": sig_os,
            "bkg_pass": bkg_os,
        },
        "Legacy_EoverP_gt_1p5_cut": {
            "tpr": sig_ep15 / max(sig_n, 1),
            "fpr": bkg_ep15 / max(bkg_n, 1),
            "sig_pass": sig_ep15,
            "bkg_pass": bkg_ep15,
        },
    }
    roc_out["feature_importances_full"] = {
        c: float(v) for c, v in zip(feat_cols, clf_all.feature_importances_)
    }

    with (results_dir / "atlas_roc_points.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "fpr", "tpr", "threshold"])
        w.writeheader()
        w.writerows(roc_csv_rows)

    return roc_out


def main() -> int:
    results_dir = pathlib.Path("results")
    results_dir.mkdir(parents=True, exist_ok=True)

    sig_records, sig_cutflow = run_signal(MAX_SIG_EVENTS)
    bkg_records, bkg_stats = run_background(MAX_BKG_EVENTS)

    # Save binned efficiencies
    dr_edges = [0.002, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.06, 0.08, 0.10, 0.15, 0.20, 0.30, 0.50]
    pt_edges = [20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 85.0, 100.0, 150.0, 250.0]
    m_edges = [0.01, 0.2, 0.5, 1.0, 2.0, 4.0, 7.0, 12.0, 20.0, 35.0]
    z_edges = [0.0, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50]

    bin_efficiencies(sig_records, "dr_ee", dr_edges, results_dir / "atlas_eff_vs_dr.csv")
    bin_efficiencies(sig_records, "pt_ee", pt_edges, results_dir / "atlas_eff_vs_pt.csv")
    bin_efficiencies(sig_records, "m_ee", m_edges, results_dir / "atlas_eff_vs_mass.csv")
    bin_efficiencies(sig_records, "z_share", z_edges, results_dir / "atlas_eff_vs_z.csv")

    # Save cutflow CSV
    with (results_dir / "atlas_cutflow.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sample", "stage", "count", "fraction_of_truth_acc"])
        denom = max(1, sig_cutflow["truth_in_acceptance_pt_cuts"])
        for k, v in sig_cutflow.items():
            w.writerow(["ggH125_gamstargam", k, v, v / denom if k != "events_processed" else ""])
        bdenom = max(1, bkg_stats["truth_w_ele_in_acc"])
        for k, v in bkg_stats.items():
            w.writerow(["Wenu_bkg", k, v, v / bdenom if k != "events_processed" else ""])

    roc_summary = run_pointing_roc_study(sig_records, bkg_records, results_dir)

    summary = {
        "sig_uri": SIG_URI,
        "bkg_uri": BKG_URI,
        "sig_cutflow": sig_cutflow,
        "bkg_stats": bkg_stats,
        "roc_summary": roc_summary,
    }
    (results_dir / "atlas_summary.json").write_text(json.dumps(summary, indent=2))

    print("\n=== ATLAS DAOD_PHYSLITE Summary ===")
    print("Signal cutflow:", json.dumps(sig_cutflow, indent=2))
    print("Background stats:", json.dumps(bkg_stats, indent=2))
    print("ROC summary (held-out 50% test set):", json.dumps(roc_summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
