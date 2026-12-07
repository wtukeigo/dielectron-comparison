# Phase 1 実現可能性調査レポート（Feasibility Report）

最終更新: 2026-12-07  
調査環境: Apple Silicon macOS (arm64, RAM 16 GB, Python 3.12.16 + ROOT 6.40.04; Docker/Podman/Colima/Apptainer 未導入)

本レポートは、CMS の近接電子対（merged dielectron）識別論文（*Phys. Rev. D* **114**, 052004 (2026), DOI `10.1103/hb72-vjj6`, arXiv:2604.13320）を中心に、関連 6 論文・公開コード `SanghyunKo/ZprimeTo4l`（基準コミット `60cf035c16e40d2477dbca5541b693a57da34ead`）・CMS Open Data MiniAODSIM 実ファイル・ATLAS Open Data `DAOD_PHYSLITE` 実ファイルを直接確認した結果に基づく実現可能性評価である。

---

## 1. 手法別 実現可能性サマリー（分類）

| # | 手法・論文 | ソースコード公開 | 学習済みモデル公開 | 公開データ適合性 | 実行環境・外部依存 | 総合分類 |
|---|---|---|---|---|---|---|
| 1 | **CMS 新手法** (PRD 114, 052004 (2026) / arXiv:2604.13320) & 関連 4ℓ 探索 (PRL 137, 231903 (2026) / arXiv:2604.14236) | **公開** (`SanghyunKo/ZprimeTo4l`, コミット `60cf035c`) | **公開**（Run 2 全 4 UL era の `HasTrk`/`NoneEt2` XML 8本 + 正規化 CSV 8本） | CMS 2016 UL MiniAODSIM に必要 product **19/19 完備**（背景 MC 公開あり；$X\to YY\to 4e$ 信号 MiniAODSIM は未公開、要自前生成または代替） | **Linux x86_64 + CMSSW_10_6_39**（または Open Data 公式 `CMSSW_10_6_30` コンテナ）。XML+CSV 推論単体は macOS Python/ROOT TMVA で完全動作 | **公開実装による再現**（Linux x86_64 CMSSW 導入時）／**部分再現**（ローカル macOS arm64 単体：XML+CSV 推論は完全再現、MiniAOD 変数抽出は未実行） |
| 2 | **CMS 標準電子再構成 & HEEP / Cut-based ID** (JINST 16, P05014 (2021) / arXiv:2012.06888) | **公開** (CMSSW 標準 `RecoEgamma`, `heepElectronID_HEEPV70_cff`) | **公開** (CMSSW VID / GBRForest) | CMS 2016 UL MiniAODSIM に完全搭載 | Linux x86_64 + CMSSW | **公開実装による再現**（Linux x86_64 CMSSW 環境） |
| 3 | **旧 CMS 手法（2016 Higgs Dalitz）** (PLB 753 (2016) 341 / arXiv:1507.03031, CMS-HIG-14-003) | **非公開**（論文 §3–5 に事前選別と入力の概念記述のみ） | **非公開**（学習済み MVA 重み・変数リスト詳細・WP 未公開） | 8 TeV Run 1 向けだが、事前選別条件（1 SC + 2 GSF tracks, $E_T>30$ GeV, $|\eta|<1.44$, $p_{T,1}+p_{T,2}>44$ GeV, pixel missing hits $\le 1$, $m_{ee}<1.5$ GeV）は MiniAOD 上で再現可能 | 事前選別のみなら CMSSW 上で実装可能 | **近似実装（Legacy CMS-like preselection）**（旧 MVA 自体は再現不能。旧手法そのものと呼称しない） |
| 4 | **ATLAS 低質量 merged $ee$（2021 Run 2）** (PLB 819 (2021) 136412 / arXiv:2103.10322) | **非公開**（CERN GitLab 内部） | **非公開**（MVA 重み・入力変数全一覧・WP 閾値未公開） | ATLAS `DAOD_PHYSLITE` に **`ggH125_gamstargam` 信号 MC 実ファイルあり**（50,000 events 確認済）だが、shower shape (`Reta`, `Rphi`, `weta2`, `Eratio`, `Rhad`, `wtots1`) と `eProbabilityHT` が欠落 | Python/ROOT (uproot/PyROOT) で `DAOD_PHYSLITE` 実ファイルを直接解析可能 | **部分再現（事前選別＋標準 LH 比較）／文献比較**（正式 MVA は実行不能） |
| 5 | **ATLAS 高 $p_T$ $Z\to ee$ tagger（2023 Run 2）** (JHEP 06 (2023) 036 / arXiv:2209.15345) | **非公開**（Appendix A.1 に 11 入力変数と事前選別を明記） | **非公開**（BDT 重み・$p_T$ 依存 $f_{\mathrm{EM}}$/BDT 閾値テーブル未公開） | `DAOD_PHYSLITE` に `AnalysisJets`（`pt, eta, phi, m, EMFrac, EnergyPerSampling, NumTrkPt500, GhostTrack, Width`）と `GSFTrackParticles`, `egammaClusters` は存在するが、jet constituent 数・PFO track 数や $p_T$ 依存閾値関数が欠落。かつ対象は $60<m_{ee}<120$ GeV, $p_T>450$ GeV の on-shell $Z$ | Python/ROOT で主要変数の代理計算・再学習実験は可能（ただし正式識別器ではない） | **近似実装／文献比較**（正式識別器の再現は実行不能） |
| 6 | **ATLAS 2026 低質量 merged $ee$（Run 2+3 LightGBM）** (arXiv:2608.03369v1, CERN-EP-2026-223) | **非公開** | **非公開**（LightGBM モデル未公開） | 2021 年版と同様、track–cluster pointing 変数の一部（$E/|\vec{p}_1+\vec{p}_2|$, $\Delta\eta/\Delta\phi$ at layer 2, $\Delta z_0$）は `DAOD_PHYSLITE` から構成可能だが、標準電子 shower shape 変数群が欠落 | Python/ROOT で pointing 変数＋事前選別の代理評価が可能 | **近似実装（pointing のみ）／文献比較**（正式 LightGBM は実行不能） |

---

## 2. 各手法の技術詳細（一次文献・公開コード照合済み）

### 2.1 CMS 新手法（PRD 114, 052004 (2026) / arXiv:2604.13320 & `SanghyunKo/ZprimeTo4l` @ `60cf035c`）

- **アーキテクチャ**: ECAL barrel（$|\eta_{\mathrm{SC}}|<1.4442$ 学習時 / $<1.5$ Producer 実装時）の標準 `slimmedElectrons` に対し、secondary track の有無で 2 カテゴリに排他分割し、別々の XGBoost 由来 Gradient BDT（TMVA XML / CMSSW `GBRForest` + sigmoid）を適用する。
- **Secondary track 選別**（`ModifiedEleTkIsolFromCands.cc` + `ModifiedElectronTrackIsolations_cfi.py`）:
  - 探索順: ① `reducedEgamma:reducedGsfTracks` から探索、なければ ② `packedPFCandidates`（電子 veto）・`lostTracks`（veto なし）・`lostTracks:eleTracks`（非電子 veto、ただし `pidVeto != NONE` で $|pdgId|=11,13$ を除外）の KF track から探索。
  - 共通条件: $p_T > 10\text{ GeV}$、`ΔR < 0.4`（vs. primary GSF track）、$|\Delta z| < 0.1\text{ cm}$（EB; EE は 0.5 cm）、valid hits $\ge 8$、pixel hits $\ge 1$。
  - KF track 追加条件: `trackHighPurity`、$H/(H+E) < 0.1/1.1$（すなわち $H/E < 0.1$）、`closestCtfTrackRef` との $\Delta R \ge 0.001$（重複防止）。
  - 曖昧性解消: `KalmanVertexFitter` による 2-track 頂点フィット確率 `TMath::Prob(chi2, ndof)` が最大の track を選択。
- **Two-track BDT (`HasTrk`) 入力 6 変数**（`MergedMvaEstimator.cc` の配列順）:
  1. `alphaCalo` ($\alpha_{5\times5}$): $U_{5\times5}$ の共分散行列（$\mathrm{cov}_{i\eta i\eta}, \mathrm{cov}_{i\eta i\phi}, \mathrm{cov}_{i\phi i\phi}$）の主軸角
  2. `union5x5covIeIe` ($\mathrm{cov}^{5\times5}_{i\eta i\eta}$): 結晶単位での $\eta$ 方向 log-weighted 分散
  3. `union5x5dEtaIn` ($\Delta\eta_{\mathrm{in}}^{5\times5}$): $U_{5\times5}$ log-weighted 重心と primary GSF track 到達点の $\Delta\eta$
  4. `union5x5dPhiIn` ($\Delta\phi_{\mathrm{in}}^{5\times5}$): 同 $\Delta\phi$
  5. `alphaTrack` ($\alpha_{\mathrm{track}}$): 2 本の track の ECAL 到達点を結ぶ直線と $\phi$ 軸の角 $\arcsin(\Delta\eta_{\mathrm{calo}}/\Delta R_{\mathrm{calo}})$
  6. `normalizedDParaIn` ($\Delta v/\Delta R$): $U_{5\times5}$ 重心の 2-track 連結方向射影を $\Delta R_{\mathrm{calo}}$ で規格化
- **Single-track BDT (`NoneEt2`) 入力 5 変数**（`MergedMvaEstimator.cc` の配列順）:
  1. `full5x5_sigIeIe` (`el->full5x5_sigmaIetaIeta()`)
  2. `full5x5_E1x5oE5x5` (`full5x5_e1x5 / full5x5_e5x5`)
  3. `dEtaInSeed` (`deltaEtaSeedClusterTrackAtVtx`)
  4. `dPhiIn` (`deltaPhiSuperClusterTrackAtVtx`)
  5. `EOverP` (`eSuperClusterOverP`)
  - 加えて `GsfEleDPtOverPtCut` により single-track のみ $\Delta p_T / p_T < 0.5$ を課す。学習時は $E_T^{5\times5} \ge 200\text{ GeV}$。
- **前処理・Working Point（全 4 UL era 確認済み）**:
  - `StandardScaler`（`MergedLepton/data/{HasTrk,NoneEt2}_EB_20UL*.csv` の 1 行目 mean・2 行目 std）で標準化し、`float` 配列を `GBRForest::GetResponse` へ渡し、$1/(1+e^{-\mathrm{raw}})$ を出力。
  - 単独電子背景効率 $\approx 10\%$ に対応する時代別 WP（`mergedElectronID_20UL*_cff.py`）:
    - `20UL16APV`: HasTrk `> 0.583` (72 trees, depth 2), NoneEt2 `> 0.674` (394 trees, depth 4)
    - `20UL16`: HasTrk `> 0.606` (39 trees, depth 4), NoneEt2 `> 0.667` (269 trees, depth 4)
    - `20UL17`: HasTrk `> 0.580` (58 trees, depth 4), NoneEt2 `> 0.632` (119 trees, depth 4)
    - `20UL18`: HasTrk `> 0.595` (125 trees, depth 4), NoneEt2 `> 0.625` (394 trees, depth 4)

### 2.2 公開コード (`60cf035c`) と出版版論文 (PRD 114, 052004) の整合性・相違点一覧

ソースコード全ファイルと出版版 PDF（Phys. Rev. D 114, 052004, DOI `10.1103/hb72-vjj6`）を突合した結果、以下の **9 件の具体的な相違点・実装固有仕様** を確認した：

1. **Secondary track の頂点フィット確率下限（`> 1%`）の有無**: 論文 Table I・Sec. IV B は「Vertex fit probability with the primary track `> 1%`」と記載するが、`ModifiedEleTkIsolFromCands.cc`（L228–231, L307–310）では `aVtx.isValid()` を満たす全候補を受け入れて確率降順にソートするだけで、**`prob > 0.01` のカットは課していない**（`prob > 0.01` は $J/\psi$ 制御領域解析 `MergedLeptonIDJpsiAnalyzer.cc` 側にのみ存在する）。
2. **KF track の $\Delta R > 0.001$ の基準トラック**: 論文 Table I は KF track に `0.001 < ΔR < 0.4` と記すが、実装（`ModifiedEleTkIsolFromCands.cc` L286–289）では上限 `0.4` は `ele.gsfTrack()` に対して判定し、下限 `0.001`（`addTrkREguard`）は圧縮誤差による重複排除のため `ele.closestCtfTrackRef()` に対して判定している。
3. **Single-track 変数の表記不一致（`cov^SC_{iηiη}` vs. `full5x5_sigmaIetaIeta`）**: 論文 Table III は「$\mathrm{cov}^{\mathrm{SC}}_{i\eta i\eta}$: variance in units of number of crystals」と記すが、実コード（`MergedMvaEstimator.cc` L59, `xgbPreprocess.py` L105）と CSV（`NoneEt2_EB_20UL18.csv` mean = `9.09e-3`, std = `4.42e-4`）は標準の **`full5x5_sigmaIetaIeta`**（$\eta$ 座標系の標準偏差、結晶単位の分散ではない）である。一方 Two-track の `union5x5covIeIe`（mean = `3.43`, std = `8.76`）は確かに結晶単位の分散である。
4. **$U_{5\times5}$ 共分散計算での重心重み（線形 vs. 対数）**: 論文 Eq. (2)–(3) は共分散行列の重心も log-weighted（$w_i = \max(0, 4.2 + \ln(E_i/E_{U_{5\times5}}))$）と記すが、`ModifiedShowerShape.cc` L81–102 の `meanPosInLocalCoord` は引数 `w0` を受け取りつつ未使用で、**線形エネルギー重み**で平均結晶位置 `(meanEx, meanPy)` を算出し、その後の `calcSigmas`（L120）でのみ log-weight を用いている（一方 `union5x5dEtaIn/dPhiIn` 用の `posCalcLog_` は log-weight を使用）。
5. **Single-track の $E_T$ 下限（200 GeV vs. 50 GeV vs. Producer 無制限）**: 論文 Sec. IV D は学習時 $p_T > 200\text{ GeV}$ とするが、`MergedLeptonIDProducer.cc` L176 自体は $E_T$ カットを持たず（コメントにオフライン適用の要ありと明記）、`xgbMergedEleTrainerULall.py` L29 では `etThres = 50.` が残っている。また `Producer` の EB 範囲は $|\eta_{\mathrm{SC}}| < 1.5$、学習前処理 `xgbPreprocess.py` L61 は $|\eta_{\mathrm{SC}}| < 1.4442$ である。
6. **学習時信号のエネルギー比カット**: `xgbPreprocess.py` L91–96 で `0.8 <= u5x5Et / GenPt <= 1.2` のカットが適用されているが、論文本文には明示されていない。
7. **背景サンプルと $E_T$ 再重み付けの既定値**: 論文 Sec. IV D は $W$・DY・$t\bar{t}$ と $E_T^{5\times5}$ 一様再重み付けを述べるが、`xgbMergedEleTrainer.py` では `TT.root` がコメントアウト（L85）、`--rwgt` 既定値が `"False"`（L25）。全 era 統合評価スクリプト `xgbMergedEleTrainerULall.py` には `TT.root` が含まれる一方、L143–146 の `retrieveSig` に `20UL17`/`20UL18` でも `sigSamples2` を返すバグがある（プロット用ループ L320 は正常なリストを使用）。
8. **デッドコード `covMaj`**: `MergedMvaEstimator.cc` L38 で長軸分散 `covMaj` を計算しているが BDT 入力配列 `var[]` には使用していない。
9. **MiniAOD での track 外挿近似**: `ModifiedDEtaInSeed.cc` L47–51 の通り、MiniAOD には `trackExtra` がないため、track 頂点から `FreeTrajectoryState` を作り、最内 pixel barrel 層と tracker 外縁へ伝播させてから SC/seed へ外挿する近似を採用している（GlobalTag の磁場・アライメント・ECAL 幾何が必須）。

### 2.3 旧 CMS 手法・ATLAS 3 論文の確認結果

- **旧 CMS (arXiv:1507.03031, CMS-HIG-14-003, 8 TeV)**: 1 SC + 2 GSF tracks、SC $p_T > 30$ GeV、$|\eta|<1.44$、$p_{T,1}+p_{T,2} > 44$ GeV、両 GSF track で pixel missing hits $\le 1$、$m_{ee} < 1.5$ GeV、さらに非公開 MVA（lateral shower shapes, pileup $\rho$, SC/track kinematics）。報告値 $\sim 40\%$ は $H\to\gamma^*\gamma\to ee\gamma$ における再構成＋選択の合算効率。
- **ATLAS 2021 (arXiv:2103.10322, PLB 819 (2021) 136412, 13 TeV)**: 1 topological cluster + 2 opposite-charge ID tracks（各 $p_T > 5$ GeV, $|\eta|<2.5$, Si hits $\ge 7$, innermost pixel hit $\ge 1$, $|\Delta z_0\sin\theta|<0.5$ mm, $|d_0|/\sigma_{d_0}<5$、$r>20$ mm conversion veto）。クラスタ $p_T>20$ GeV, $|\eta|<2.37$（$1.37<|\eta|<1.52$ 除外）。エネルギーは $r_{\mathrm{conv}}=30$ mm の converted photon として校正。非公開 MVA（shower shapes + TRT + cluster/track kinematics）＋ Tight isolation で結合効率 $\sim 50\%$（$Z\to\ell\ell\gamma$ の $r_{\mathrm{conv}}<160$ mm 光子転換で校正）。
- **ATLAS 2023 Boosted $Z$ (arXiv:2209.15345, JHEP 06 (2023) 036, Appendix A.1)**: 小半径 jet として再構成（$p_T^{\mathrm{jet}}>450$ GeV, $|\eta^{\mathrm{jet}}|<2.47$, $60<m_{\mathrm{jet}}<120$ GeV, $p_T$ 依存 $f_{\mathrm{EM}}$, $1\le n_{\mathrm{track}}^{\mathrm{jet}}\le 7$, $\ge 1$ GSF track ($p_T>50$ GeV), $n_{\mathrm{PFO}}-n_{\mathrm{GSF}}<2$, $\ge 1$ $e/\gamma$ cluster ($p_T>25$ GeV), $m_{\mathrm{cls}}>60$ GeV）し、11 変数 BDT で hadronic jet と分離（結合効率 $\sim 80\%$）。対象が on-shell $Z$ ($66<m_Z<116$ GeV) であり、低質量 BSM ($m_Y=1$–$10$ GeV) とは運動学領域が異なる。
- **ATLAS 2026 (arXiv:2608.03369v1, Run 2+3 $H\to\gamma^*\gamma\to\ell\ell\gamma$)**: 2021 年版の事前選別を継承し、LightGBM BDT を導入（標準電子 shower shapes + 5 種の pointing 変数: $E/|\vec{p}_1+\vec{p}_2|$, leading track 外挿と layer-1 $\Delta\eta$, 2-track 外挿と layer-2 $\Delta\eta, \Delta\phi$, $|\Delta z_0|$）。旧 cut-based と同一背景効率（10–20%）で信号効率が約 62% → 90% へ向上。

---

## 3. 実ファイル検証結果（CERN Open Data XRootD 直接アクセス）

再現スクリプト: `scripts/probe_opendata.py` → 結果 JSON: [`results/opendata_probe.json`](../results/opendata_probe.json)

### 3.1 CMS Open Data MiniAODSIM（確認済み）

- **対象レコード**: CERN Open Data `recid=69746`, DOI `10.7483/OPENDATA.CMS.WI8U.D6RB`
- **データセット**: `/WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/RunIISummer20UL16MiniAODv2-106X_mcRun2_asymptotic_v17-v1/MINIAODSIM`（全 945 ファイル、82.75M events、2.75 TB）
- **検証実ファイル**: `root://eospublic.cern.ch//eos/opendata/cms/mc/RunIISummer20UL16MiniAODv2/WJetsToLNu_TuneCP5_13TeV-madgraphMLM-pythia8/MINIAODSIM/106X_mcRun2_asymptotic_v17-v1/120000/00906840-208D-8945-AA2E-4269431269C9.root`（3.02 GB, **91,035 events**, 121 top-level branches）
- **アクセス方法**: ROOT 6.40.04 (`TNetXNGFile` / XRootD) で直接オープン成功（HTTPS Davix はローカル証明書ストア未登録により失敗、XRootD が正常動作）。
- **必須 Event Product 確認結果（19 / 19 全て存在）**:
  - `patElectrons_slimmedElectrons__PAT` ✅
  - `recoGsfTracks_reducedEgamma_reducedGsfTracks_PAT` ✅
  - `EcalRecHitsSorted_reducedEgamma_reducedEBRecHits_PAT` / `reducedEERecHits_PAT` ✅
  - `recoSuperClusters_reducedEgamma_reducedSuperClusters_PAT` ✅
  - `patPackedCandidates_packedPFCandidates__PAT` ✅
  - `patPackedCandidates_lostTracks__PAT` & `patPackedCandidates_lostTracks_eleTracks_PAT` ✅
  - `recoBeamSpot_offlineBeamSpot__RECO` ✅
  - `recoVertexs_offlineSlimmedPrimaryVertices__PAT` ✅
  - `recoGenParticles_prunedGenParticles__PAT` & `GenEventInfoProduct_generator__GEN` ✅
  - `PileupSummaryInfos_slimmedAddPileupInfo__PAT`, `double_fixedGridRhoFastjetAll*`, `TriggerResults__HLT`, `slimmedPatTrigger__PAT`, `reducedConversions_PAT`, `slimmedMuons__PAT`, `slimmedJets*` ✅
- **制約（技術的実証結果）**: MiniAODSIM の `pat::Electron`・`EcalRecHit` は split-level 0 の EDM wrapper で格納されており、CMSSW 辞書なしの素の ROOT では `TEmulatedCollectionProxy` でクラッシュする（実測確認済み）。さらに `ModifiedDEtaInSeed.cc` の track 外挿と `KalmanVertexFitter` には CMSSW の `EventSetup`（GlobalTag `106X_mcRun2_asymptotic_v17` の磁場・トラッカー幾何・ECAL トポロジー）が必須である。

### 3.2 ATLAS Open Data `DAOD_PHYSLITE`（確認済み）

- **対象レコード**: CERN Open Data `recid=80012`, DOI `10.7483/OPENDATA.ATLAS.Z2J9.709J`（ATLAS DAOD_PHYSLITE MC Higgs nominal samples）
- **検証実ファイル**: `mc20_13TeV_MC_PowhegPythia8EvtGen_NNLOPS_nnlo_30_ggH125_gamstargam` — `root://eospublic.cern.ch//eos/opendata/atlas/rucio/mc20_13TeV/DAOD_PHYSLITE.38191334._000001.pool.root.1`（523.1 MB, **50,000 events**, 1,431 branches）
- **アクセス方法**: ROOT 6.40.04 XRootD で直接オープンかつ **実事象の読み出しに成功**（`AnalysisElectrons`, `GSFTrackParticles`, `InDetTrackParticles`, `egammaClusters`, `AnalysisJets`, `TruthElectrons`, `TruthBosonsWithDecayParticles` が flat `AuxDyn` 形式で読み出し可能）。
- **変数の有無（実ファイル照合結果）**:
  - **存在（✅）**:
    - `AnalysisElectronsAuxDyn`: `pt, eta, phi, m, charge, f1, DFCommonElectronsLH{VeryLoose,Loose,LooseBL,Medium,Tight}, topoetcone20*, ptvarcone30*, trackParticleLinks, caloClusterLinks, truthType, truthOrigin, TruthLink`（計 45 ブランチ）
    - `GSFTrackParticlesAuxDyn` / `InDetTrackParticlesAuxDyn`: `d0, z0, vz, theta, phi, qOverP, chiSquared, numberOfInnermostPixelLayerHits, numberOfPixelHits, numberOfSCTHits, numberOfTRTHits, definingParametersCovMatrix*`（計 44 ブランチ）
    - `egammaClustersAuxDyn`: `calE, calEta, calPhi, calM, ETA2CALOFRAME, PHI2CALOFRAME, ETACALOFRAME, PHICALOFRAME, e_sampl, eta_sampl`（計 13 ブランチ）
    - `AnalysisJetsAuxDyn`: `pt, eta, phi, m, EMFrac, EnergyPerSampling, NumTrkPt500, NumTrkPt1000, GhostTrack, Width, TrackWidthPt1000, PSFrac`（計 39 ブランチ）
  - **欠落（❌ — PHYSLITE 削減仕様により未収録）**:
    - 電子シャワー形状: `Reta`, `Rphi`, `weta2`, `Eratio`, `Rhad`, `wtots1`/`wstot`, `f3`（電子用）
    - Track-cluster pointing 格納値: `deltaEta1`, `deltaPhi2`, `deltaPhiRescaled2`（ただし layer-2 クラスタ角 `ETA2CALOFRAME`/`PHI2CALOFRAME` と track 角から近似計算は可能）
    - TRT PID: `eProbabilityHT`（TRT ヒット数のみ存在）
- **帰結**: `DAOD_PHYSLITE` では ATLAS 2021/2026 の正式 merged-$ee$ MVA を完全再現することは不可能（shower shape 欠落＋モデル非公開）だが、**実 Geant4 シミュレーションの $H\to\gamma^*\gamma\to e^+e^-\gamma$ 事象上で、標準 ATLAS resolved electron 再構成/LH ID が $\Delta R(e^+e^-)$ の減少とともにどう崩壊するか、および 2-track / 1-track merged 状態への移行割合・ATLAS-like 事前選別＋pointing 変数の挙動を直接・定量的に測定できる**。

---

## 4. 公開信号 MC・実行環境とフェーズ計画への影響

1. **CMS 信号 MC ($pp\to X\to YY\to 4e$)**: CERN Open Data 2016 UL MiniAODSIM（全 43,137 レコード）には `WJetsToLNu`, `WZTo3LNu_mllmin01`, `VBF_HToZZTo2L2Nu_M1000`, `HAHMHToAA_AToGG_MA-{1,3,5,10,15}GeV`, $B\to J/\psi X$ 等が公開されているが、論文と同一の `X -> YY -> 4e` ($m_X=250,750,2000$ GeV, $m_Y=1,10$ GeV) の MiniAODSIM は未公開。完全再現には Linux x86_64 上の `CMSSW_10_6_39` で PYTHIA8 + Geant4 FullSim/FastSim を生成する必要がある（各質量点 1,000 事象パイロットでも FullSim は数〜十数 CPU 時間・数 GB を要する）。
2. **ローカル環境 (Apple Silicon macOS, arm64) の制約**: Docker/Podman/Colima/Apptainer が未導入のため、`CMSSW_10_6_39`（x86_64 Linux）のビルド・`cmsRun` はローカル単体では実行不能。
3. **本リポジトリでの実行戦略**:
   - **即時実行（本端末で検証完了・実行可能）**:
     1. 公開 XML 8 本＋CSV 8 本の完全スタンドアロン推論器（`src/cms_merged_bdt.py`）を構築し、`ROOT::TMVA::Reader` との厳密一致（$<10^{-6}$）を確認。
     2. 公開 XML 決定木の構造・分岐重要度・1D/2D 決定境界を全 4 UL era にわたり定量監査（`scripts/analyze_cms_bdt_models.py`）。
     3. ATLAS Open Data 13 TeV Geant4 `DAOD_PHYSLITE`（`ggH125_gamstargam` 信号＋単電子背景 MC）を XRootD ストリーミングし、標準 resolved electron 再構成・LH ID 崩壊曲線、two-track/single-track merged 割合、ATLAS-like 事前選別・pointing 変数の ROC/cutflow を実測。
     4. CMS 論文 Fig. 4 数値ベンチマークおよび 6 質量点運動学と対照した学術プロット・比較表・コロキウム説明資料を作成。
   - **Linux x86_64 サーバー / Docker 導入後の即時実行パッケージ**:
     - `scripts/cmssw/setup_and_run_pilot.sh` および `scripts/cmssw/run_pilot_miniaod_cfg.py` により、検証済み CMS 2016 UL MiniAODSIM (`recid=69746`) に対する `CMSSW_10_6_39` ビルドと 500 事象パイロット推論をワンコマンドで実行可能にした。
