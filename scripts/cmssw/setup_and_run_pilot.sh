#!/usr/bin/env bash
# Turnkey Phase 2 setup & pilot/high-stat run script for Linux x86_64 (ICEPP / CVMFS / Apptainer / Docker).
# Target: CMSSW_10_6_39 (first choice on CVMFS) or CMSSW_10_6_30 (CERN Open Data container)
#         + SanghyunKo/ZprimeTo4l at pinned commit 60cf035c16e40d2477dbca5541b693a57da34ead
#
# Usage (from repository root on ICEPP or any Linux x86_64 host):
#   bash scripts/cmssw/setup_and_run_pilot.sh
#
# Recommended high-ET / high-stat run (reuses existing CMSSW build if WORK_DIR is the same):
#   WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot \
#   SAMPLE=wjets_ht600to800 \
#   MAX_EVENTS=30000 \
#   bash scripts/cmssw/setup_and_run_pilot.sh
#
# Optional environment variables:
#   CMSSW_VER=CMSSW_10_6_39           # CMSSW release (default: CMSSW_10_6_39)
#   WORK_DIR=...                      # Build/run directory (keep outside git repo!)
#   SAMPLE=wjets_inclusive            # Preset: wjets_inclusive | wjets_ht400to600 | wjets_ht600to800
#   INPUT_FILE=root://...             # Custom XRootD/local MiniAODSIM file (overrides SAMPLE)
#   MAX_EVENTS=500                    # Number of events (e.g. 500, 20000, 30000, -1 for all)
#   RUN_TAG=...                       # Output subdirectory/zip suffix (default: ${SAMPLE}_${MAX_EVENTS})
#   NPROC=4                           # Build parallelism (default: min(nproc, 8))
set -euo pipefail

CMSSW_VER="${CMSSW_VER:-CMSSW_10_6_39}"
ZPRIME_COMMIT="60cf035c16e40d2477dbca5541b693a57da34ead"
SAMPLE="${SAMPLE:-wjets_inclusive}"
MAX_EVENTS="${MAX_EVENTS:-500}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
WORK_DIR="${WORK_DIR:-${REPO_ROOT}/../cmssw_pilot_work}"
NPROC="${NPROC:-$(nproc 2>/dev/null || echo 4)}"
if (( NPROC > 8 )); then NPROC=8; fi

# Preset CERN Open Data CMS 2016 UL MiniAODSIM files (GlobalTag: 106X_mcRun2_asymptotic_v17)
if [[ -z "${INPUT_FILE:-}" ]]; then
  case "${SAMPLE}" in
    wjets_inclusive)
      # recid=69746 (91,035 events in file)
      INPUT_FILE="root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/120000/00906840-208D-8945-AA2E-4269431269C9.root"
      ;;
    wjets_ht400to600)
      # recid=69728 (45,750 events in file)
      INPUT_FILE="root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/WJetsToLNu_HT-400To600_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/120000/111257DF-1CBD-924F-8126-C3A9EEC02ACF.root"
      ;;
    wjets_ht600to800)
      # recid=69730 (46,247 events in file)
      INPUT_FILE="root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/WJetsToLNu_HT-600To800_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/120000/072ABE48-D387-3A4F-AEC8-202E79563E53.root"
      ;;
    *)
      echo "[ERROR] Unknown SAMPLE='${SAMPLE}'. Use wjets_inclusive | wjets_ht400to600 | wjets_ht600to800 or set INPUT_FILE."
      exit 1
      ;;
  esac
fi

RUN_TAG="${RUN_TAG:-${SAMPLE}_${MAX_EVENTS}}"

echo "[INFO] Host: $(hostname) | Arch: $(uname -m) | SAMPLE=${SAMPLE} | MAX_EVENTS=${MAX_EVENTS}"
if [[ "$(uname -m)" != "x86_64" ]]; then
  echo "[ERROR] CMSSW_10_6_39 requires x86_64 Linux (or x86_64 container)."
  exit 1
fi

# Auto-reexec inside SLC7 container if running on EL8/EL9 host with CVMFS cmssw-el7
if [[ -z "${IN_CMSSW_EL7_WRAPPER:-}" ]] && [[ -f /etc/os-release ]]; then
  if ! grep -qiE 'VERSION_ID="?7' /etc/os-release; then
    if [[ -x /cvmfs/cms.cern.ch/common/cmssw-el7 ]]; then
      echo "[INFO] Non-EL7 host detected; re-launching inside /cvmfs/cms.cern.ch/common/cmssw-el7 ..."
      exec env \
        IN_CMSSW_EL7_WRAPPER=1 \
        CMSSW_VER="${CMSSW_VER}" \
        WORK_DIR="${WORK_DIR}" \
        SAMPLE="${SAMPLE}" \
        INPUT_FILE="${INPUT_FILE}" \
        MAX_EVENTS="${MAX_EVENTS}" \
        RUN_TAG="${RUN_TAG}" \
        NPROC="${NPROC}" \
        /cvmfs/cms.cern.ch/common/cmssw-el7 -- \
        bash "${SCRIPT_DIR}/setup_and_run_pilot.sh"
    elif command -v apptainer >/dev/null 2>&1 || command -v singularity >/dev/null 2>&1; then
      CTR_BIN="$(command -v apptainer || command -v singularity)"
      if [[ -d /cvmfs/unpacked.cern.ch/registry.hub.docker.com/cmssw/el7:x86_64 ]]; then
        echo "[INFO] Non-EL7 host detected; re-launching inside CVMFS unpacked el7 via ${CTR_BIN} ..."
        exec env \
          IN_CMSSW_EL7_WRAPPER=1 \
          CMSSW_VER="${CMSSW_VER}" \
          WORK_DIR="${WORK_DIR}" \
          SAMPLE="${SAMPLE}" \
          INPUT_FILE="${INPUT_FILE}" \
          MAX_EVENTS="${MAX_EVENTS}" \
          RUN_TAG="${RUN_TAG}" \
          NPROC="${NPROC}" \
          "${CTR_BIN}" exec -B /cvmfs -B "${REPO_ROOT}" -B "$(dirname "${WORK_DIR}")" \
          /cvmfs/unpacked.cern.ch/registry.hub.docker.com/cmssw/el7:x86_64 \
          bash "${SCRIPT_DIR}/setup_and_run_pilot.sh"
      else
        echo "[WARN] Non-EL7 host without /cvmfs/cms.cern.ch/common/cmssw-el7."
        echo "       Please launch CERN Open Data SLC7 container first:"
        echo "       ${CTR_BIN} exec docker://cmsopendata/cmssw_10_6_30-slc7_amd64_gcc700:latest bash scripts/cmssw/setup_and_run_pilot.sh"
        exit 1
      fi
    fi
  fi
fi

# Source CMS environment if CVMFS is available
if [[ -f /cvmfs/cms.cern.ch/cmsset_default.sh ]]; then
  export SCRAM_ARCH=slc7_amd64_gcc700
  # shellcheck disable=SC1091
  source /cvmfs/cms.cern.ch/cmsset_default.sh
elif [[ -f /opt/cms/cmsset_default.sh ]]; then
  # CERN Open Data container path
  # shellcheck disable=SC1091
  source /opt/cms/cmsset_default.sh
fi

if ! command -v scram >/dev/null 2>&1; then
  echo "[ERROR] 'scram' not found. Ensure /cvmfs/cms.cern.ch is mounted or run inside cmsopendata/cmssw_10_6_30-slc7_amd64_gcc700."
  exit 1
fi

mkdir -p "${WORK_DIR}"
cd "${WORK_DIR}"

if [[ -n "${CMSSW_BASE:-}" ]] && [[ -d "${CMSSW_BASE}/src" ]]; then
  echo "[INFO] Using pre-existing CMSSW_BASE=${CMSSW_BASE}"
  cd "${CMSSW_BASE}/src"
else
  if [[ ! -d "${CMSSW_VER}" ]]; then
    echo "[INFO] Creating ${CMSSW_VER} (SCRAM_ARCH=${SCRAM_ARCH:-slc7_amd64_gcc700}) in ${WORK_DIR}..."
    scram project CMSSW "${CMSSW_VER}"
  fi
  cd "${CMSSW_VER}/src"
fi
eval "$(scramv1 runtime -sh)"
echo "[INFO] Active CMSSW_VERSION=${CMSSW_VERSION} | CMSSW_BASE=${CMSSW_BASE}"

# 1. Checkout SanghyunKo/ZprimeTo4l at pinned commit (HTTPS, no SSH key needed)
if [[ ! -d ZprimeTo4l ]]; then
  git clone https://github.com/SanghyunKo/ZprimeTo4l.git ZprimeTo4l
fi
git -C ZprimeTo4l checkout "${ZPRIME_COMMIT}"

# 2. Required Egamma packages (HTTPS public clones)
if [[ ! -d EgammaAnalysis/ElectronTools/data ]]; then
  mkdir -p EgammaAnalysis/ElectronTools
  git clone -b ULSSfiles_correctScaleSysMC \
    https://github.com/jainshilpi/EgammaAnalysis-ElectronTools.git \
    EgammaAnalysis/ElectronTools/data
fi
if [[ ! -d EgammaUser/EgammaPostRecoTools ]]; then
  mkdir -p EgammaUser
  git clone https://github.com/cms-egamma/EgammaPostRecoTools.git \
    EgammaUser/EgammaPostRecoTools
fi

# 3. Build only the packages needed for MergedLepton + ModifiedHEEP
echo "[INFO] Building ZprimeTo4l/ModifiedHEEP and ZprimeTo4l/MergedLepton with -j${NPROC} ..."
scram b -j"${NPROC}" ZprimeTo4l/ModifiedHEEP ZprimeTo4l/MergedLepton

# 4. Run cmsRun on verified CMS 2016 UL MiniAODSIM (anonymous XRootD)
OUT_DIR="${WORK_DIR}/pilot_output_${RUN_TAG}"
mkdir -p "${OUT_DIR}"
cd "${OUT_DIR}"

OUT_ROOT="${OUT_DIR}/pilot_merged_id_${RUN_TAG}.root"
echo "[INFO] Running cmsRun (${MAX_EVENTS} events) on ${INPUT_FILE} ..."
cmsRun "${SCRIPT_DIR}/run_pilot_miniaod_cfg.py" \
  inputFile="${INPUT_FILE}" \
  maxEvents="${MAX_EVENTS}" \
  outputFile="${OUT_ROOT}" 2>&1 | tee "${OUT_DIR}/pilot_cmsrun.log"

# VarParsing("analysis") appends _numEvent<N> to outputFile when maxEvents > 0
ACTUAL_ROOT="${OUT_ROOT}"
if [[ ! -f "${ACTUAL_ROOT}" ]]; then
  ALT_ROOT="${OUT_ROOT%.root}_numEvent${MAX_EVENTS}.root"
  if [[ -f "${ALT_ROOT}" ]]; then
    ACTUAL_ROOT="${ALT_ROOT}"
  else
    ACTUAL_ROOT="$(ls -t "${OUT_DIR}"/*.root 2>/dev/null | head -n 1 || true)"
  fi
fi
if [[ -z "${ACTUAL_ROOT}" ]] || [[ ! -f "${ACTUAL_ROOT}" ]]; then
  echo "[ERROR] Could not locate cmsRun output ROOT file in ${OUT_DIR}"
  exit 1
fi
echo "[INFO] Using cmsRun output ROOT file: ${ACTUAL_ROOT}"

# 5. Inspect output with FWLite and produce compact shareable JSON + CSV
# Note: CMSSW_10_6_X FWLite uses Python 2.7 ('python') by default; auto-detect working interpreter.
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
  echo "[ERROR] Neither 'python' nor 'python3' could import DataFormats.FWLite."
  exit 1
fi

echo "[INFO] Summarizing output with ${FWLITE_PY} inspect_pilot_output.py ..."
"${FWLITE_PY}" "${SCRIPT_DIR}/inspect_pilot_output.py" \
  --input "${ACTUAL_ROOT}" \
  --out-json "${OUT_DIR}/pilot_summary.json" \
  --out-csv "${OUT_DIR}/pilot_electrons.csv"

# 6. Package the 3 lightweight shareable files into a single zip archive
ZIP_PATH="${OUT_DIR}/dielectron_${RUN_TAG}.zip"
"${FWLITE_PY}" - "${ZIP_PATH}" "${OUT_DIR}" <<'PYEOF'
import os, sys, zipfile
zip_path = sys.argv[1]
out_dir = sys.argv[2]
with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for name in ("pilot_summary.json", "pilot_electrons.csv", "pilot_cmsrun.log"):
        p = os.path.join(out_dir, name)
        if os.path.exists(p):
            zf.write(p, arcname=name)
print("[INFO] Created archive: %s (%d bytes)" % (zip_path, os.path.getsize(zip_path)))
PYEOF

echo ""
echo "[DONE] Run '${RUN_TAG}' completed successfully!"
echo "       Please share back this single compact zip file:"
echo "         ${ZIP_PATH}"
