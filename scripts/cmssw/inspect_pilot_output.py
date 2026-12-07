#!/usr/bin/env python
"""Inspect Phase 2 CMSSW pilot EDM output via FWLite and export compact JSON + CSV.

Compatible with both Python 2.7 (CMSSW_10_6_X default FWLite) and Python 3.
Run inside the CMSSW runtime environment after run_pilot_miniaod_cfg.py finishes.
Extracts barrel electrons, secondary-track category, all 6 Two-track & 5 Single-track
input features, CMSSW GBRForest BDT score, VID pass flags, and truth matching against
prunedGenParticles so results can be cross-checked bit-for-bit against src/cms_merged_bdt.py
and used to verify high-ET (~10% FPR) single-electron background working points.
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

# Official 20UL16 working points from mergedElectronID_20UL16_cff.py
WP_HASTRK_20UL16 = 0.606
WP_NONEET2_20UL16 = 0.667

CSV_COLUMNS = [
    "event",
    "ele_idx",
    "et",
    "etaSC",
    "category",
    "mvaScore",
    "passMergedVID",
    "passHEEP",
    "passModHEEP",
    "genMatchedPromptEle",
    "genMinDR",
    "genElePt",
    "nGenEleDR0p2",
    "dPtOverPt",
    "alphaCalo",
    "union5x5covIeIe",
    "union5x5dEtaIn",
    "union5x5dPhiIn",
    "alphaTrack",
    "normalizedDParaIn",
    "union5x5Energy",
    "full5x5_sigIeIe",
    "full5x5_E1x5oE5x5",
    "dEtaInSeed",
    "dPhiIn",
    "EOverP",
]


def delta_r(eta1, phi1, eta2, phi2):
    dphi = phi1 - phi2
    while dphi > math.pi:
        dphi -= 2.0 * math.pi
    while dphi <= -math.pi:
        dphi += 2.0 * math.pi
    deta = eta1 - eta2
    return math.hypot(deta, dphi)


def is_prompt_gen(gp):
    try:
        sf = gp.statusFlags()
        return bool(sf.isPrompt() or sf.fromHardProcessFinalState())
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description="Summarize CMSSW Phase 2 pilot output")
    parser.add_argument("--input", required=True, help="Path to pilot_merged_id_*.root")
    parser.add_argument("--out-json", default="pilot_summary.json", help="Summary JSON path")
    parser.add_argument("--out-csv", default="pilot_electrons.csv", help="Per-electron CSV path")
    args = parser.parse_args()

    events = Events(args.input)

    ele_handle = Handle("std::vector<pat::Electron>")
    gen_handle = Handle("std::vector<reco::GenParticle>")
    mva_val_handle = Handle("edm::ValueMap<float>")
    mva_cat_handle = Handle("edm::ValueMap<int>")
    vm_keys = (
        "alphaCalo",
        "union5x5covIeIe",
        "union5x5dEtaIn",
        "union5x5dPhiIn",
        "alphaTrack",
        "normalizedDParaIn",
        "union5x5Energy",
        "dPerpIn",
    )
    vm_handles = dict((k, Handle("edm::ValueMap<float>")) for k in vm_keys)

    rows = []
    n_events = 0
    n_ele_total = 0
    n_ele_eb_pt20 = 0

    def empty_stat():
        return {"count": 0, "pass": 0}

    stats = {
        "HasTrk_all_pt20": empty_stat(),
        "HasTrk_modHEEP": empty_stat(),
        "HasTrk_prompt_modHEEP": empty_stat(),
        "HasTrk_prompt_pt200_modHEEP": empty_stat(),
        "NoneEt2_all_pt20": empty_stat(),
        "NoneEt2_pt200": empty_stat(),
        "NoneEt2_prompt_modHEEP": empty_stat(),
        "NoneEt2_prompt_pt200_modHEEP": empty_stat(),
    }

    for idx_evt, evt in enumerate(events):
        n_events += 1
        evt.getByLabel("slimmedElectrons", ele_handle)
        if not ele_handle.isValid():
            continue
        eles = ele_handle.product()

        # Optional truth electrons (status == 1, pt > 5 GeV)
        gen_eles = []
        evt.getByLabel("prunedGenParticles", gen_handle)
        if gen_handle.isValid():
            gps = gen_handle.product()
            for j in range(gps.size()):
                gp = gps[j]
                if abs(int(gp.pdgId())) == 11 and int(gp.status()) == 1 and float(gp.pt()) > 5.0:
                    gen_eles.append(
                        (float(gp.eta()), float(gp.phi()), float(gp.pt()), is_prompt_gen(gp))
                    )

        evt.getByLabel(("mergedLeptonIDProducer", "mvaMergedElectronValues"), mva_val_handle)
        evt.getByLabel(("mergedLeptonIDProducer", "mvaMergedElectronCategories"), mva_cat_handle)
        for k in vm_keys:
            evt.getByLabel(("ModifiedHEEPIDVarValueMaps", k), vm_handles[k])

        has_vm = mva_val_handle.isValid() and mva_cat_handle.isValid()

        for i in range(eles.size()):
            el = eles[i]
            n_ele_total += 1
            sc_eta = float(el.superCluster().eta())
            et = float(el.et())
            if abs(sc_eta) >= 1.4442 or et < 20.0:
                continue
            n_ele_eb_pt20 += 1

            # Truth matching to status-1 gen electrons
            ele_eta = float(el.eta())
            ele_phi = float(el.phi())
            min_dr = 999.0
            matched_prompt = 0
            matched_gen_pt = 0.0
            n_gen_dr0p2 = 0
            for g_eta, g_phi, g_pt, g_prompt in gen_eles:
                dr = delta_r(ele_eta, ele_phi, g_eta, g_phi)
                if dr < 0.2:
                    n_gen_dr0p2 += 1
                if dr < min_dr:
                    min_dr = dr
                    matched_gen_pt = g_pt
                    matched_prompt = 1 if (dr < 0.1 and g_prompt) else 0

            # Access ValueMaps by product index (matching slimmedElectrons order)
            score = float(mva_val_handle.product().get(i)) if has_vm else float("nan")
            cat = int(mva_cat_handle.product().get(i)) if has_vm else -1

            vm_vals = {}
            for k in vm_keys:
                h = vm_handles[k]
                vm_vals[k] = float(h.product().get(i)) if h.isValid() else float("nan")

            gsf = el.gsfTrack()
            dpt_over_pt = (
                float(gsf.ptError() / gsf.pt()) if (gsf.isNonnull() and gsf.pt() > 0) else 999.0
            )
            e5x5 = float(el.full5x5_e5x5())
            e1x5_over_e5x5 = float(el.full5x5_e1x5() / e5x5) if e5x5 > 0 else 0.0

            pass_heep = (
                int(bool(el.electronID("heepElectronID-HEEPV70")))
                if el.isElectronIDAvailable("heepElectronID-HEEPV70")
                else -1
            )
            pass_mod_heep = (
                int(bool(el.electronID("modifiedHeepElectronID")))
                if el.isElectronIDAvailable("modifiedHeepElectronID")
                else -1
            )
            pass_merged_vid = (
                int(bool(el.electronID("mvaMergedElectron")))
                if el.isElectronIDAvailable("mvaMergedElectron")
                else -1
            )

            if cat == 0:  # HasTrk
                passed = score > WP_HASTRK_20UL16
                stats["HasTrk_all_pt20"]["count"] += 1
                stats["HasTrk_all_pt20"]["pass"] += int(passed)
                if pass_mod_heep == 1:
                    stats["HasTrk_modHEEP"]["count"] += 1
                    stats["HasTrk_modHEEP"]["pass"] += int(passed)
                    if matched_prompt == 1:
                        stats["HasTrk_prompt_modHEEP"]["count"] += 1
                        stats["HasTrk_prompt_modHEEP"]["pass"] += int(passed)
                        if et >= 200.0:
                            stats["HasTrk_prompt_pt200_modHEEP"]["count"] += 1
                            stats["HasTrk_prompt_pt200_modHEEP"]["pass"] += int(passed)
            elif cat == 1:  # NoTrkEt2
                passed = (score > WP_NONEET2_20UL16) and (dpt_over_pt < 0.5)
                stats["NoneEt2_all_pt20"]["count"] += 1
                stats["NoneEt2_all_pt20"]["pass"] += int(passed)
                if et >= 200.0:
                    stats["NoneEt2_pt200"]["count"] += 1
                    stats["NoneEt2_pt200"]["pass"] += int(passed)
                if pass_mod_heep == 1 and matched_prompt == 1:
                    stats["NoneEt2_prompt_modHEEP"]["count"] += 1
                    stats["NoneEt2_prompt_modHEEP"]["pass"] += int(passed)
                    if et >= 200.0:
                        stats["NoneEt2_prompt_pt200_modHEEP"]["count"] += 1
                        stats["NoneEt2_prompt_pt200_modHEEP"]["pass"] += int(passed)

            rows.append(
                {
                    "event": idx_evt,
                    "ele_idx": i,
                    "et": et,
                    "etaSC": sc_eta,
                    "category": cat,
                    "mvaScore": score,
                    "passMergedVID": pass_merged_vid,
                    "passHEEP": pass_heep,
                    "passModHEEP": pass_mod_heep,
                    "genMatchedPromptEle": matched_prompt,
                    "genMinDR": min_dr,
                    "genElePt": matched_gen_pt,
                    "nGenEleDR0p2": n_gen_dr0p2,
                    "dPtOverPt": dpt_over_pt,
                    "alphaCalo": vm_vals["alphaCalo"],
                    "union5x5covIeIe": vm_vals["union5x5covIeIe"],
                    "union5x5dEtaIn": vm_vals["union5x5dEtaIn"],
                    "union5x5dPhiIn": vm_vals["union5x5dPhiIn"],
                    "alphaTrack": vm_vals["alphaTrack"],
                    "normalizedDParaIn": vm_vals["normalizedDParaIn"],
                    "union5x5Energy": vm_vals["union5x5Energy"],
                    "full5x5_sigIeIe": float(el.full5x5_sigmaIetaIeta()),
                    "full5x5_E1x5oE5x5": e1x5_over_e5x5,
                    "dEtaInSeed": float(el.deltaEtaSeedClusterTrackAtVtx()),
                    "dPhiIn": float(el.deltaPhiSuperClusterTrackAtVtx()),
                    "EOverP": float(el.eSuperClusterOverP()),
                }
            )

    def fmt(st):
        c = st["count"]
        p = st["pass"]
        return {"count": c, "pass": p, "rate": (float(p) / float(c)) if c > 0 else None}

    summary = {
        "input_basename": os.path.basename(args.input),
        "n_events": n_events,
        "n_electrons_total": n_ele_total,
        "n_electrons_eb_pt20": n_ele_eb_pt20,
        "working_points_20UL16": {"HasTrk": WP_HASTRK_20UL16, "NoneEt2": WP_NONEET2_20UL16},
        "categories": dict((k, fmt(v)) for k, v in stats.items()),
    }

    with open(args.out_json, "w") as jf:
        json.dump(summary, jf, indent=2, sort_keys=True)
        jf.write("\n")

    if rows:
        if sys.version_info[0] < 3:
            cf = open(args.out_csv, "wb")
        else:
            cf = open(args.out_csv, "w", newline="")
        with cf:
            w = csv.DictWriter(cf, fieldnames=CSV_COLUMNS)
            w.writeheader()
            w.writerows(rows)

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
