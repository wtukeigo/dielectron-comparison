#!/usr/bin/env python3
"""Probe real CMS MiniAODSIM and ATLAS DAOD_PHYSLITE files on CERN Open Data.

Uses HTTP range-request streaming via uproot (with ROOT TFile fallback) to inspect
TTree metadata and verify required event products / variables without downloading
multi-GB files.
"""

from __future__ import annotations

import json
import pathlib
import sys
import traceback
from datetime import datetime, timezone

CMS_ROOT_URI = (
    "root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/"
    "WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/"
    "106X_mcRun2_asymptotic_v17-v1/120000/"
    "00906840-208D-8945-AA2E-4269431269C9.root"
)
CMS_HTTPS_URI = CMS_ROOT_URI.replace("root://eospublic.cern.ch/", "https://eospublic.cern.ch/")

ATLAS_ROOT_URI = (
    "root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/"
    "DAOD_PHYSLITE.38191334._000001.pool.root.1"
)
ATLAS_HTTPS_URI = ATLAS_ROOT_URI.replace("root://eospublic.cern.ch/", "https://eospublic.cern.ch/")

CMS_REQUIRED_PRODUCTS = {
    "slimmedElectrons": ["patElectrons_slimmedElectrons"],
    "reducedGsfTracks": ["recoGsfTracks_reducedEgamma_reducedGsfTracks"],
    "reducedEBRecHits": ["EcalRecHitsSorted_reducedEgamma_reducedEBRecHits"],
    "reducedEERecHits": ["EcalRecHitsSorted_reducedEgamma_reducedEERecHits"],
    "reducedSuperClusters": ["recoSuperClusters_reducedEgamma_reducedSuperClusters"],
    "packedPFCandidates": ["patPackedCandidates_packedPFCandidates"],
    "lostTracks": ["patPackedCandidates_lostTracks__"],
    "lostTracks:eleTracks": ["patPackedCandidates_lostTracks_eleTracks"],
    "offlineBeamSpot": ["recoBeamSpot_offlineBeamSpot"],
    "offlineSlimmedPrimaryVertices": ["recoVertexs_offlineSlimmedPrimaryVertices"],
    "prunedGenParticles": ["recoGenParticles_prunedGenParticles"],
    "generator": ["GenEventInfoProduct_generator"],
    "slimmedAddPileupInfo": ["PileupSummaryInfos_slimmedAddPileupInfo"],
    "fixedGridRhoFastjetAll": ["double_fixedGridRhoFastjetAll"],
    "TriggerResults_HLT": ["edmTriggerResults_TriggerResults__HLT"],
    "slimmedPatTrigger": ["patTriggerObjectStandAlones_slimmedPatTrigger"],
    "reducedConversions": ["recoConversions_reducedEgamma_reducedConversions"],
    "slimmedMuons": ["patMuons_slimmedMuons"],
    "slimmedJets": ["patJets_slimmedJets"],
}


def open_with_uproot_or_root(https_uri: str, root_uri: str, tree_name: str):
    """Return (method_used, n_entries, branch_list, error_notes)."""
    errors = []
    try:
        import uproot

        for uri in (https_uri, root_uri):
            try:
                with uproot.open(uri, timeout=60) as f:
                    tree = f[tree_name]
                    branches = sorted(tree.keys())
                    return f"uproot ({uri.split('://')[0]})", int(tree.num_entries), branches, errors
            except Exception as exc:
                errors.append(f"uproot {uri.split('://')[0]}: {type(exc).__name__}: {exc}")
    except Exception as exc:
        errors.append(f"uproot import: {exc}")

    try:
        import ROOT

        ROOT.gErrorIgnoreLevel = ROOT.kError
        for uri in (https_uri, root_uri):
            try:
                tf = ROOT.TFile.Open(uri)
                if not tf or tf.IsZombie():
                    errors.append(f"ROOT {uri.split('://')[0]}: failed to open or zombie")
                    continue
                tree = tf.Get(tree_name)
                if not tree:
                    errors.append(f"ROOT {uri.split('://')[0]}: tree {tree_name} not found")
                    tf.Close()
                    continue
                branches = sorted(b.GetName() for b in tree.GetListOfBranches())
                n_entries = int(tree.GetEntries())
                tf.Close()
                return f"ROOT ({uri.split('://')[0]})", n_entries, branches, errors
            except Exception as exc:
                errors.append(f"ROOT {uri.split('://')[0]}: {type(exc).__name__}: {exc}")
    except Exception as exc:
        errors.append(f"ROOT import: {exc}")

    return None, 0, [], errors


def main() -> int:
    out_path = pathlib.Path("results/opendata_probe.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "cms": {
            "record_id": 69746,
            "doi": "10.7483/OPENDATA.CMS.WI8U.D6RB",
            "dataset": "/WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/RunIISummer20UL16MiniAODv2-106X_mcRun2_asymptotic_v17-v1/MINIAODSIM",
            "uri_xrootd": CMS_ROOT_URI,
            "uri_https": CMS_HTTPS_URI,
        },
        "atlas": {
            "record_id": 80012,
            "doi": "10.7483/OPENDATA.ATLAS.Z2J9.709J",
            "dataset": "mc20_13TeV_MC_PowhegPythia8EvtGen_NNLOPS_nnlo_30_ggH125_gamstargam (DAOD_PHYSLITE)",
            "uri_xrootd": ATLAS_ROOT_URI,
            "uri_https": ATLAS_HTTPS_URI,
        },
    }

    print("[1/2] Probing CMS 2016 UL MiniAODSIM file...")
    method, n_entries, branches, errors = open_with_uproot_or_root(
        CMS_HTTPS_URI, CMS_ROOT_URI, "Events"
    )
    top_branches = sorted({b.split(".")[0] for b in branches})
    product_check = {}
    for label, prefixes in CMS_REQUIRED_PRODUCTS.items():
        matches = [b for b in top_branches if any(b.startswith(p) for p in prefixes)]
        product_check[label] = {"present": len(matches) > 0, "matched_branches": matches}

    report["cms"].update(
        {
            "method": method,
            "n_events_in_file": n_entries,
            "n_top_branches": len(top_branches),
            "product_check": product_check,
            "errors": errors,
        }
    )
    print(f"  CMS method={method}, n_events={n_entries}, n_top_branches={len(top_branches)}")
    for k, v in product_check.items():
        status = "OK" if v["present"] else "MISSING"
        print(f"    [{status:7s}] {k:32s} -> {v['matched_branches'][:2]}")

    print("\n[2/2] Probing ATLAS 13 TeV DAOD_PHYSLITE (ggH125_gamstargam) file...")
    method_a, n_entries_a, branches_a, errors_a = open_with_uproot_or_root(
        ATLAS_HTTPS_URI, ATLAS_ROOT_URI, "CollectionTree"
    )
    ele_branches = [b for b in branches_a if "AnalysisElectrons" in b]
    gsf_branches = [b for b in branches_a if "GSFTrack" in b or "InDetTrack" in b]
    clus_branches = [b for b in branches_a if "egammaCluster" in b or "CaloCluster" in b]
    jet_branches = [b for b in branches_a if "AnalysisJets" in b]
    pho_branches = [b for b in branches_a if "AnalysisPhotons" in b]
    truth_branches = [b for b in branches_a if "Truth" in b and ("Electron" in b or "Boson" in b or "BSM" in b)]

    # Check specific shower-shape / track / jet substructure variables used by ATLAS merged-ee papers
    atlas_var_checks = {}
    check_tokens = [
        "Reta", "Rphi", "weta2", "eratio", "Eratio", "f1", "f3", "Rhad", "wtots1", "wstot",
        "deltaEta1", "deltaPhi2", "deltaPhiRescaled", "eProbabilityHT", "TRT",
        "d0", "z0", "qOverP", "numberOfInnermostPixelLayerHits", "numberOfPixelHits", "numberOfSCTHits",
        "trackParticleLinks", "caloClusterLinks", "calE", "calEta", "calPhi",
        "EMFrac", "FracSamplingMax", "NumTrkPt500", "GhostTrack", "Width",
        "DFCommonElectronsLHLoose", "DFCommonElectronsLHMedium", "DFCommonElectronsLHTight",
        "topoetcone20", "ptvarcone20", "ptvarcone30", "truthType", "truthOrigin",
    ]
    for tok in check_tokens:
        matches = [b for b in branches_a if tok.lower() in b.lower()]
        atlas_var_checks[tok] = {"present": len(matches) > 0, "n_matches": len(matches), "sample": matches[:5]}

    report["atlas"].update(
        {
            "method": method_a,
            "n_events_in_file": n_entries_a,
            "n_total_branches": len(branches_a),
            "n_AnalysisElectrons_branches": len(ele_branches),
            "AnalysisElectrons_branches": ele_branches,
            "n_GSF_or_InDet_branches": len(gsf_branches),
            "GSF_or_InDet_branches": gsf_branches[:80],
            "n_egammaCluster_branches": len(clus_branches),
            "egammaCluster_branches": clus_branches[:80],
            "n_AnalysisJets_branches": len(jet_branches),
            "AnalysisJets_branches": jet_branches[:80],
            "n_AnalysisPhotons_branches": len(pho_branches),
            "truth_sample_branches": truth_branches[:40],
            "variable_checks": atlas_var_checks,
            "errors": errors_a,
        }
    )
    print(f"  ATLAS method={method_a}, n_events={n_entries_a}, total_branches={len(branches_a)}")
    print(f"  AnalysisElectrons={len(ele_branches)}, GSF/InDet={len(gsf_branches)}, egammaClusters={len(clus_branches)}, AnalysisJets={len(jet_branches)}")
    for k, v in atlas_var_checks.items():
        status = "OK" if v["present"] else "ABSENT"
        print(f"    [{status:6s}] {k:34s} (n={v['n_matches']:3d}) -> {v['sample'][:2]}")

    out_path.write_text(json.dumps(report, indent=2))
    print(f"\nSaved full probe report to {out_path}")
    return 0 if (method is not None and method_a is not None) else 1


if __name__ == "__main__":
    sys.exit(main())
