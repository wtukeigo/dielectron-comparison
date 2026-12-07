# Experiment Log

実験ごとに1エントリ。新しいものを上に追記する。再現に必要な情報(コミット、設定、シード、データ版)を必ず残す。

---

## E-004: ATLAS 13 TeV Geant4 `DAOD_PHYSLITE` 信号対背景比較解析および学術プロット生成
- 日付: 2026-12-07
- 目的 / 検証する仮説: H3（標準 ATLAS resolved 2-electron 再構成は $\Delta R \lesssim 0.1$ で崩壊し、two-track / single-track merged 候補が残存する）および pointing 変数による単独電子背景抑圧の定量検証。
- コミット: 参照 `SanghyunKo/ZprimeTo4l` = `60cf035c16e40d2477dbca5541b693a57da34ead`
- 設定: `configs/study_config.yaml`
- データ:
  - 信号: ATLAS Open Data `recid=80012` (`10.7483/OPENDATA.ATLAS.Z2J9.709J`), `mc20_13TeV ggH125_gamstargam`, 50,000 事象処理 → アクセプタンス内 prompt $\gamma^*\to e^+e^-$ truth 対 **10,912 対**
  - 背景: ATLAS Open Data `recid=80010` (`10.7483/OPENDATA.ATLAS.K5SU.X65Y`), `mc20_13TeV Sh_2211_Wenu_maxHTpTV2_CVetoBVeto`, 20,000 事象処理 → prompt 単電子候補 **9,881 候補**
  - 分割: ROC 評価は事象単位 50/50 ランダム分割（held-out test: 信号 merged 1e = 1,675、背景 $W\to e\nu$ = 4,759）
- 乱数シード: `20261207`
- 実行コマンド:
  ```bash
  python scripts/analyze_cms_signal_kinematics.py
  python scripts/analyze_atlas_physlite.py
  python scripts/make_comparison_plots.py
  ```
- 環境: Apple Silicon macOS (arm64, Python 3.12.16, ROOT 6.40.04, scikit-learn, SciPy, Matplotlib)
- 結果:
  - CSV/JSON: `results/atlas_eff_vs_{dr,pt,mass,z}.csv`, `results/atlas_cutflow.csv`, `results/atlas_roc_points.csv`, `results/atlas_summary.json`, `results/cms_signal_kinematics_summary.csv`
  - プロット（PDF + 300 dpi PNG、全 5 図を目視 QA 済）: `plots/fig1_cms_bdt_model_audit.*` 〜 `plots/fig5_phase_space_map.*`
  - 共通 truth 分母（10,912 対）での排他内訳:
    - Resolved 2e (Reco / LHLoose): **3,941 (36.1%)**、LHMedium: **2,993 (27.4%, 条件付き 75.9%)**、LHTight: **2,124 (19.5%)**
    - Merged 1e + 2-track OS (ATLAS-like presel.): **859 (7.9%)**、Cluster + 2-track (no Reco e): **761 (7.0%)**
    - Merged 1e + Single-track only: **2,490 (22.8%)**（`merged_1e_any` 内 0-track = 105）
    - Photon only (no Cluster+2trk): **328 (3.0%)**、Other / Lost: **2,428 (22.2%)**
    - 合算効率: Resolved + 2-track merged = **51.0%**、Resolved + 2-track + 1-track merged = **73.8%**
  - 候補条件付き ROC（50% test set、*PHYSLITE 実在 pointing 変数のみの近似評価*）:
    - 単変数 $E_{\mathrm{cl}}/p_1$: `AUC = 0.671`, `TPR@10%FPR = 20.4%`（離散カット $E/p > 1.5$: `TPR = 42.7%`, `FPR = 19.7%`）
    - 1-track pointing GBDT: `AUC = 0.742`, `TPR@10%FPR = 42.1%`
    - 2-track + 1-track pointing GBDT: `AUC = 0.821`, `TPR@10%FPR = 58.9%`（ATLAS-like 2-track OS 事前選別単体: `FPR = 2.2%`, `TPR = 24.2%`）
- 考察:
  - **事実**: 実 ATLAS Geant4 全シミュレーションでも $\Delta R \lesssim 0.1$ で標準 resolved 2e 再構成が急落し、1 クラスタ＋2 飛跡および 1 クラスタ＋1 飛跡カテゴリが回収の大部分を担う。また単変数 $E/p$ に比べ、pointing 変数を組み合わせることで 10% FPR 時の信号効率が 2 倍以上改善した。
  - **限界**: `DAOD_PHYSLITE` はシャワー形状変数（`Reta, Rphi, weta2, Eratio, Rhad, wtots1`）を欠くため、正式な ATLAS 2021/2026 MVA の完全再現ではない。また `DAOD_PHYSLITE` のトラック thinning により single-track 比率が高く出ている可能性がある。
- 次のアクション / 関連する決定: D-004

## E-003: CMS 公開 XML/CSV モデル（全 4 UL era）のスタンドアロン厳密再現・TMVA 照合・決定境界監査
- 日付: 2026-12-07
- 目的 / 検証する仮説: H1（スタンドアロン評価器が `ROOT::TMVA::Reader` と $<10^{-6}$ で一致）、H2（Two-track vs Single-track の木構造と決定境界の物理差を定量化）。
- コミット: 参照 `SanghyunKo/ZprimeTo4l` = `60cf035c16e40d2477dbca5541b693a57da34ead`
- 設定: `configs/study_config.yaml`, `external/ZprimeTo4l/MergedLepton/data/{HasTrk,NoneEt2}_EB_20UL*.{xml,csv}`
- 乱数シード: `tests/test_cms_merged_bdt.py` (`42`, `12345`)
- 実行コマンド:
  ```bash
  pytest -v tests/test_cms_merged_bdt.py
  python scripts/analyze_cms_bdt_models.py
  ```
- 環境: Apple Silicon macOS (arm64, Python 3.12.16, ROOT 6.40.04, pytest 9.2.0)
- 結果:
  - `pytest`: **2 passed in 4.35s**（`20UL16`/`20UL18` の `HasTrk`/`NoneEt2` に対し `ROOT::TMVA::Reader` の `tanh(raw)` 出力と最大差 $< 10^{-6}$ で完全一致）。
  - モデル構造監査（`results/cms_bdt_model_audit.csv`, `results/cms_bdt_feature_splits.csv`）:
    - `HasTrk`: 39–125 trees (depth 2–4), `20UL18` 分岐上位は `alphaTrack` (22.5%), `normalizedDParaIn` (19.0%), `union5x5covIeIe` (18.5%), `union5x5dPhiIn` (17.4%), `alphaCalo` (11.4%), `union5x5dEtaIn` (11.2%)。
    - `NoneEt2`: 119–394 trees (depth 4), `20UL18` 分岐は `dEtaInSeed` (23.1%), `dPhiIn` (21.5%), `EOverP` (19.5%), `E1x5/E5x5` (18.3%), `sigIeIe` (17.5%) と均等。
  - 2D 決定境界（`plots/fig2_cms_bdt_decision_surfaces.*`）: Two-track は $\alpha_{\mathrm{track}}\approx 0$ の $\phi$ 方向転換帯を排除し $0<\Delta v/\Delta R<1$ かつ $\mathrm{cov}^{5\times5}_{i\eta i\eta}\gtrsim 0.4$ を採択。Single-track は $E/p$ 単体カット（$E/p>1.5$）と明確に異なり、狭い単電子的 $E_{1\times5}/E_{5\times5}$ では高 $E/p$ を棄却。
- 考察: H1・H2 ともに強く支持された。
- 次のアクション / 関連する決定: D-003（Linux x86_64 CMSSW 上で `scripts/cmssw/setup_and_run_pilot.sh` を実行し、実 MiniAODSIM 事象での変数抽出と BDT スコア分布を実測する）

## E-002: CMS 2016 UL MiniAODSIM の素の ROOT 読み出し可否検証
- 日付: 2026-12-07
- 目的 / 検証する仮説: CMSSW 辞書なしで素の ROOT 6.40.04 から `patElectrons_slimmedElectrons__PAT.obj` を直接読み出せるか確認。
- データ: CMS Open Data `recid=69746` (`WJetsToLNu`, `00906840-208D-8945-AA2E-4269431269C9.root`)
- 環境: Apple Silicon macOS (arm64, ROOT 6.40.04)
- 結果: `TFile::Open`（XRootD）とブランチ一覧取得は成功したが、`TTree::Scan` で `pat::Electron` メンバーへアクセスすると CMSSW 辞書欠如（`TEmulatedCollectionProxy::Allocate`）により `SIGABRT (exit 134)` で終了。
- 考察: MiniAODSIM 実事象の変数抽出と `ModifiedDEtaInSeed`（磁場・トラッカー外挿＋`KalmanVertexFitter`）には Linux x86_64 上の `CMSSW_10_6_39`（または `CMSSW_10_6_30`）コンテナが必須であることを実証。
- 次のアクション / 関連する決定: D-003

## E-001: CERN Open Data 実ファイル XRootD プローブ（CMS MiniAODSIM & ATLAS `DAOD_PHYSLITE`）
- 日付: 2026-12-07
- 目的 / 検証する仮説: Phase 1 要件として、CMS MiniAODSIM の必須 event product と ATLAS `DAOD_PHYSLITE` の変数一覧を実ファイル上で直接確認する。
- 設定: `configs/study_config.yaml`
- 実行コマンド: `python scripts/probe_opendata.py`
- 環境: Apple Silicon macOS (arm64, Python 3.12.16, ROOT 6.40.04)
- 結果: `results/opendata_probe.json`
  - CMS `recid=69746` (`WJetsToLNu`, 91,035 events): 必須 19/19 product 全存在を確認。
  - ATLAS `recid=80012` (`ggH125_gamstargam`, 50,000 events, 1,431 branches): `AnalysisElectrons` (45), `GSF/InDet` (44), `egammaClusters` (13), `AnalysisJets` (39) を確認。シャワー形状 (`Reta, Rphi, weta2, Eratio, Rhad, wtots1`)・`deltaEta1/deltaPhi2`・`eProbabilityHT` は未収録であることを確定。
- 次のアクション / 関連する決定: D-003, D-004
