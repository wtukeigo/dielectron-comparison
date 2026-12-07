#!/usr/bin/env bash
# Turnkey ICEPP Linux x86_64 CMSSW_10_6_39 campaign runner:
#   - Generates statistically solid CMS Geant4 FullSim (NoPileUp) signal MiniAODSIM:
#       * 6 benchmark pp -> X -> YY -> 4e mass points (CMS PRD 114, 052004 Fig. 4)
#       * 2 boosted on-shell Z -> e+e- + jet slices (pTHatMin = 400 & 800 GeV)
#   - Streams official CERN Open Data CMS 2016 UL MiniAODSIM backgrounds (WJets HT, QCD HT, GJets HT)
#   - Runs exact published SanghyunKo/ZprimeTo4l MergedLeptonID + ModifiedHEEP + standard VID
#   - Extracts unified 5-method CSV + JSON tables and auto-zips all shareable outputs!
#
# Quick 2-minute smoke test first (STRONGLY RECOMMENDED):
#   WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot MODE=smoke NPROC=8 bash scripts/cmssw/run_icepp_cms_campaign.sh
#
# Full statistically solid background run (~25-30 min total):
#   WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot MODE=bkg NPROC=8 bash scripts/cmssw/run_icepp_cms_campaign.sh
#
# Full statistically solid signal generation run (2,000 evt/pt = 24,000 X->YY->4e pairs + 5,000 boosted Z):
#   WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot MODE=signal NPROC=8 bash scripts/cmssw/run_icepp_cms_campaign.sh
#
# Or run specific samples in parallel across multiple terminals/batch jobs:
#   WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot MODE=signal SAMPLES="mX750_mY10 mX2000_mY10" N_SIG_EVENTS=2000 NPROC=8 bash scripts/cmssw/run_icepp_cms_campaign.sh
#
# Optional env vars:
#   MODE=smoke|signal|bkg|all        # What to run (default: smoke)
#   SIM_MODE=fullsim|fastsim         # Signal detector sim (default: fullsim = Geant4 FullSim NoPileUp)
#   N_SIG_EVENTS=2000                # Events per X->YY->4e point (default: 2000 -> 4000 pairs/point; smoke overrides to 20)
#   N_ZEE400_EVENTS=3000             # Events for Zee_pT400 (default: 3000)
#   N_ZEE800_EVENTS=2000             # Events for Zee_pT800 (default: 2000)
#   N_BKG_WJETS=30000                # Events for WJetsToLNu_HT-600To800 (default: 30000)
#   N_BKG_QCD=20000                  # Events for QCD_HT500to700 (default: 20000)
#   N_BKG_GJETS=20000                # Events for GJets_HT-600ToInf (default: 20000)
#   SAMPLES="..."                    # Space-separated subset of signal samples
#   KEEP_ROOT=0                      # Set to 1 to keep intermediate MiniAOD ROOT files (default: 0 to save disk)
set -euo pipefail

CMSSW_VER="${CMSSW_VER:-CMSSW_10_6_39}"
ZPRIME_COMMIT="60cf035c16e40d2477dbca5541b693a57da34ead"
MODE="${MODE:-smoke}"
SIM_MODE="${SIM_MODE:-fullsim}"
N_SIG_EVENTS="${N_SIG_EVENTS:-2000}"
N_ZEE400_EVENTS="${N_ZEE400_EVENTS:-3000}"
N_ZEE800_EVENTS="${N_ZEE800_EVENTS:-2000}"
N_BKG_WJETS="${N_BKG_WJETS:-30000}"
N_BKG_QCD="${N_BKG_QCD:-20000}"
N_BKG_GJETS="${N_BKG_GJETS:-20000}"
SAMPLES="${SAMPLES:-}"
KEEP_ROOT="${KEEP_ROOT:-0}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
WORK_DIR="${WORK_DIR:-${REPO_ROOT}/../cmssw_pilot_work}"
NPROC="${NPROC:-$(nproc 2>/dev/null || echo 4)}"
if (( NPROC > 8 )); then NPROC=8; fi

if [[ "$(uname -m)" != "x86_64" ]]; then
  echo "[ERROR] CMSSW_10_6_39 requires x86_64 Linux."
  exit 1
fi

# Auto-reexec inside SLC7 container on EL8/EL9 hosts
if [[ -z "${IN_CMSSW_EL7_WRAPPER:-}" ]] && [[ -f /etc/os-release ]]; then
  if ! grep -qiE 'VERSION_ID="?7' /etc/os-release; then
    if [[ -x /cvmfs/cms.cern.ch/common/cmssw-el7 ]]; then
      echo "[INFO] Non-EL7 host detected; re-launching inside /cvmfs/cms.cern.ch/common/cmssw-el7 ..."
      exec env \
        IN_CMSSW_EL7_WRAPPER=1 \
        CMSSW_VER="${CMSSW_VER}" \
        WORK_DIR="${WORK_DIR}" \
        MODE="${MODE}" \
        SIM_MODE="${SIM_MODE}" \
        N_SIG_EVENTS="${N_SIG_EVENTS}" \
        N_ZEE400_EVENTS="${N_ZEE400_EVENTS}" \
        N_ZEE800_EVENTS="${N_ZEE800_EVENTS}" \
        N_BKG_WJETS="${N_BKG_WJETS}" \
        N_BKG_QCD="${N_BKG_QCD}" \
        N_BKG_GJETS="${N_BKG_GJETS}" \
        SAMPLES="${SAMPLES}" \
        SKIP_BUILD="${SKIP_BUILD:-0}" \
        KEEP_ROOT="${KEEP_ROOT}" \
        NPROC="${NPROC}" \
        /cvmfs/cms.cern.ch/common/cmssw-el7 -- \
        bash "${SCRIPT_DIR}/run_icepp_cms_campaign.sh"
    fi
  fi
fi

# Source CMS environment
if [[ -f /cvmfs/cms.cern.ch/cmsset_default.sh ]]; then
  export SCRAM_ARCH=slc7_amd64_gcc700
  # shellcheck disable=SC1091
  source /cvmfs/cms.cern.ch/cmsset_default.sh
elif [[ -f /opt/cms/cmsset_default.sh ]]; then
  # shellcheck disable=SC1091
  source /opt/cms/cmsset_default.sh
fi

mkdir -p "${WORK_DIR}"
cd "${WORK_DIR}"
if [[ -n "${CMSSW_BASE:-}" ]] && [[ -d "${CMSSW_BASE}/src" ]]; then
  cd "${CMSSW_BASE}/src"
else
  if [[ ! -d "${CMSSW_VER}" ]]; then
    scram project CMSSW "${CMSSW_VER}"
  fi
  cd "${CMSSW_VER}/src"
fi
eval "$(scramv1 runtime -sh)"
echo "[INFO] Active CMSSW_VERSION=${CMSSW_VERSION} | CMSSW_BASE=${CMSSW_BASE} | MODE=${MODE} | SIM_MODE=${SIM_MODE} | NPROC=${NPROC}"

# Ensure ZprimeTo4l & Egamma packages are checked out and built (no-op if already built!)
if [[ ! -d ZprimeTo4l ]]; then
  git clone https://github.com/SanghyunKo/ZprimeTo4l.git ZprimeTo4l
fi
git -C ZprimeTo4l checkout "${ZPRIME_COMMIT}"
if [[ ! -d EgammaAnalysis/ElectronTools/data ]]; then
  mkdir -p EgammaAnalysis/ElectronTools
  git clone -b ULSSfiles_correctScaleSysMC https://github.com/jainshilpi/EgammaAnalysis-ElectronTools.git EgammaAnalysis/ElectronTools/data
fi
if [[ ! -d EgammaUser/EgammaPostRecoTools ]]; then
  mkdir -p EgammaUser
  git clone https://github.com/cms-egamma/EgammaPostRecoTools.git EgammaUser/EgammaPostRecoTools
fi
mkdir -p Configuration/GenProduction/python
if [[ "${SKIP_BUILD:-0}" != "1" ]]; then
  # Pre-generate all 8 Pythia8 fragments once so parallel SAMPLES runs never race on scram b
  for _sp in mX250_mY1 mX250_mY10 mX750_mY1 mX750_mY10 mX2000_mY1 mX2000_mY10 Zee_pT400 Zee_pT800; do
    "${FWLITE_PY:-python}" "${SCRIPT_DIR}/make_pythia8_fragment.py" \
      --sample "${_sp}" \
      --out "${CMSSW_BASE}/src/Configuration/GenProduction/python/${_sp}_cfi.py" >/dev/null
  done
  scram b -j"${NPROC}" Configuration/GenProduction ZprimeTo4l/ModifiedHEEP ZprimeTo4l/MergedLepton
fi

# Auto-detect FWLite Python interpreter (Python 2.7 in CMSSW_10_6_X)
FWLITE_PY=""
for cand in python python3; do
  if command -v "${cand}" >/dev/null 2>&1; then
    if "${cand}" -c "import ROOT; from DataFormats.FWLite import Events" >/dev/null 2>&1; then
      FWLITE_PY="${cand}"
      break
    fi
  fi
done
if [[ -z "${FWLITE_PY}" ]]; then
  echo "[ERROR] Could not find Python with DataFormats.FWLite."
  exit 1
fi

CAMPAIGN_DIR="${WORK_DIR}/cms_campaign_${MODE}_${SIM_MODE}"
mkdir -p "${CAMPAIGN_DIR}"

resolve_cmssw_root() {
  local expected="$1"
  local nev="$2"
  local dir="$3"
  if [[ -f "${expected}" ]]; then
    echo "${expected}"
    return 0
  fi
  local alt="${expected%.root}_numEvent${nev}.root"
  if [[ -f "${alt}" ]]; then
    echo "${alt}"
    return 0
  fi
  ls -t "${dir}"/*.root 2>/dev/null | head -n 1 || true
}

run_one_signal() {
  local sample="$1"
  local nev="$2"
  local sdir="${CAMPAIGN_DIR}/sig_${sample}"
  mkdir -p "${sdir}"
  cd "${sdir}"

  echo ""
  echo "================================================================="
  echo "[SIGNAL] Sample=${sample} | Events=${nev} | SIM_MODE=${SIM_MODE}"
  echo "================================================================="
  local t0
  t0="$(date +%s)"

  local frag_rel="Configuration/GenProduction/python/${sample}_cfi.py"
  if [[ ! -f "${CMSSW_BASE}/src/${frag_rel}" ]]; then
    "${FWLITE_PY}" "${SCRIPT_DIR}/make_pythia8_fragment.py" \
      --sample "${sample}" \
      --out "${CMSSW_BASE}/src/${frag_rel}"
    (cd "${CMSSW_BASE}/src" && scram b -j1 Configuration/GenProduction >/dev/null 2>&1 || true)
  fi

  if [[ "${SIM_MODE}" == "fastsim" ]]; then
    cmsDriver.py "${frag_rel}" \
      --python_filename step_fastsim_miniaod_cfg.py \
      --eventcontent MINIAODSIM \
      --datatier MINIAODSIM \
      --fileout file:step3_miniaod.root \
      --conditions 106X_mcRun2_asymptotic_v17 \
      --beamspot Realistic25ns13TeV2016Collision \
      --step GEN,SIM,RECOBEFMIX,DIGI,L1,DIGI2RAW,RECO,PAT \
      --fast \
      --era Run2_2016,fastSim \
      --nThreads "${NPROC}" \
      --mc --no_exec -n "${nev}"
    cmsRun step_fastsim_miniaod_cfg.py 2>&1 | tee "${sdir}/sim.log"
  else
    # Real Geant4 FullSim (NoPileUp, skips HLT) for accurate crystal-level ECAL U5x5 & GSF/KF tracking!
    cmsDriver.py "${frag_rel}" \
      --python_filename step1_gensim_cfg.py \
      --eventcontent RAWSIM \
      --datatier GEN-SIM \
      --fileout file:step1_gensim.root \
      --conditions 106X_mcRun2_asymptotic_v17 \
      --beamspot Realistic25ns13TeV2016Collision \
      --step GEN,SIM \
      --geometry DB:Extended \
      --era Run2_2016 \
      --nThreads "${NPROC}" \
      --mc --no_exec -n "${nev}"
    cmsRun step1_gensim_cfg.py 2>&1 | tee "${sdir}/step1_gensim.log"

    cmsDriver.py step2 \
      --python_filename step2_digi_cfg.py \
      --eventcontent RAWSIM \
      --datatier GEN-SIM-RAW \
      --filein file:step1_gensim.root \
      --fileout file:step2_digi.root \
      --conditions 106X_mcRun2_asymptotic_v17 \
      --step DIGI,L1,DIGI2RAW \
      --geometry DB:Extended \
      --era Run2_2016 \
      --nThreads "${NPROC}" \
      --mc --no_exec -n -1
    cmsRun step2_digi_cfg.py 2>&1 | tee "${sdir}/step2_digi.log"
    [[ "${KEEP_ROOT}" == "1" ]] || rm -f "${sdir}/step1_gensim.root"

    cmsDriver.py step3 \
      --python_filename step3_miniaod_cfg.py \
      --eventcontent MINIAODSIM \
      --datatier MINIAODSIM \
      --filein file:step2_digi.root \
      --fileout file:step3_miniaod.root \
      --conditions 106X_mcRun2_asymptotic_v17 \
      --step RAW2DIGI,L1Reco,RECO,RECOSIM,EI,PAT \
      --geometry DB:Extended \
      --era Run2_2016 \
      --runUnscheduled \
      --nThreads "${NPROC}" \
      --mc --no_exec -n -1
    cmsRun step3_miniaod_cfg.py 2>&1 | tee "${sdir}/step3_miniaod.log"
    [[ "${KEEP_ROOT}" == "1" ]] || rm -f "${sdir}/step2_digi.root"
  fi

  # Step 4: Run exact published ZprimeTo4l MergedLeptonID + ModifiedHEEP + VID (1 thread for third-party thread safety; ~160 evt/s)
  cmsRun "${SCRIPT_DIR}/run_cms_merged_id_cfg.py" \
    inputFile="file:${sdir}/step3_miniaod.root" \
    outputFile="${sdir}/merged_id_${sample}.root" \
    maxEvents=-1 \
    nThreads=1 2>&1 | tee "${sdir}/step4_merged_id.log"

  local merged_root
  merged_root="$(resolve_cmssw_root "${sdir}/merged_id_${sample}.root" "-1" "${sdir}")"
  # Ensure we didn't accidentally pick step3_miniaod.root
  if [[ "${merged_root}" == *"step3_miniaod.root" ]]; then
    merged_root="$(ls -t "${sdir}"/merged_id_*.root 2>/dev/null | head -n 1 || true)"
  fi

  # Step 5: Extract compact 5-method CSV + summary JSON
  "${FWLITE_PY}" "${SCRIPT_DIR}/extract_cms_five_methods.py" \
    --input "${merged_root}" \
    --mode signal \
    --sample-tag "${sample}" \
    --pt-min 20.0 \
    --out-csv "${CAMPAIGN_DIR}/cms_sig_${sample}.csv" \
    --out-json "${CAMPAIGN_DIR}/cms_sig_${sample}_summary.json"

  if [[ "${KEEP_ROOT}" != "1" ]]; then
    rm -f "${sdir}/step3_miniaod.root" "${sdir}"/merged_id_*.root
  fi
  local t1
  t1="$(date +%s)"
  echo "[OK] Finished signal ${sample} (${nev} events) in $((t1 - t0))s"
}

run_one_bkg() {
  local tag="$1"
  local species="$2"
  local uri="$3"
  local nev="$4"
  local ptmin="$5"
  local bdir="${CAMPAIGN_DIR}/bkg_${tag}"
  mkdir -p "${bdir}"
  cd "${bdir}"

  echo ""
  echo "================================================================="
  echo "[BKG] Tag=${tag} | Species=${species} | Events=${nev}"
  echo "================================================================="
  local t0
  t0="$(date +%s)"

  cmsRun "${SCRIPT_DIR}/run_cms_merged_id_cfg.py" \
    inputFile="${uri}" \
    outputFile="${bdir}/merged_id_${tag}.root" \
    maxEvents="${nev}" \
    nThreads=1 2>&1 | tee "${bdir}/cmsrun_${tag}.log"

  local merged_root
  merged_root="$(resolve_cmssw_root "${bdir}/merged_id_${tag}.root" "${nev}" "${bdir}")"

  "${FWLITE_PY}" "${SCRIPT_DIR}/extract_cms_five_methods.py" \
    --input "${merged_root}" \
    --mode bkg \
    --sample-tag "${tag}" \
    --species "${species}" \
    --pt-min "${ptmin}" \
    --out-csv "${CAMPAIGN_DIR}/cms_bkg_${tag}.csv" \
    --out-json "${CAMPAIGN_DIR}/cms_bkg_${tag}_summary.json"

  if [[ "${KEEP_ROOT}" != "1" ]]; then
    rm -f "${bdir}"/merged_id_*.root
  fi
  local t1
  t1="$(date +%s)"
  echo "[OK] Finished background ${tag} (${nev} events) in $((t1 - t0))s"
}

# Verified CERN Open Data CMS 2016 UL MiniAODSIM background URIs (GlobalTag: 106X_mcRun2_asymptotic_v17)
URI_WJETS_HT600="root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/WJetsToLNu_HT-600To800_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/120000/072ABE48-D387-3A4F-AEC8-202E79563E53.root"
URI_QCD_HT500="root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/QCD_HT500to700_TuneCP5_PSWeights_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/2540000/01E46CD8-6C9E-8E4B-8025-736AB18C67AF.root"
URI_GJETS_HT600="root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/GJets_HT-600ToInf_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/40000/0040FD43-0215-1244-B78A-758FAF9AE6AA.root"

if [[ "${MODE}" == "smoke" ]]; then
  run_one_signal "mX750_mY10" 20
  run_one_signal "Zee_pT400" 20
  run_one_bkg "wjets_ht600_smoke" "single_electron" "${URI_WJETS_HT600}" 200 20.0
fi

if [[ "${MODE}" == "bkg" ]] || [[ "${MODE}" == "all" ]]; then
  run_one_bkg "wjets_ht600to800" "single_electron" "${URI_WJETS_HT600}" "${N_BKG_WJETS}" 20.0
  run_one_bkg "qcd_ht500to700" "qcd_jet" "${URI_QCD_HT500}" "${N_BKG_QCD}" 50.0
  run_one_bkg "gjets_ht600toInf" "prompt_photon" "${URI_GJETS_HT600}" "${N_BKG_GJETS}" 50.0
fi

if [[ "${MODE}" == "signal" ]] || [[ "${MODE}" == "all" ]]; then
  if [[ -n "${SAMPLES}" ]]; then
    for sp in ${SAMPLES}; do
      if [[ "${sp}" == "Zee_pT400" ]]; then
        run_one_signal "${sp}" "${N_ZEE400_EVENTS}"
      elif [[ "${sp}" == "Zee_pT800" ]]; then
        run_one_signal "${sp}" "${N_ZEE800_EVENTS}"
      else
        run_one_signal "${sp}" "${N_SIG_EVENTS}"
      fi
    done
  else
    for sp in mX250_mY1 mX250_mY10 mX750_mY1 mX750_mY10 mX2000_mY1 mX2000_mY10; do
      run_one_signal "${sp}" "${N_SIG_EVENTS}"
    done
    run_one_signal "Zee_pT400" "${N_ZEE400_EVENTS}"
    run_one_signal "Zee_pT800" "${N_ZEE800_EVENTS}"
  fi
fi

# Package all compact CSVs, summary JSONs, and final logs into a single shareable zip
ZIP_TAG="${MODE}_${SIM_MODE}"
if [[ -n "${SAMPLES}" ]]; then
  ZIP_TAG="${ZIP_TAG}_$(echo "${SAMPLES}" | tr ' ' '_')"
fi
ZIP_PATH="${CAMPAIGN_DIR}/cms_campaign_${ZIP_TAG}.zip"
"${FWLITE_PY}" - "${ZIP_PATH}" "${CAMPAIGN_DIR}" <<'PYEOF'
import os, sys, zipfile
zip_path = sys.argv[1]
cdir = sys.argv[2]
with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for root, _, files in os.walk(cdir):
        for fn in sorted(files):
            if fn.endswith((".csv", ".json", ".log")):
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, cdir)
                zf.write(full, arcname=rel)
print("[INFO] Created campaign archive: %s (%d bytes)" % (zip_path, os.path.getsize(zip_path)))
PYEOF

echo ""
echo "[DONE] CMS campaign MODE=${MODE} SIM_MODE=${SIM_MODE} finished!"
echo "       Please share back this single compact zip file:"
echo "         ${ZIP_PATH}"
