"""CMSSW cmsRun configuration for full 5-method CMS evaluation (Signal & Background MiniAODSIM).

Runs the exact published SanghyunKo/ZprimeTo4l MergedLepton + ModifiedHEEP sequence plus
standard CMS electron IDs (HEEPV70, cutBasedElectronID-Fall17-94X-V2, modifiedHeepElectronID,
mvaMergedElectron_20UL16) on either:
  - Locally generated Geant4 FullSim signal MiniAODSIM (X -> YY -> 4e or boosted Z -> ee), OR
  - Official CERN Open Data CMS 2016 UL MiniAODSIM backgrounds (WJets, QCD, GJets) via XRootD.

Keeps compact EDM collections required by extract_cms_five_methods.py (including GSF/KF tracks,
AK4 slimmedJets, conversions, vertices, rho, and prunedGenParticles) while dropping bulky raw/PF trees.
"""

import FWCore.ParameterSet.Config as cms
from FWCore.ParameterSet.VarParsing import VarParsing

options = VarParsing("analysis")
options.register(
    "inputFile",
    "file:step3_miniaod.root",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "Input CMS MiniAODSIM ROOT file (file:... or root://...)",
)
options.register(
    "globalTag",
    "106X_mcRun2_asymptotic_v17",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "CMS GlobalTag matching RunIISummer20UL16",
)
options.register(
    "outputFile",
    "merged_id_output.root",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "Output compact EDM ROOT file",
)
options.register(
    "nThreads",
    1,
    VarParsing.multiplicity.singleton,
    VarParsing.varType.int,
    "Number of CMSSW threads",
)
options.maxEvents = -1
options.parseArguments()

process = cms.Process("MergedIDFiveMethod")

process.load("Configuration.StandardSequences.EndOfProcess_cff")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.FwkReport.reportEvery = (
    1000 if (options.maxEvents < 0 or options.maxEvents >= 5000) else 100
)

if options.nThreads > 1:
    process.options = cms.untracked.PSet(
        numberOfThreads=cms.untracked.uint32(options.nThreads),
        numberOfStreams=cms.untracked.uint32(0),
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
    "RecoEgamma.ElectronIdentification.Identification.cutBasedElectronID_Fall17_94X_V2_cff",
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
        "keep patPhotons_slimmedPhotons__*",
        "keep patJets_slimmedJets__*",
        "keep *_ModifiedHEEPIDVarValueMaps_*_*",
        "keep *_mergedLeptonIDProducer_*_*",
        "keep recoGsfTracks_reducedEgamma_reducedGsfTracks_*",
        "keep recoSuperClusters_reducedEgamma_reducedSuperClusters_*",
        "keep recoConversions_reducedEgamma_reducedConversions_*",
        "keep patPackedCandidates_packedPFCandidates__*",
        "keep patPackedCandidates_lostTracks__*",
        "keep recoVertexs_offlineSlimmedPrimaryVertices__*",
        "keep double_fixedGridRhoFastjetAll__*",
        "keep recoGenParticles_prunedGenParticles__*",
    ),
)

process.merged_step = cms.Path(
    process.ModifiedHEEPIDVarValueMaps
    * process.ModifiedEcalRecHitIsolationScone
    * process.mergedLeptonIDProducer
    * process.egammaPostRecoSeq
)
process.out_step = cms.EndPath(process.out)
process.schedule = cms.Schedule(process.merged_step, process.out_step)
