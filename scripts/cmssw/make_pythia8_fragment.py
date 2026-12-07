#!/usr/bin/env python
"""Generate CMSSW_10_6_39 Pythia8 TuneCP5 generator fragments for CMS signal MC.

Compatible with both Python 2.7 and Python 3.
Supported sample keys:
  - X -> YY -> 4e (exact 6 CMS PRD 114, 052004 Fig. 4 mass points):
      mX250_mY1, mX250_mY10, mX750_mY1, mX750_mY10, mX2000_mY1, mX2000_mY10
  - Boosted on-shell Z -> e+e- + jet (for high-pT Z / ATLAS 2023 comparison):
      Zee_pT400, Zee_pT800
"""

from __future__ import print_function

import argparse
import os
import sys

XYY_POINTS = {
    "mX250_mY1": (250.0, 1.0),
    "mX250_mY10": (250.0, 10.0),
    "mX750_mY1": (750.0, 1.0),
    "mX750_mY10": (750.0, 10.0),
    "mX2000_mY1": (2000.0, 1.0),
    "mX2000_mY10": (2000.0, 10.0),
}

ZEE_POINTS = {
    "Zee_pT400": 400.0,
    "Zee_pT800": 800.0,
}

TEMPLATE_XYY = """import FWCore.ParameterSet.Config as cms
from Configuration.Generator.Pythia8CommonSettings_cfi import *
from Configuration.Generator.MCTunes2017.PythiaCP5Settings_cfi import *

generator = cms.EDFilter(
    "Pythia8GeneratorFilter",
    maxEventsToPrint=cms.untracked.int32(1),
    pythiaPylistVerbosity=cms.untracked.int32(1),
    filterEfficiency=cms.untracked.double(1.0),
    pythiaHepMCVerbosity=cms.untracked.bool(False),
    comEnergy=cms.double(13000.0),
    PythiaParameters=cms.PSet(
        pythia8CommonSettingsBlock,
        pythia8CP5SettingsBlock,
        processParameters=cms.vstring(
            "Higgs:useBSM = on",
            "HiggsBSM:gg2H2 = on",
            "35:m0 = {mX:.2f}",
            "35:mMin = {mX_min:.2f}",
            "35:mMax = {mX_max:.2f}",
            "35:mWidth = 0.01",
            "35:doForceWidth = true",
            "35:mayDecay = true",
            "35:onMode = off",
            "35:addChannel = 1 1.0 100 36 36",
            "36:m0 = {mY:.3f}",
            "36:mMin = {mY_min:.3f}",
            "36:mMax = {mY_max:.3f}",
            "36:mWidth = 0.001",
            "36:doForceWidth = true",
            "36:mayDecay = true",
            "36:onMode = off",
            "36:addChannel = 1 1.0 100 11 -11",
        ),
        parameterSets=cms.vstring(
            "pythia8CommonSettings",
            "pythia8CP5Settings",
            "processParameters",
        ),
    ),
)

ProductionFilterSequence = cms.Sequence(generator)
"""

TEMPLATE_ZEE = """import FWCore.ParameterSet.Config as cms
from Configuration.Generator.Pythia8CommonSettings_cfi import *
from Configuration.Generator.MCTunes2017.PythiaCP5Settings_cfi import *

generator = cms.EDFilter(
    "Pythia8GeneratorFilter",
    maxEventsToPrint=cms.untracked.int32(1),
    pythiaPylistVerbosity=cms.untracked.int32(1),
    filterEfficiency=cms.untracked.double(1.0),
    pythiaHepMCVerbosity=cms.untracked.bool(False),
    comEnergy=cms.double(13000.0),
    PythiaParameters=cms.PSet(
        pythia8CommonSettingsBlock,
        pythia8CP5SettingsBlock,
        processParameters=cms.vstring(
            "WeakBosonAndParton:qqbar2gmZg = on",
            "WeakBosonAndParton:qg2gmZq = on",
            "23:onMode = off",
            "23:onIfAny = 11",
            "23:mMin = 66.0",
            "23:mMax = 116.0",
            "PhaseSpace:pTHatMin = {pt_hat_min:.1f}",
        ),
        parameterSets=cms.vstring(
            "pythia8CommonSettings",
            "pythia8CP5Settings",
            "processParameters",
        ),
    ),
)

ProductionFilterSequence = cms.Sequence(generator)
"""


def main():
    parser = argparse.ArgumentParser(description="Write CMSSW Pythia8 signal fragment")
    parser.add_argument("--sample", required=True, help="Sample key (e.g. mX750_mY10, Zee_pT400)")
    parser.add_argument("--out", required=True, help="Output python fragment path")
    args = parser.parse_args()

    if args.sample in XYY_POINTS:
        mX, mY = XYY_POINTS[args.sample]
        content = TEMPLATE_XYY.format(
            mX=mX,
            mX_min=max(10.0, mX - 5.0),
            mX_max=mX + 5.0,
            mY=mY,
            mY_min=max(0.1, mY - 0.5),
            mY_max=mY + 0.5,
        )
    elif args.sample in ZEE_POINTS:
        content = TEMPLATE_ZEE.format(pt_hat_min=ZEE_POINTS[args.sample])
    else:
        valid = sorted(list(XYY_POINTS.keys()) + list(ZEE_POINTS.keys()))
        print("[ERROR] Unknown sample '%s'. Valid: %s" % (args.sample, ", ".join(valid)), file=sys.stderr)
        return 1

    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir)
    with open(args.out, "w") as f:
        f.write(content)
    print("[OK] Wrote Pythia8 fragment for %s -> %s" % (args.sample, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
