#!/usr/bin/env bash
# Turnkey Phase 2 setup & pilot run script for Linux x86_64 (ICEPP / CVMFS / Apptainer / Docker).
# Target: CMSSW_10_6_39 (first choice on CVMFS) or CMSSW_10_6_30 (CERN Open Data container)
#         + SanghyunKo/ZprimeTo4l at pinned commit 60cf035c16e40d2477dbca5541b693a57da34ead
#
# Usage (from repository root on ICEPP or any Linux x86_64 host):
#   bash scripts/cmssw/setup_and_run_pilot.sh
#
# Optional environment variables:
#   CMSSW_VER=CMSSW_10_6_39     # CMSSW release (default: CMSSW_10_6_39)
#   WORK_DIR=/tmp/$USER/cmssw   # Build/run directory (keep outside git repo!)
#   MAX_EVENTS=500              # Pilot event count (default: 500)
#   NPROC=4                     # Build parallelism (default: min(nproc, 8))
set -euo pipefail

CMSSW_VER="${CMSSW_VER:-CMSSW_10_6_39}"
ZPRIME_COMMIT="60cf035c16e40d2477dbca5541b693a57da34ead"
MAX_EVENTS="${MAX_EVENTS:-500}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
WORK_DIR="${WORK_DIR:-${REPO_ROOT}/../cmssw_pilot_work}"
NPROC="${NPROC:-$(nproc 2>/dev/null || echo 4)}"
if (( NPROC > 8 )); then NPROC=8; fi

echo "[INFO] Host: $(hostname) | Arch: $(uname -m)"
if [[ "$(uname -m)" != "x86_64" ]]; then
  echo "[ERROR] CMSSW_10_6_39 requires x86_64 Linux (or x86_64 container)."
  exit 1
fi

# Auto-reexec inside SLC7 container if running on EL8/EL9 host with CVMFS cmssw-el7
if [[ -z "${IN_CMSSW_EL7_WRAPPER:-}" ]] && [[ -f /etc/os-release ]]; then
  if ! grep -qiE 'VERSION_ID="?7' /etc/os-release; then
    if [[ -x /cvmfs/cms.cern.ch/common/cmssw-el7 ]]; then
      echo "[INFO] Non-EL7 host detected; re-launching inside /cvmfs/cms.cern.ch/common/cmssw-el7 ..."
      exec env IN_CMSSW_EL7_WRAPPER=1 /cvmfs/cms.cern.ch/common/cmssw-el7 -- \
        bash "${SCRIPT_DIR}/setup_and_run_pilot.sh"
    elif command -v apptainer >/dev/null 2>&1 || command -v singularity >/dev/null 2>&1; then
      CTR_BIN="$(command -v apptainer || command -v singularity)"
      if [[ -d /cvmfs/unpacked.cern.ch/registry.hub.docker.com/cmssw/el7:x86_64 ]]; then
        echo "[INFO] Non-EL7 host detected; re-launching inside CVMFS unpacked el7 via ${CTR_BIN} ..."
        exec env IN_CMSSW_EL7_WRAPPER=1 "${CTR_BIN}" exec -B /cvmfs -B "${REPO_ROOT}" -B "$(dirname "${WORK_DIR}")" \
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

# 4. Run Phase 2 pilot on verified CMS 2016 UL MiniAODSIM WJetsToLNu (recid=69746, anonymous XRootD)
OUT_DIR="${WORK_DIR}/pilot_output"
mkdir -p "${OUT_DIR}"
cd "${OUT_DIR}"

echo "[INFO] Running cmsRun pilot (${MAX_EVENTS} events) on CMS Open Data WJetsToLNu MiniAODSIM..."
cmsRun "${SCRIPT_DIR}/run_pilot_miniaod_cfg.py" \
  maxEvents="${MAX_EVENTS}" \
  outputFile="${OUT_DIR}/pilot_merged_id_wjets.root" 2>&1 | tee "${OUT_DIR}/pilot_cmsrun.log"

# 5. Inspect output with FWLite and produce compact shareable JSON + CSV
echo "[INFO] Summarizing pilot output with inspect_pilot_output.py ..."
python3 "${SCRIPT_DIR}/inspect_pilot_output.py" \
  --input "${OUT_DIR}/pilot_merged_id_wjets.root" \
  --out-json "${OUT_DIR}/pilot_summary.json" \
  --out-csv "${OUT_DIR}/pilot_electrons.csv"

echo ""
echo "[DONE] Pilot completed successfully!"
echo "       Please share back these compact files from ${OUT_DIR}:"
echo "         - pilot_summary.json"
echo "         - pilot_electrons.csv"
echo "         - pilot_cmsrun.log"
