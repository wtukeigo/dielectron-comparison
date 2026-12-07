"""CMSSW cmsRun pilot configuration for Phase 2 verification of CMS Merged Electron ID.

Reads verified CERN Open Data CMS 2016 UL MiniAODSIM (e.g. WJetsToLNu inclusive
recid=69746 or WJetsToLNu_HT-600To800 recid=69730, GlobalTag 106X_mcRun2_asymptotic_v17)
over XRootD and runs:
  1. ModifiedHEEPIDValueMapProducer (primary/secondary track selection + U_{5x5} & modified matching)
  2. ModifiedEcalRecHitIsolationScone
  3. MergedLeptonIDProducer (20UL16 XML + CSV inference for HasTrk & NoneEt2)
  4. EgammaPostRecoTools VID (HEEPV70, modifiedHeepElectronID, mvaMergedElectron_20UL16)
"""

import FWCore.ParameterSet.Config as cms
from FWCore.ParameterSet.VarParsing import VarParsing

options = VarParsing("analysis")
options.register(
    "inputFile",
    "root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/"
    "WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/"
    "106X_mcRun2_asymptotic_v17-v1/120000/"
    "00906840-208D-8945-AA2E-4269431269C9.root",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "Input CMS MiniAODSIM ROOT file (XRootD or local)",
)
options.register(
    "globalTag",
    "106X_mcRun2_asymptotic_v17",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "CMS GlobalTag matching the MiniAODSIM campaign",
)
options.register(
    "outputFile",
    "pilot_merged_id_wjets.root",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "Output EDM ROOT file",
)
options.maxEvents = 500
options.parseArguments()

process = cms.Process("MergedIDPilot")

process.load("Configuration.StandardSequences.EndOfProcess_cff")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.FwkReport.reportEvery = (
    1000 if (options.maxEvents < 0 or options.maxEvents >= 5000) else 100
)

process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(options.maxEvents))

process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(options.inputFile),
)

process.load("Configuration.Geometry.GeometryRecoDB_cff")
process.load("Configuration.StandardSequences.MagneticField_cff")
process.load("Configuration.StandardSequences.FrontierConditions_GlobalTag_condDBv2_cff")
process.GlobalTag.globaltag = cms.string(options.globalTag)

process.load("TrackingTools.TransientTrack.TransientTrackBuilder_cfi")
process.load("RecoLocalCalo.EcalRecAlgos.EcalSeverityLevelESProducer_cfi")
process.load("ZprimeTo4l.ModifiedHEEP.ModifiedHEEPIdVarValueMapProducer_cfi")
process.load("ZprimeTo4l.ModifiedHEEP.ModifiedEcalRecHitIsolationScone_cfi")
process.load("ZprimeTo4l.MergedLepton.MergedLeptonIDProducer_cfi")

runVIDmodules = [
    "RecoEgamma.ElectronIdentification.Identification.heepElectronID_HEEPV70_cff",
    "ZprimeTo4l.ModifiedHEEP.Identification.modifiedHeepElectronID_cff",
    "ZprimeTo4l.MergedLepton.Identification.mergedElectronID_20UL16_cff",
]

from RecoEgamma.EgammaTools.EgammaPostRecoTools import setupEgammaPostRecoSeq

setupEgammaPostRecoSeq(
    process,
    runEnergyCorrections=False,
    runVID=True,
    eleIDModules=runVIDmodules,
    phoIDModules=[],
    era="2016postVFP-UL",
)

process.out = cms.OutputModule(
    "PoolOutputModule",
    fileName=cms.untracked.string(options.outputFile),
    outputCommands=cms.untracked.vstring(
        "drop *",
        "keep patElectrons_slimmedElectrons__*",
        "keep *_ModifiedHEEPIDVarValueMaps_*_*",
        "keep *_mergedLeptonIDProducer_*_*",
        "keep recoGenParticles_prunedGenParticles__*",
    ),
)

process.pilot_step = cms.Path(
    process.ModifiedHEEPIDVarValueMaps
    * process.ModifiedEcalRecHitIsolationScone
    * process.mergedLeptonIDProducer
    * process.egammaPostRecoSeq
)
process.out_step = cms.EndPath(process.out)
process.schedule = cms.Schedule(process.pilot_step, process.out_step)
