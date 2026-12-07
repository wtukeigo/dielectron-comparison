#!/usr/bin/env python3
"""Inspect Phase 2 CMSSW pilot EDM output via FWLite and export compact JSON + CSV.

Run inside the CMSSW runtime environment after run_pilot_miniaod_cfg.py finishes.
Extracts barrel electrons, secondary-track category, all 6 Two-track & 5 Single-track
input features, CMSSW GBRForest BDT score, and VID pass flags so results can be
cross-checked bit-for-bit against src/cms_merged_bdt.py.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import pathlib
import sys

import ROOT
from DataFormats.FWLite import Events, Handle

ROOT.gROOT.SetBatch(True)

# Official 20UL16 working points from mergedElectronID_20UL16_cff.py
WP_HASTRK_20UL16 = 0.606
WP_NONEET2_20UL16 = 0.667


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize CMSSW Phase 2 pilot output")
    parser.add_argument("--input", required=True, help="Path to pilot_merged_id_wjets.root")
    parser.add_argument("--out-json", default="pilot_summary.json", help="Summary JSON path")
    parser.add_argument("--out-csv", default="pilot_electrons.csv", help="Per-electron CSV path")
    args = parser.parse_args()

    events = Events(args.input)

    ele_handle = Handle("std::vector<pat::Electron>")
    mva_val_handle = Handle("edm::ValueMap<float>")
    mva_cat_handle = Handle("edm::ValueMap<int>")
    vm_handles = {
        k: Handle("edm::ValueMap<float>")
        for k in (
            "alphaCalo",
            "union5x5covIeIe",
            "union5x5dEtaIn",
            "union5x5dPhiIn",
            "alphaTrack",
            "normalizedDParaIn",
            "union5x5Energy",
            "dPerpIn",
        )
    }

    rows = []
    n_events = 0
    n_ele_total = 0
    n_ele_eb_pt20 = 0
    n_has_trk = 0
    n_no_trk = 0
    n_has_trk_pass = 0
    n_no_trk_pass = 0
    n_no_trk_pt200 = 0
    n_no_trk_pt200_pass = 0

    for idx_evt, evt in enumerate(events):
        n_events += 1
        evt.getByLabel("slimmedElectrons", ele_handle)
        if not ele_handle.isValid():
            continue
        eles = ele_handle.product()

        evt.getByLabel(("mergedLeptonIDProducer", "mvaMergedElectronValues"), mva_val_handle)
        evt.getByLabel(("mergedLeptonIDProducer", "mvaMergedElectronCategories"), mva_cat_handle)
        for k, h in vm_handles.items():
            evt.getByLabel(("ModifiedHEEPIDVarValueMaps", k), h)

        has_vm = mva_val_handle.isValid() and mva_cat_handle.isValid()

        for i in range(eles.size()):
            el = eles[i]
            n_ele_total += 1
            sc_eta = float(el.superCluster().eta())
            et = float(el.et())
            if abs(sc_eta) >= 1.4442 or et < 20.0:
                continue
            n_ele_eb_pt20 += 1

            # Access ValueMaps by product index (matching slimmedElectrons order)
            score = float(mva_val_handle.product().get(i)) if has_vm else float("nan")
            cat = int(mva_cat_handle.product().get(i)) if has_vm else -1

            vm_vals = {}
            for k, h in vm_handles.items():
                vm_vals[k] = float(h.product().get(i)) if h.isValid() else float("nan")

            gsf = el.gsfTrack()
            dpt_over_pt = float(gsf.ptError() / gsf.pt()) if (gsf.isNonnull() and gsf.pt() > 0) else 999.0
            e5x5 = float(el.full5x5_e5x5())
            e1x5_over_e5x5 = float(el.full5x5_e1x5() / e5x5) if e5x5 > 0 else 0.0

            pass_heep = int(bool(el.electronID("heepElectronID-HEEPV70"))) if el.isElectronIDAvailable("heepElectronID-HEEPV70") else -1
            pass_mod_heep = int(bool(el.electronID("modifiedHeepElectronID"))) if el.isElectronIDAvailable("modifiedHeepElectronID") else -1
            pass_merged_vid = int(bool(el.electronID("mvaMergedElectron"))) if el.isElectronIDAvailable("mvaMergedElectron") else -1

            if cat == 0:  # HasTrk
                n_has_trk += 1
                if score > WP_HASTRK_20UL16:
                    n_has_trk_pass += 1
            elif cat == 1:  # NoTrkEt2
                n_no_trk += 1
                if score > WP_NONEET2_20UL16 and dpt_over_pt < 0.5:
                    n_no_trk_pass += 1
                if et >= 200.0:
                    n_no_trk_pt200 += 1
                    if score > WP_NONEET2_20UL16 and dpt_over_pt < 0.5:
                        n_no_trk_pt200_pass += 1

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

    summary = {
        "input_file": args.input,
        "n_events": n_events,
        "n_electrons_total": n_ele_total,
        "n_electrons_eb_pt20": n_ele_eb_pt20,
        "HasTrk": {
            "count": n_has_trk,
            "pass_wp_0p606": n_has_trk_pass,
            "rate": (n_has_trk_pass / n_has_trk) if n_has_trk > 0 else None,
        },
        "NoneEt2_all_pt20": {
            "count": n_no_trk,
            "pass_wp_0p667_and_dpt": n_no_trk_pass,
            "rate": (n_no_trk_pass / n_no_trk) if n_no_trk > 0 else None,
        },
        "NoneEt2_pt200": {
            "count": n_no_trk_pt200,
            "pass_wp_0p667_and_dpt": n_no_trk_pt200_pass,
            "rate": (n_no_trk_pt200_pass / n_no_trk_pt200) if n_no_trk_pt200 > 0 else None,
        },
    }

    pathlib.Path(args.out_json).write_text(json.dumps(summary, indent=2))
    if rows:
        with pathlib.Path(args.out_csv).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
