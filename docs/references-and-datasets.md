# 参考文献・公開コード・データセット出典一覧

最終更新: 2026-12-07

本ファイルは、本研究で直接照合・使用した一次文献、公開コード、学習済みモデル、および CERN Open Data 実ファイルの一覧とアクセス情報（DOI・コミットハッシュ・XRootD URI）を記録する。

---

## 1. 一次文献（全 6 論文を PDF 本文まで直接照合済み）

### CMS
1. **CMS 新手法（主論文・査読済）**
   - A. Hayrapetyan et al. (CMS Collaboration), *"Highly boosted dielectron identification in proton-proton collisions at $\sqrt{s} = 13\text{ TeV}$"*, *Phys. Rev. D* **114**, 052004 (2026).
   - DOI: `10.1103/hb72-vjj6` / arXiv: `2604.13320` / CMS-EGM-24-002.
   - 照合版: 出版版 PDF（2026年9月4日公開）。
2. **CMS 関連探索（査読済）**
   - A. Hayrapetyan et al. (CMS Collaboration), *"Search for Heavy Resonances Decaying into Four-Lepton Final States via Light Bosons in Proton-Proton Collisions at $\sqrt{s} = 13\text{ TeV}$"*, *Phys. Rev. Lett.* **137**, 231903 (2026).
   - DOI: `10.1103/vkyn-sp78` / arXiv: `2604.14236` / CMS-EXO-24-006.
   - 照合版: 出版版 PDF（2026年11月30日公開）。
3. **CMS 旧手法（低質量 Higgs Dalitz・査読済）**
   - V. Khachatryan et al. (CMS Collaboration), *"Search for a Higgs boson decaying into $\gamma^*\gamma \to \ell\ell\gamma$ with low dilepton mass in pp collisions at $\sqrt{s} = 8\text{ TeV}$"*, *Phys. Lett. B* **753**, 341–362 (2016).
   - DOI: `10.1016/j.physletb.2015.12.039` / arXiv: `1507.03031` / CMS-HIG-14-003.
4. **CMS 標準 Run 2 電子・光子再構成（補助参照・査読済）**
   - A. M. Sirunyan et al. (CMS Collaboration), *"Electron and photon reconstruction and identification with the CMS experiment at the CERN LHC"*, *JINST* **16**, P05014 (2021), arXiv: `2012.06888`.

### ATLAS
5. **ATLAS 低質量 merged dielectron（Run 2・査読済）**
   - G. Aad et al. (ATLAS Collaboration), *"Evidence for Higgs boson decays to a low-mass dilepton system and a photon in pp collisions at $\sqrt{s} = 13\text{ TeV}$ with the ATLAS detector"*, *Phys. Lett. B* **819**, 136412 (2021).
   - DOI: `10.1016/j.physletb.2021.136412` / arXiv: `2103.10322`.
6. **ATLAS 高運動量 $Z$ boson tagger（Run 2・査読済）**
   - G. Aad et al. (ATLAS Collaboration), *"A search for new resonances in multiple final states with a high transverse momentum $Z$ boson in $\sqrt{s} = 13\text{ TeV}$ pp collisions with the ATLAS detector"*, *JHEP* **06** (2023) 036.
   - DOI: `10.1007/JHEP06(2023)036` / arXiv: `2209.15345`（特に Section 4 および Appendix A.1）。
7. **ATLAS 2026 関連研究（Run 2+3 LightGBM・査読前プレプリント）**
   - ATLAS Collaboration, *"Measurement of the Higgs boson decay to a low-mass dilepton system and a photon in pp collisions at $\sqrt{s} = 13$ and $13.6\text{ TeV}$ with the ATLAS detector"*, CERN-EP-2026-223, arXiv: `2608.03369v1`（JHEP 投稿中）。

---

## 2. 公開コードおよび学習済みモデル

- **リポジトリ**: `https://github.com/SanghyunKo/ZprimeTo4l`
- **基準コミット**: `60cf035c16e40d2477dbca5541b693a57da34ead`（2026-12-07 チェックアウト確認済、`external/ZprimeTo4l/`）
- **監査対象ソースファイル**:
  - `MergedLepton/plugins/MergedLeptonIDProducer.cc`
  - `MergedLepton/src/MergedMvaEstimator.cc` & `MergedLepton/interface/MergedMvaEstimator.h`
  - `MergedLepton/src/MergedLeptonHelper.cc`
  - `MergedLepton/plugins/MergedEleSigAnalyzer.cc`, `MergedEleSigMvaInput.cc`, `MergedEleBkgMvaInput.cc`, `MergedLeptonIDJpsiAnalyzer.cc`
  - `MergedLepton/plugins/cuts/GsfEleDPtOverPtCut.cc`
  - `ModifiedHEEP/plugins/ModifiedHEEPIDValueMapProducer.cc`
  - `ModifiedHEEP/src/ModifiedDEtaInSeed.cc`, `ModifiedShowerShape.cc`, `ModifiedEleTkIsolFromCands.cc`
  - `ModifiedHEEP/python/ModifiedHEEPIdVarValueMapProducer_cfi.py`, `ModifiedElectronTrackIsolations_cfi.py`
  - `MergedLepton/python/xgbPreprocess.py`, `xgbVis.py`, `Identification/mergedElectronID_20UL*_cff.py`
  - `MergedLepton/test/xgbMergedEleTrainer.py`, `xgbMergedEleTrainerULall.py`, `xgboost2tmva.py`, `runMergedEleSigAnalyzer_cfg.py`, `runMergedAnalyzer_cfg.py`
- **学習済み公開モデル（8 XML + 8 CSV、全数検証済）**:
  - `MergedLepton/data/HasTrk_EB_20UL{16APV,16,17,18}.{xml,csv}`（Two-track BDT, 6 変数）
  - `MergedLepton/data/NoneEt2_EB_20UL{16APV,16,17,18}.{xml,csv}`（Single-track BDT, 5 変数）

---

## 3. CERN Open Data 公開データセット（XRootD 実アクセス確認済み）

| 実験 | Record ID | DOI | データセット名 / 内容 | フォーマット | 確認した実ファイル URI（EOSPublic XRootD） | 確認内容 |
|---|---|---|---|---|---|---|
| CMS | `69746` | `10.7483/OPENDATA.CMS.WI8U.D6RB` | `/WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/RunIISummer20UL16MiniAODv2-106X_mcRun2_asymptotic_v17-v1/MINIAODSIM` | MiniAODSIM | `root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/120000/00906840-208D-8945-AA2E-4269431269C9.root` | 91,035 events; 必須 19 product 全存在確認済 |
| ATLAS | `80012` | `10.7483/OPENDATA.ATLAS.Z2J9.709J` | `mc20_13TeV_MC_PowhegPythia8EvtGen_NNLOPS_nnlo_30_ggH125_gamstargam` ($H\to\gamma^*\gamma\to\ell\ell\gamma$ 信号 MC) | `DAOD_PHYSLITE` | `root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.38191334._000001.pool.root.1` | 50,000 events; 1,431 ブランチ検査・実事象読出確認済 |
| ATLAS | `80010` | `10.7483/OPENDATA.ATLAS.K5SU.X65Y` | `mc20_13TeV_MC_Sh_2211_Wenu_maxHTpTV2_CVetoBVeto` ($W\to e\nu$ 単独電子背景 MC) | `DAOD_PHYSLITE` | `root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37621631._000001.pool.root.1` | 単独電子背景評価用 |
| ATLAS | `80010` | `10.7483/OPENDATA.ATLAS.K5SU.X65Y` | `mc20_13TeV_MC_Sh_2211_Zee_maxHTpTV2_CVetoBVeto` ($Z\to e^+e^-$ 単独電子背景 MC) | `DAOD_PHYSLITE` | `root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.37621317._000001.pool.root.1` | 単独電子背景評価用 |

- **補助的に確認した CMS 2016 UL MiniAODSIM レコード（信号候補調査）**:
  - `recid=72745` (`WZTo3LNu_mllmin01`, $m_{\ell\ell} > 0.1$ GeV), `recid=68734` (`VBF_HToZZTo2L2Nu_M1000`), `recid=40248/40244` (`HAHMHToAA_AToGG_MA-1GeV/10GeV`, ただし $A\to\gamma\gamma$ であり $4e$ ではない), `recid=40262/42114/33280` ($B\to J/\psi X$, 主に $\mu\mu$ フィルタ)。論文と同一の $X\to YY\to 4e$ ($m_X=250,750,2000$, $m_Y=1,10$ GeV) の MiniAODSIM は CERN Open Data に未公開。
