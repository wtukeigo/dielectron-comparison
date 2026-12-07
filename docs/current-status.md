# Current Status

最終更新: 2026-12-07

## いまの状況(1〜3行)

Phase 1（全 6 論文＋`ZprimeTo4l` コード監査＋CMS MiniAODSIM・ATLAS `DAOD_PHYSLITE` 実ファイル確認）、Phase 2 の公開 CMS XML/CSV 厳密推論・TMVA 照合・決定境界監査、および Phase 3–5 の実 ATLAS Geant4 `DAOD_PHYSLITE` 比較解析と学術プロット 5 種（PDF/PNG、目視 QA 済）が完了した。Linux x86_64 環境を要する `CMSSW_10_6_39` 上での MiniAODSIM `cmsRun` 実実行はターンキー手順・設定を整備済みで、Linux サーバーまたは Docker 導入後の実行待ちである。

## 直近で完了したこと

- **Phase 1 完了** (`docs/feasibility-report.md`, `results/opendata_probe.json`, `docs/references-and-datasets.md`):
  - 6 論文すべての PDF 本文と `SanghyunKo/ZprimeTo4l`（コミット `60cf035c`）の主要ソース・XML 8 本・CSV 8 本を照合し、9 件のコード対論文相違点を特定。
  - CMS 2016 UL MiniAODSIM (`recid=69746`, 91,035 events) で必須 19 product 全存在を XRootD 実確認。
  - ATLAS 13 TeV `DAOD_PHYSLITE` (`recid=80012`, `ggH125_gamstargam`, 50,000 events) で 1,431 ブランチを実確認し、シャワー形状変数の欠落と実在 pointing 変数を確定。
- **Phase 2（ローカル検証可能範囲）完了** (`src/cms_merged_bdt.py`, `tests/test_cms_merged_bdt.py`, `scripts/analyze_cms_bdt_models.py`, `scripts/cmssw/`):
  - 公開 XML 8 本＋CSV 8 本の厳密評価器を構築し、`ROOT::TMVA::Reader` との一致（$<10^{-6}$）を `pytest` で検証（2/2 passed）。
  - 全 4 UL era の決定木構造・特徴量分岐割合・1D/2D 決定境界を算出（`results/cms_bdt_*.csv`, `plots/fig1–fig2.*`）。
  - Linux x86_64 `CMSSW_10_6_39` 用のビルド＆500 事象パイロット `cmsRun` スクリプト一式（`scripts/cmssw/`）を整備。
- **Phase 3–5（公開データ実証範囲）完了** (`scripts/analyze_cms_signal_kinematics.py`, `scripts/analyze_atlas_physlite.py`, `scripts/make_comparison_plots.py`, `docs/colloquium-results-and-limitations.md`):
  - 実 ATLAS Geant4 `ggH125_gamstargam`（10,912 truth 対）および `W -> e nu`（9,881 prompt 単電子）上で効率曲線（$\Delta R, p_T, m_{ee}, z$）、排他カテゴリ移行、cutflow、および近似 pointing ROC を算出。
  - CMS 6 質量点 ($m_X=250,750,2000$ GeV, $m_Y=1,10$ GeV, 各 1,000 パイロット事象) の truth 位相空間マップを作成し、全 5 図（PDF + 300 dpi PNG）を目視 QA 済みで保存。

## 次にやること(優先順)

1. **Linux x86_64 研究用サーバー（または Mac へ Docker/OrbStack 導入後）での CMSSW Phase 2 実測**:
   - `scripts/cmssw/setup_and_run_pilot.sh` を実行し、`CMSSW_10_6_39`（または `cmsopendata/cmssw_10_6_30`）で `WJetsToLNu` MiniAODSIM 500 事象に対する実 BDT スコア・10% FPR 動作点を確認する。
2. **CMS 信号 MC ($pp\to X\to YY\to 4e$) パイロット生成の検討（Linux 環境）**:
   - 各質量点 1,000 事象を PYTHIA8 + CMSSW FullSim/FastSim で生成し、CMS 同一サンプル上で A（標準再構成）/ B（Legacy CMS-like preselection）/ C（Two-track のみ）/ D（Two-track + Single-track）の直接事象比較および論文 Fig. 4 再現を行う。
3. **コロキウム発表スライドへの図表反映**:
   - `plots/fig1`〜`fig5` と `docs/colloquium-results-and-limitations.md` の根拠数値を発表資料・バックアップスライドへ統合する。

## ブロッカー・未解決の問い

- **ローカル端末制約**: Apple Silicon macOS (arm64)に Docker/Podman/Colima/Apptainer が未導入のため、`CMSSW_10_6_39` のビルド・`cmsRun` はローカル未実行。
- **公開データの本質的制約**:
  - CMS $X\to YY\to 4e$ の MiniAODSIM は CERN Open Data 未公開。
  - 旧 CMS (1507.03031) および ATLAS 3 論文 (2103.10322, 2209.15345, 2608.03369) の学習済み MVA 重みは非公開。
  - ATLAS `DAOD_PHYSLITE` には電子シャワー形状変数（`Reta, Rphi, weta2, Eratio, Rhad, wtots1`）が非収録。

## 関連する決定・実験

- 決定ログ: `docs/decisions.md`（`D-001`〜`D-004`）
- 実験ログ: `docs/experiment-log.md`（`E-001`〜`E-004`）
