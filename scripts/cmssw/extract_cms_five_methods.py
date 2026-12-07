#!/usr/bin/env python
"""Extract unified 5-method features & official CMS MergedLeptonID decisions from CMS MiniAODSIM.

Compatible with both Python 2.7 (CMSSW_10_6_X default FWLite) and Python 3.

Modes:
  --mode signal:
      Finds every prompt hard-process e+e- pair from Y(36) or Z(23) in prunedGenParticles
      and evaluates ALL 5 methods on the identical truth-pair denominator:
        * M0: CMS standard resolved 2e (Reco, CutBased Medium, HEEPV70)
        * M1: Legacy CMS 2015 (1507.03031) native preselection + real CMS shower shapes
        * M2a/M2b: EXACT official SanghyunKo/ZprimeTo4l Two-track (HasTrk) & Single-track (NoneEt2)
        * M3/M5: ATLAS 2021 / ATLAS 2026 ported preselection + pointing + real CMS shower shapes
        * M4: ATLAS 2023 Appendix A.1 ported AK4 small-R jet preselection + jet features

  --mode bkg --species <single_electron|qcd_jet|prompt_photon>:
      Extracts clean background candidates per species with the exact same 5-method flags & features.
"""

from __future__ import division, print_function

import argparse
import csv
import json
import math
import os
import sys

import ROOT
from DataFormats.FWLite import Events, Handle

ROOT.gROOT.SetBatch(True)

WP_HASTRK_20UL16 = 0.606
WP_NONEET2_20UL16 = 0.667


def delta_phi(a, b):
    d = a - b
    while d > math.pi:
        d -= 2.0 * math.pi
    while d <= -math.pi:
        d += 2.0 * math.pi
    return d


def delta_r(eta1, phi1, eta2, phi2):
    return math.hypot(eta1 - eta2, delta_phi(phi1, phi2))


def inv_mass_p4(p1, p2):
    e = p1[3] + p2[3]
    px = p1[0] + p2[0]
    py = p1[1] + p2[1]
    pz = p1[2] + p2[2]
    m2 = max(0.0, e * e - (px * px + py * py + pz * pz))
    return math.sqrt(m2)


def vec_to_pt_eta_phi(px, py, pz):
    pt = math.hypot(px, py)
    p = math.sqrt(px * px + py * py + pz * pz)
    if pt < 1e-9 or p <= abs(pz):
        return 0.0, 0.0, 0.0
    eta = 0.5 * math.log((p + pz) / max(1e-12, p - pz))
    phi = math.atan2(py, px)
    return pt, eta, phi


def track_hit_info(trk):
    """Safely extract valid hits, pixel hits, and missing inner pixel hits on reco::Track / GsfTrack."""
    try:
        hp = trk.hitPattern()
        n_valid = int(hp.numberOfValidHits())
        n_pix = int(hp.numberOfValidPixelHits())
        n_miss_in = int(hp.numberOfAllHits(ROOT.reco.HitPattern.MISSING_INNER_HITS))
        return n_valid, n_pix, n_miss_in
    except Exception:
        try:
            hp = trk.hitPattern()
            n_valid = int(hp.numberOfValidHits())
            n_pix = int(hp.numberOfValidPixelHits())
            return n_valid, n_pix, 0
        except Exception:
            return 0, 0, 9


def extract_gsf_tracks(gsf_prod, pv_pos):
    out = []
    if not gsf_prod:
        return out
    for i in range(gsf_prod.size()):
        t = gsf_prod[i]
        pt = float(t.pt())
        if pt < 0.5:
            continue
        p = float(t.p())
        eta = float(t.eta())
        phi = float(t.phi())
        n_valid, n_pix, n_miss_in = track_hit_info(t)
        dxy = float(t.dxy(pv_pos)) if pv_pos else float(t.dxy())
        dz = float(t.dz(pv_pos)) if pv_pos else float(t.dz())
        dxy_err = max(float(t.dxyError()), 1e-6)
        out.append(
            {
                "pt": pt,
                "p": p,
                "eta": eta,
                "phi": phi,
                "theta": float(t.theta()),
                "charge": int(t.charge()),
                "dxy_cm": dxy,
                "dz_cm": dz,
                "d0_sig": abs(dxy) / dxy_err,
                "dz_sin_mm": abs(dz * 10.0 * math.sin(float(t.theta()))),
                "n_valid": n_valid,
                "n_pix": n_pix,
                "n_miss_in": n_miss_in,
                "px": float(t.px()),
                "py": float(t.py()),
                "pz": float(t.pz()),
                "src": "GSF",
            }
        )
    return out


def extract_pf_tracks(pf_prod, lost_prod, pv_pos, gsf_tracks):
    """Extract charged KF tracks from packedPFCandidates + lostTracks, deduplicated vs GSF."""
    out = []
    for prod in (pf_prod, lost_prod):
        if not prod:
            continue
        for i in range(prod.size()):
            c = prod[i]
            if int(c.charge()) == 0:
                continue
            pt = float(c.pt())
            if pt < 0.5:
                continue
            eta = float(c.eta())
            phi = float(c.phi())
            if abs(eta) > 2.5:
                continue
            if any(delta_r(eta, phi, g["eta"], g["phi"]) < 0.015 for g in gsf_tracks):
                continue
            dxy = float(c.dxy())
            dz = float(c.dz())
            n_pix = int(c.numberOfPixelHits()) if hasattr(c, "numberOfPixelHits") else 1
            n_valid = int(c.numberOfHits()) if hasattr(c, "numberOfHits") else 8
            try:
                dxy_err = max(float(c.dxyError()), 1e-5) if c.hasTrackDetails() else 0.01
            except Exception:
                dxy_err = 0.01
            th = float(c.theta())
            out.append(
                {
                    "pt": pt,
                    "p": float(c.p()),
                    "eta": eta,
                    "phi": phi,
                    "theta": th,
                    "charge": int(c.charge()),
                    "dxy_cm": dxy,
                    "dz_cm": dz,
                    "d0_sig": abs(dxy) / dxy_err,
                    "dz_sin_mm": abs(dz * 10.0 * math.sin(th)),
                    "n_valid": n_valid,
                    "n_pix": n_pix,
                    "n_miss_in": 0 if n_pix >= 1 else 2,
                    "px": float(c.px()),
                    "py": float(c.py()),
                    "pz": float(c.pz()),
                    "src": "KF",
                }
            )
    return out


def pick_best_os_pair(tracks):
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


def find_truth_pairs(gen_prod):
    """Find prompt hard-process e+e- pairs from Y(36) or Z(23) (or general prompt OS pair)."""
    if not gen_prod:
        return []
    prompt_eles = []
    for i in range(gen_prod.size()):
        gp = gen_prod[i]
        if abs(int(gp.pdgId())) != 11 or int(gp.status()) != 1:
            continue
        try:
            if not gp.fromHardProcessFinalState():
                continue
        except Exception:
            if not gp.isPromptFinalState():
                continue
        # Walk up ancestors to identify resonance mother (36 or 23)
        mom_pdg = 0
        mom_key = 0
        cur = gp
        for _ in range(10):
            if cur.numberOfMothers() == 0:
                break
            m = cur.mother(0)
            mp = abs(int(m.pdgId()))
            if mp in (36, 23, 25, 35, 32):
                mom_pdg = mp
                # Use (pdgId, rounded pt, rounded eta) as stable mother group key
                mom_key = (mp, round(float(m.pt()), 3), round(float(m.eta()), 4))
                break
            cur = m
        prompt_eles.append(
            {
                "pdgId": int(gp.pdgId()),
                "pt": float(gp.pt()),
                "eta": float(gp.eta()),
                "phi": float(gp.phi()),
                "px": float(gp.px()),
                "py": float(gp.py()),
                "pz": float(gp.pz()),
                "e": float(gp.energy()),
                "mom_pdg": mom_pdg,
                "mom_key": mom_key,
            }
        )

    # Group by mother_key when available; fallback to nearest opposite-sign pairs
    groups = {}
    ungrouped = []
    for e in prompt_eles:
        if e["mom_key"]:
            groups.setdefault(e["mom_key"], []).append(e)
        else:
            ungrouped.append(e)

    pairs = []
    for _, grp in groups.items():
        ep = [x for x in grp if x["pdgId"] == -11]
        em = [x for x in grp if x["pdgId"] == 11]
        if ep and em:
            ep.sort(key=lambda x: -x["pt"])
            em.sort(key=lambda x: -x["pt"])
            for k in range(min(len(ep), len(em))):
                pairs.append((ep[k], em[k], ep[k]["mom_pdg"]))

    if not pairs and len(ungrouped) >= 2:
        ep = sorted([x for x in ungrouped if x["pdgId"] == -11], key=lambda x: -x["pt"])
        em = sorted([x for x in ungrouped if x["pdgId"] == 11], key=lambda x: -x["pt"])
        for k in range(min(len(ep), len(em))):
            pairs.append((ep[k], em[k], 0))

    return pairs


def evaluate_all_methods_cms(
    ref_eta,
    ref_phi,
    eles,
    mva_vals,
    mva_cats,
    vm_dict,
    gsf_tracks,
    kf_tracks,
    convs,
    jets,
    rho,
):
    """Evaluate exact CMS 2026 (M2a/M2b) + native M1 + ported M3/M4/M5 around (ref_eta, ref_phi)."""
    # Find nearest pat::Electron within dR < 0.15
    near_eles = []
    for idx in range(eles.size()):
        el = eles[idx]
        d = delta_r(float(el.eta()), float(el.phi()), ref_eta, ref_phi)
        if d < 0.15:
            near_eles.append((d, idx, el))
    near_eles.sort(key=lambda x: -float(x[2].et()))

    rec = {
        "has_reco_ele": 1 if near_eles else 0,
        "ele_et": 0.0,
        "ele_etaSC": 9.9,
        "ele_eta": 9.9,
        "ele_phi": 9.9,
        "rho": rho,
        # Exact official CMS 2026 (ZprimeTo4l) outputs
        "cms2026_category": -1,
        "cms2026_mvaScore": float("nan"),
        "cms2026_passMergedVID": 0,
        "cms2026_passHasTrk": 0,
        "cms2026_passNoneEt2": 0,
        "cms2026_passModHEEP": 0,
        "cms2026_passHEEP": 0,
        "cms2026_passCutBasedMed": 0,
        "cms2026_dPtOverPt": 999.0,
        "alphaCalo": float("nan"),
        "union5x5covIeIe": float("nan"),
        "union5x5dEtaIn": float("nan"),
        "union5x5dPhiIn": float("nan"),
        "alphaTrack": float("nan"),
        "normalizedDParaIn": float("nan"),
        "union5x5Energy": float("nan"),
        "full5x5_sigIeIe": float("nan"),
        "full5x5_E1x5oE5x5": float("nan"),
        "r9": float("nan"),
        "hOverE": float("nan"),
        "dEtaInSeed": float("nan"),
        "dPhiIn": float("nan"),
        "EOverP": float("nan"),
        # M1 (Legacy CMS 2015)
        "m1_presel": 0,
        "m1_presel_nomass": 0,
        "m1_m_trk12": -1.0,
        "m1_e_over_p12": -1.0,
        # M3 (ATLAS 2021 ported on CMS)
        "m3_presel": 0,
        "m3_e_over_p12": -1.0,
        "m3_deta_pair": 9.9,
        "m3_dphi_pair": 9.9,
        "m3_dz_pair_mm": 99.0,
        # M5 (ATLAS 2026 ported on CMS)
        "m5_presel": 0,
        "m5_e_over_p12": -1.0,
        "m5_deta_lead": 9.9,
        "m5_deta_pair": 9.9,
        "m5_dphi_pair": 9.9,
        "m5_dz_pair_mm": 99.0,
        # M4 (ATLAS 2023 App A.1 ported on CMS AK4 jets)
        "m4_has_jet": 0,
        "m4_presel_full": 0,
        "m4_presel_no_zwindow": 0,
        "m4_jet_pt": 0.0,
        "m4_jet_eta": 9.9,
        "m4_jet_m": 0.0,
        "m4_jet_emfrac": 0.0,
        "m4_jet_ntrk": 0,
        "m4_n_gsf_50": 0,
        "m4_sum_q_gsf_50": 0,
        "m4_n_ele_25": 0,
        "m4_m_cls": 0.0,
    }

    sc_e = 0.0
    sc_pt = 0.0
    sc_eta = 9.9
    sc_phi = 9.9

    if near_eles:
        _, idx, el = near_eles[0]
        sc = el.superCluster()
        sc_e = float(sc.energy())
        sc_eta = float(sc.eta())
        sc_phi = float(sc.phi())
        sc_pt = sc_e / math.cosh(sc_eta) if abs(sc_eta) < 6.0 else 0.0

        rec["ele_et"] = float(el.et())
        rec["ele_etaSC"] = sc_eta
        rec["ele_eta"] = float(el.eta())
        rec["ele_phi"] = float(el.phi())

        score = float(mva_vals.get(idx)) if mva_vals else float("nan")
        cat = int(mva_cats.get(idx)) if mva_cats else -1
        gsf = el.gsfTrack()
        dpt_over_pt = float(gsf.ptError() / gsf.pt()) if (gsf.isNonnull() and gsf.pt() > 0) else 999.0

        pass_heep = int(bool(el.electronID("heepElectronID-HEEPV70"))) if el.isElectronIDAvailable("heepElectronID-HEEPV70") else 0
        pass_mod_heep = int(bool(el.electronID("modifiedHeepElectronID"))) if el.isElectronIDAvailable("modifiedHeepElectronID") else 0
        pass_merged_vid = int(bool(el.electronID("mvaMergedElectron"))) if el.isElectronIDAvailable("mvaMergedElectron") else 0
        pass_cb_med = int(bool(el.electronID("cutBasedElectronID-Fall17-94X-V2-medium"))) if el.isElectronIDAvailable("cutBasedElectronID-Fall17-94X-V2-medium") else 0

        rec["cms2026_category"] = cat
        rec["cms2026_mvaScore"] = score
        rec["cms2026_passMergedVID"] = pass_merged_vid
        rec["cms2026_passHasTrk"] = 1 if (cat == 0 and score > WP_HASTRK_20UL16) else 0
        rec["cms2026_passNoneEt2"] = 1 if (cat == 1 and score > WP_NONEET2_20UL16 and dpt_over_pt < 0.5) else 0
        rec["cms2026_passModHEEP"] = pass_mod_heep
        rec["cms2026_passHEEP"] = pass_heep
        rec["cms2026_passCutBasedMed"] = pass_cb_med
        rec["cms2026_dPtOverPt"] = dpt_over_pt

        for k in ("alphaCalo", "union5x5covIeIe", "union5x5dEtaIn", "union5x5dPhiIn", "alphaTrack", "normalizedDParaIn", "union5x5Energy"):
            if vm_dict.get(k):
                rec[k] = float(vm_dict[k].get(idx))

        e5x5 = float(el.full5x5_e5x5())
        rec["full5x5_sigIeIe"] = float(el.full5x5_sigmaIetaIeta())
        rec["full5x5_E1x5oE5x5"] = float(el.full5x5_e1x5() / e5x5) if e5x5 > 0 else 0.0
        rec["r9"] = float(el.full5x5_r9())
        rec["hOverE"] = float(el.hadronicOverEm())
        rec["dEtaInSeed"] = float(el.deltaEtaSeedClusterTrackAtVtx())
        rec["dPhiIn"] = float(el.deltaPhiSuperClusterTrackAtVtx())
        rec["EOverP"] = float(el.eSuperClusterOverP())

    # M1: Legacy CMS 2015 (arXiv:1507.03031 Sec. 3 & 5) — Native CMS GSF + SC!
    if sc_pt > 30.0 and abs(sc_eta) < 1.44:
        m1_trks = [
            t for t in gsf_tracks
            if delta_r(t["eta"], t["phi"], sc_eta, sc_phi) < 0.4
            and t["n_miss_in"] <= 1
            and abs(t["dxy_cm"]) < 0.02
            and abs(t["dz_cm"]) < 0.1
        ]
        m1_pair = pick_best_os_pair(m1_trks)
        if m1_pair:
            t1, t2 = m1_pair
            if (t1["pt"] + t2["pt"]) > 44.0:
                m_ee = inv_mass_p4((t1["px"], t1["py"], t1["pz"], t1["p"]), (t2["px"], t2["py"], t2["pz"], t2["p"]))
                p12 = math.sqrt((t1["px"] + t2["px"]) ** 2 + (t1["py"] + t2["py"]) ** 2 + (t1["pz"] + t2["pz"]) ** 2)
                rec["m1_presel_nomass"] = 1
                rec["m1_m_trk12"] = m_ee
                rec["m1_e_over_p12"] = min(sc_e / max(p12, 0.1), 20.0)
                if m_ee < 1.5:
                    rec["m1_presel"] = 1

    # M3 (ATLAS 2021 ported) & M5 (ATLAS 2026 ported) on CMS SC + GSF/KF tracks
    if sc_pt > 20.0 and abs(sc_eta) < 2.37 and not (1.37 < abs(sc_eta) < 1.52):
        all_trks = gsf_tracks + kf_tracks
        # M3: pT > 5 GeV, valid >= 7, pix >= 1, |dz*sin(th)| < 0.5 mm, |d0|/sig < 5, conv veto r > 2.0 cm
        trks_m3 = [
            t for t in all_trks
            if t["pt"] > 5.0 and abs(t["eta"]) < 2.5
            and delta_r(t["eta"], t["phi"], sc_eta, sc_phi) < 0.4
            and t["n_valid"] >= 7 and t["n_pix"] >= 1
            and t["dz_sin_mm"] < 0.5 and t["d0_sig"] < 5.0
        ]
        p_m3 = pick_best_os_pair(trks_m3)
        if p_m3:
            t1, t2 = p_m3
            # Conversion veto r > 2.0 cm (20 mm)
            best_t = min(trks_m3, key=lambda t: delta_r(t["eta"], t["phi"], sc_eta, sc_phi))
            conv_veto = False
            if convs:
                for ic in range(convs.size()):
                    try:
                        cv = convs[ic]
                        if not cv.conversionVertex().isValid():
                            continue
                        r_cm = math.hypot(float(cv.conversionVertex().x()), float(cv.conversionVertex().y()))
                        if r_cm > 2.0:
                            pm = cv.pairMomentum()
                            _, c_eta, c_phi = vec_to_pt_eta_phi(float(pm.x()), float(pm.y()), float(pm.z()))
                            c_p = math.sqrt(float(pm.x()) ** 2 + float(pm.y()) ** 2 + float(pm.z()) ** 2)
                            if delta_r(c_eta, c_phi, sc_eta, sc_phi) < 0.1 and abs(sc_e - c_p) < abs(sc_e - best_t["p"]):
                                conv_veto = True
                                break
                    except Exception:
                        continue
            if not conv_veto:
                px, py, pz = t1["px"] + t2["px"], t1["py"] + t2["py"], t1["pz"] + t2["pz"]
                p12 = math.sqrt(px * px + py * py + pz * pz)
                _, eta12, phi12 = vec_to_pt_eta_phi(px, py, pz)
                rec["m3_presel"] = 1
                rec["m3_e_over_p12"] = min(sc_e / max(p12, 0.1), 20.0)
                rec["m3_deta_pair"] = sc_eta - eta12
                rec["m3_dphi_pair"] = delta_phi(sc_phi, phi12)
                rec["m3_dz_pair_mm"] = abs(t1["dz_cm"] - t2["dz_cm"]) * 10.0

        # M5: track pT > 0.5 GeV, max di-track pT OS pair
        trks_m5 = [
            t for t in all_trks
            if t["pt"] > 0.5 and abs(t["eta"]) < 2.5
            and delta_r(t["eta"], t["phi"], sc_eta, sc_phi) < 0.4
            and t["n_valid"] >= 7 and t["n_pix"] >= 1
            and t["dz_sin_mm"] < 0.5 and t["d0_sig"] < 5.0
        ]
        p_m5 = pick_best_os_pair(trks_m5)
        if p_m5:
            t1, t2 = p_m5
            t_lead = t1 if t1["pt"] >= t2["pt"] else t2
            px, py, pz = t1["px"] + t2["px"], t1["py"] + t2["py"], t1["pz"] + t2["pz"]
            p12 = math.sqrt(px * px + py * py + pz * pz)
            _, eta12, phi12 = vec_to_pt_eta_phi(px, py, pz)
            rec["m5_presel"] = 1
            rec["m5_e_over_p12"] = min(sc_e / max(p12, 0.1), 20.0)
            rec["m5_deta_lead"] = sc_eta - t_lead["eta"]
            rec["m5_deta_pair"] = sc_eta - eta12
            rec["m5_dphi_pair"] = delta_phi(sc_phi, phi12)
            rec["m5_dz_pair_mm"] = abs(t1["dz_cm"] - t2["dz_cm"]) * 10.0

    # M4: ATLAS 2023 App. A.1 ported onto CMS AK4 slimmedJets (R = 0.4)
    if jets:
        near_jets = []
        for ij in range(jets.size()):
            jt = jets[ij]
            d = delta_r(float(jt.eta()), float(jt.phi()), ref_eta, ref_phi)
            if d < 0.2 and abs(float(jt.eta())) < 2.47:
                near_jets.append((d, jt))
        near_jets.sort(key=lambda x: x[0])
        if near_jets:
            jt = near_jets[0][1]
            jpt = float(jt.pt())
            jeta = float(jt.eta())
            jphi = float(jt.phi())
            jm = float(jt.mass())
            je = float(jt.energy())
            emfrac = float(jt.chargedEmEnergyFraction() + jt.neutralEmEnergyFraction())
            # Count PF tracks > 0.5 and > 1.0 GeV and compute constituent-pT weighted width
            n_trk500 = 0
            n_pfo1000 = 0
            sum_dr_pt = 0.0
            sum_pt = 0.0
            for ic in range(int(jt.numberOfDaughters())):
                dau = jt.daughter(ic)
                dpt = float(dau.pt())
                ddr = delta_r(float(dau.eta()), float(dau.phi()), jeta, jphi)
                sum_dr_pt += ddr * dpt
                sum_pt += dpt
                if int(dau.charge()) != 0:
                    if dpt > 0.5:
                        n_trk500 += 1
                    if dpt > 1.0:
                        n_pfo1000 += 1
            width = (sum_dr_pt / sum_pt) if sum_pt > 0 else 0.0
            gsf_50 = [t for t in gsf_tracks if t["pt"] > 50.0 and delta_r(t["eta"], t["phi"], jeta, jphi) < 0.4]
            gsf_5 = [t for t in gsf_tracks if t["pt"] > 5.0 and delta_r(t["eta"], t["phi"], jeta, jphi) < 0.4]
            ele_25 = [eles[k] for k in range(eles.size()) if float(eles[k].et()) > 25.0 and delta_r(float(eles[k].eta()), float(eles[k].phi()), jeta, jphi) < 0.4]
            ele_15 = [eles[k] for k in range(eles.size()) if float(eles[k].et()) > 15.0 and delta_r(float(eles[k].eta()), float(eles[k].phi()), jeta, jphi) < 0.4]
            lead_e_j = max(ele_25, key=lambda e: float(e.et())) if ele_25 else (max(ele_15, key=lambda e: float(e.et())) if ele_15 else None)
            z_frac = (float(lead_e_j.superCluster().energy()) / max(je, 1.0)) if lead_e_j else 0.5
            z_clip = max(0.01, min(0.99, z_frac))
            m_cls = 0.5 * width * jpt / math.sqrt(z_clip * (1.0 - z_clip))

            rec["m4_has_jet"] = 1
            rec["m4_jet_pt"] = jpt
            rec["m4_jet_eta"] = jeta
            rec["m4_jet_m"] = jm
            rec["m4_jet_emfrac"] = emfrac
            rec["m4_jet_ntrk"] = n_trk500
            rec["m4_n_gsf_50"] = len(gsf_50)
            rec["m4_sum_q_gsf_50"] = sum(t["charge"] for t in gsf_50)
            rec["m4_n_ele_25"] = len(ele_25)
            rec["m4_m_cls"] = m_cls

            if (
                jpt > 450.0
                and 60.0 < jm < 120.0
                and emfrac > 0.5
                and 1 <= n_trk500 <= 7
                and len(gsf_50) >= 1
                and (n_pfo1000 - len(gsf_50)) < 2
                and len(ele_25) >= 1
                and m_cls > 60.0
            ):
                rec["m4_presel_full"] = 1
            if (
                emfrac > 0.5
                and 1 <= n_trk500 <= 7
                and len(gsf_5) >= 1
                and (n_pfo1000 - len(gsf_5)) < 2
                and len(ele_15) >= 1
            ):
                rec["m4_presel_no_zwindow"] = 1

    return rec


def main():
    parser = argparse.ArgumentParser(description="Extract 5-method CMS comparison table via FWLite")
    parser.add_argument("--input", required=True, help="Compact EDM ROOT from run_cms_merged_id_cfg.py")
    parser.add_argument("--mode", choices=["signal", "bkg"], required=True)
    parser.add_argument("--sample-tag", required=True, help="Sample name (e.g. mX750_mY10, wjets_ht600to800)")
    parser.add_argument("--species", default="signal", help="Background species: single_electron | qcd_jet | prompt_photon")
    parser.add_argument("--pt-min", type=float, default=20.0, help="Min truth/object pT for denominator")
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    events = Events(args.input)

    ele_h = Handle("std::vector<pat::Electron>")
    pho_h = Handle("std::vector<pat::Photon>")
    jet_h = Handle("std::vector<pat::Jet>")
    gen_h = Handle("std::vector<reco::GenParticle>")
    gsf_h = Handle("std::vector<reco::GsfTrack>")
    pf_h = Handle("std::vector<pat::PackedCandidate>")
    lost_h = Handle("std::vector<pat::PackedCandidate>")
    pv_h = Handle("std::vector<reco::Vertex>")
    conv_h = Handle("std::vector<reco::Conversion>")
    rho_h = Handle("double")
    mva_val_h = Handle("edm::ValueMap<float>")
    mva_cat_h = Handle("edm::ValueMap<int>")
    vm_keys = ("alphaCalo", "union5x5covIeIe", "union5x5dEtaIn", "union5x5dPhiIn", "alphaTrack", "normalizedDParaIn", "union5x5Energy")
    vm_h = dict((k, Handle("edm::ValueMap<float>")) for k in vm_keys)

    rows = []
    n_events = 0
    n_denom = 0
    n_barrel_denom = 0
    counts = {
        "resolved_2e_reco": 0,
        "resolved_2e_cbmed": 0,
        "resolved_2e_heep": 0,
        "cms2026_HasTrk_cand": 0,
        "cms2026_HasTrk_pass": 0,
        "cms2026_NoneEt2_cand": 0,
        "cms2026_NoneEt2_pass": 0,
        "cms2026_VID_pass": 0,
        "m1_presel": 0,
        "m3_presel": 0,
        "m4_presel_full": 0,
        "m5_presel": 0,
    }

    for ievt, evt in enumerate(events):
        n_events += 1
        evt.getByLabel("slimmedElectrons", ele_h)
        if not ele_h.isValid():
            continue
        eles = ele_h.product()

        evt.getByLabel("slimmedPhotons", pho_h)
        evt.getByLabel("slimmedJets", jet_h)
        evt.getByLabel("prunedGenParticles", gen_h)
        evt.getByLabel(("reducedEgamma", "reducedGsfTracks"), gsf_h)
        evt.getByLabel("packedPFCandidates", pf_h)
        evt.getByLabel("lostTracks", lost_h)
        evt.getByLabel("offlineSlimmedPrimaryVertices", pv_h)
        evt.getByLabel(("reducedEgamma", "reducedConversions"), conv_h)
        evt.getByLabel("fixedGridRhoFastjetAll", rho_h)
        evt.getByLabel(("mergedLeptonIDProducer", "mvaMergedElectronValues"), mva_val_h)
        evt.getByLabel(("mergedLeptonIDProducer", "mvaMergedElectronCategories"), mva_cat_h)
        for k in vm_keys:
            evt.getByLabel(("ModifiedHEEPIDVarValueMaps", k), vm_h[k])

        pv_pos = pv_h.product()[0].position() if (pv_h.isValid() and pv_h.product().size() > 0) else None
        rho = 0.0
        if rho_h.isValid():
            try:
                rho = float(rho_h.product()[0])
            except Exception:
                try:
                    rho = float(rho_h.product())
                except Exception:
                    rho = 0.0
        gsf_tracks = extract_gsf_tracks(gsf_h.product() if gsf_h.isValid() else None, pv_pos)
        kf_tracks = extract_pf_tracks(
            pf_h.product() if pf_h.isValid() else None,
            lost_h.product() if lost_h.isValid() else None,
            pv_pos,
            gsf_tracks,
        )
        mva_vals = mva_val_h.product() if mva_val_h.isValid() else None
        mva_cats = mva_cat_h.product() if mva_cat_h.isValid() else None
        vm_dict = dict((k, vm_h[k].product() if vm_h[k].isValid() else None) for k in vm_keys)
        convs = conv_h.product() if conv_h.isValid() else None
        jets = jet_h.product() if jet_h.isValid() else None

        if args.mode == "signal":
            pairs = find_truth_pairs(gen_h.product() if gen_h.isValid() else None)
            for p_idx, (e1, e2, mom_pdg) in enumerate(pairs):
                spx = e1["px"] + e2["px"]
                spy = e1["py"] + e2["py"]
                spz = e1["pz"] + e2["pz"]
                se = e1["e"] + e2["e"]
                pt_ee, eta_ee, phi_ee = vec_to_pt_eta_phi(spx, spy, spz)
                m_ee = math.sqrt(max(0.0, se * se - (spx * spx + spy * spy + spz * spz)))
                dr_ee = delta_r(e1["eta"], e1["phi"], e2["eta"], e2["phi"])
                z_share = min(e1["e"], e2["e"]) / max(e1["e"] + e2["e"], 1e-6)
                if pt_ee < args.pt_min or abs(eta_ee) >= 2.4:
                    continue
                n_denom += 1
                in_eb = 1 if (abs(e1["eta"]) < 1.4442 and abs(e2["eta"]) < 1.4442) else 0
                if in_eb:
                    n_barrel_denom += 1

                # Standard CMS Resolved 2e matching
                c1 = [k for k in range(eles.size()) if float(eles[k].et()) > 10.0 and delta_r(float(eles[k].eta()), float(eles[k].phi()), e1["eta"], e1["phi"]) < 0.1]
                c2 = [k for k in range(eles.size()) if float(eles[k].et()) > 10.0 and delta_r(float(eles[k].eta()), float(eles[k].phi()), e2["eta"], e2["phi"]) < 0.1]
                res_reco = 0
                res_cbmed = 0
                res_heep = 0
                for i1 in c1:
                    for i2 in c2:
                        if i1 == i2:
                            continue
                        if int(eles[i1].charge()) * int(eles[i2].charge()) < 0:
                            res_reco = 1
                            ok_cb1 = bool(eles[i1].electronID("cutBasedElectronID-Fall17-94X-V2-medium")) if eles[i1].isElectronIDAvailable("cutBasedElectronID-Fall17-94X-V2-medium") else False
                            ok_cb2 = bool(eles[i2].electronID("cutBasedElectronID-Fall17-94X-V2-medium")) if eles[i2].isElectronIDAvailable("cutBasedElectronID-Fall17-94X-V2-medium") else False
                            if ok_cb1 and ok_cb2:
                                res_cbmed = 1
                            ok_h1 = bool(eles[i1].electronID("heepElectronID-HEEPV70")) if eles[i1].isElectronIDAvailable("heepElectronID-HEEPV70") else False
                            ok_h2 = bool(eles[i2].electronID("heepElectronID-HEEPV70")) if eles[i2].isElectronIDAvailable("heepElectronID-HEEPV70") else False
                            if ok_h1 and ok_h2:
                                res_heep = 1

                rec = evaluate_all_methods_cms(
                    eta_ee, phi_ee, eles, mva_vals, mva_cats, vm_dict, gsf_tracks, kf_tracks, convs, jets, rho
                )
                rec.update(
                    {
                        "sample": args.sample_tag,
                        "species": "signal",
                        "event": ievt,
                        "pair_idx": p_idx,
                        "mother_pdgId": mom_pdg,
                        "in_eb": in_eb,
                        "truth_dr": dr_ee,
                        "truth_pt": pt_ee,
                        "truth_eta": eta_ee,
                        "truth_m": m_ee,
                        "truth_z": z_share,
                        "resolved_2e_reco": res_reco,
                        "resolved_2e_cbmed": res_cbmed,
                        "resolved_2e_heep": res_heep,
                    }
                )
                rows.append(rec)

                if in_eb:
                    counts["resolved_2e_reco"] += res_reco
                    counts["resolved_2e_cbmed"] += res_cbmed
                    counts["resolved_2e_heep"] += res_heep
                    if rec["cms2026_category"] == 0:
                        counts["cms2026_HasTrk_cand"] += 1
                        counts["cms2026_HasTrk_pass"] += rec["cms2026_passHasTrk"]
                    elif rec["cms2026_category"] == 1:
                        counts["cms2026_NoneEt2_cand"] += 1
                        counts["cms2026_NoneEt2_pass"] += rec["cms2026_passNoneEt2"]
                    counts["cms2026_VID_pass"] += rec["cms2026_passMergedVID"]
                    counts["m1_presel"] += rec["m1_presel"]
                    counts["m3_presel"] += rec["m3_presel"]
                    counts["m4_presel_full"] += rec["m4_presel_full"]
                    counts["m5_presel"] += rec["m5_presel"]
        else:
            # Background candidate extraction by distinct species
            ref_obj = None
            if args.species == "single_electron":
                if gen_h.isValid():
                    gps = gen_h.product()
                    cands = []
                    for j in range(gps.size()):
                        gp = gps[j]
                        if abs(int(gp.pdgId())) == 11 and int(gp.status()) == 1:
                            try:
                                is_p = gp.fromHardProcessFinalState() or gp.isPromptFinalState()
                            except Exception:
                                is_p = True
                            if is_p and float(gp.pt()) >= args.pt_min and abs(float(gp.eta())) < 1.4442:
                                cands.append((float(gp.pt()), float(gp.eta()), float(gp.phi())))
                    if cands:
                        cands.sort(key=lambda x: -x[0])
                        ref_obj = cands[0]
            elif args.species == "qcd_jet":
                if jets:
                    cands = [
                        (float(jets[j].pt()), float(jets[j].eta()), float(jets[j].phi()))
                        for j in range(jets.size())
                        if float(jets[j].pt()) >= args.pt_min and abs(float(jets[j].eta())) < 1.4442
                    ]
                    if cands:
                        cands.sort(key=lambda x: -x[0])
                        ref_obj = cands[0]
            elif args.species == "prompt_photon":
                if pho_h.isValid():
                    phos = pho_h.product()
                    cands = [
                        (float(phos[j].et()), float(phos[j].eta()), float(phos[j].phi()))
                        for j in range(phos.size())
                        if float(phos[j].et()) >= args.pt_min and abs(float(phos[j].eta())) < 1.4442
                    ]
                    if cands:
                        cands.sort(key=lambda x: -x[0])
                        ref_obj = cands[0]

            if ref_obj is None:
                continue
            n_denom += 1
            n_barrel_denom += 1
            ref_pt, ref_eta, ref_phi = ref_obj
            rec = evaluate_all_methods_cms(
                ref_eta, ref_phi, eles, mva_vals, mva_cats, vm_dict, gsf_tracks, kf_tracks, convs, jets, rho
            )
            rec.update(
                {
                    "sample": args.sample_tag,
                    "species": args.species,
                    "event": ievt,
                    "pair_idx": 0,
                    "mother_pdgId": 0,
                    "in_eb": 1,
                    "truth_dr": -1.0,
                    "truth_pt": ref_pt,
                    "truth_eta": ref_eta,
                    "truth_m": -1.0,
                    "truth_z": -1.0,
                    "resolved_2e_reco": 0,
                    "resolved_2e_cbmed": 0,
                    "resolved_2e_heep": 0,
                }
            )
            rows.append(rec)
            if rec["cms2026_category"] == 0:
                counts["cms2026_HasTrk_cand"] += 1
                counts["cms2026_HasTrk_pass"] += rec["cms2026_passHasTrk"]
            elif rec["cms2026_category"] == 1:
                counts["cms2026_NoneEt2_cand"] += 1
                counts["cms2026_NoneEt2_pass"] += rec["cms2026_passNoneEt2"]
            counts["cms2026_VID_pass"] += rec["cms2026_passMergedVID"]
            counts["m1_presel"] += rec["m1_presel"]
            counts["m3_presel"] += rec["m3_presel"]
            counts["m4_presel_full"] += rec["m4_presel_full"]
            counts["m5_presel"] += rec["m5_presel"]

    summary = {
        "sample_tag": args.sample_tag,
        "mode": args.mode,
        "species": args.species,
        "input_basename": os.path.basename(args.input),
        "n_events": n_events,
        "n_denom_all": n_denom,
        "n_denom_barrel": n_barrel_denom,
        "barrel_counts": counts,
    }
    with open(args.out_json, "w") as jf:
        json.dump(summary, jf, indent=2, sort_keys=True)
        jf.write("\n")

    if rows:
        cols = sorted(rows[0].keys())
        if sys.version_info[0] < 3:
            cf = open(args.out_csv, "wb")
        else:
            cf = open(args.out_csv, "w", newline="")
        with cf:
            w = csv.DictWriter(cf, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
