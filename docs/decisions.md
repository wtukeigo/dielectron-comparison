# Decisions

意思決定ログ。新しいものを上に追記する。覆す場合は古い決定を消さず、Status を `Superseded by D-xxx` にする。

---

## D-004: ATLAS 実 Geant4 比較における `DAOD_PHYSLITE` 欠落変数の扱い
- 日付: 2026-12-07
- Status: Accepted
- 背景・問題: 実ファイルプローブ（`results/opendata_probe.json`）により、ATLAS Open Data `DAOD_PHYSLITE` には `AnalysisElectrons` のシャワー形状変数（`Reta`, `Rphi`, `weta2`, `Eratio`, `Rhad`, `wtots1`）および `deltaEta1`, `deltaPhi2`, `eProbabilityHT` が収録されていないことが確定した。
- 検討した選択肢:
  - A: Delphes や合成ノイズでシャワー形状を擬似生成して ATLAS BDT を再現したように見せる（不適切：物理的根拠がなく制約違反）。
  - B: `DAOD_PHYSLITE` に実在する量のみを用い、(1) 標準 ATLAS resolved 2-electron 再構成/LH ID の $\Delta R$ 依存崩壊、(2) two-track / single-track merged 構成比、(3) `ATLAS-like preselection` と実在 pointing 変数（$E/|\vec{p}_1+\vec{p}_2|$, クラスタ–飛跡 $\Delta\eta, \Delta\phi$, $\Delta z_0$）による近似比較に限定し、正式 ATLAS MVA とは厳密に区別する。
- 決定: 選択肢 B を採用する。
- 理由: 無根拠補完を禁じる研究制約に従い、実 Geant4 シミュレーションから厳密に言える事実のみを定量報告するため。
- 影響・トレードオフ: ATLAS 2021/2026 の完全な正式 ID 効率再現は文献比較に委ねる一方、標準電子再構成の崩壊と merged 飛跡残存率・pointing 分離能は実 Geant4 データ上で完全に定量検証できる。

## D-003: Apple Silicon Mac 上での Phase 2 検証方針と Linux x86_64 CMSSW への引き継ぎ
- 日付: 2026-12-07
- Status: Accepted
- 背景・問題: 現在の作業端末 Apple Silicon macOS (arm64)には Docker / Podman / Colima / Apptainer が未導入であり、`CMSSW_10_6_39`（SLC7 x86_64 Linux 専用）をローカルでビルド・実行できない。また CMS MiniAODSIM の `pat::Electron` は split-level 0 の EDM wrapper であり CMSSW 辞書なしでは素の ROOT で読み出せないことを確認した。
- 検討した選択肢:
  - A: CMSSW 実行不能として Phase 2 をすべて断念する。
  - B: (1) 公開 XML 8 本＋CSV 8 本のスタンドアロン厳密評価器を実装し `ROOT::TMVA::Reader` と $<10^{-6}$ 精度で検証＋全 4 era モデル構造・決定境界監査を実行、(2) Linux x86_64 サーバーまたは Docker 導入後に即実行できる `CMSSW_10_6_39` ターンキー構築・500 事象パイロットスクリプト（実在 XRootD URI 検証済み）を整備し、未実行部分を明記する。
- 決定: 選択肢 B を採用する。
- 理由: ローカル環境で検証可能な公開モデルの厳密動作確認と物理的解釈を最大限進めつつ、未実行の CMSSW MiniAODSIM 処理を正直に区別・引き継ぎ可能にするため。
- 影響・トレードオフ: MiniAODSIM 実事象からの `U_{5\times5}`・2-track BDT スコア実測は Linux x86_64 環境での実行待ちとなるが、スクリプト・設定・入力ファイル存在確認はすべて完了済みとなる。

## D-002: 旧 CMS 手法（arXiv:1507.03031）の呼称と扱い
- 日付: 2026-12-07
- Status: Accepted
- 背景・問題: CMS 2016 Dalitz 論文（arXiv:1507.03031）の学習済み MVA 重み・完全な変数定義・WP 閾値は非公開である。
- 検討した選択肢:
  - A: 独自に学習した MVA を「旧 CMS 手法」と呼ぶ。
  - B: 公開されている事前選別条件（SC $p_T>30$ GeV, $|\eta|<1.44$, 2 GSF tracks, $p_{T,1}+p_{T,2}>44$ GeV, missing pixel hits $\le 1$, $m_{ee}<1.5$ GeV）および CMS 2017 の $E/p>1.5$ 基準のみを再実装対象とし、明確に **Legacy CMS-like preselection** と呼称する。
- 決定: 選択肢 B を採用する。
- 理由: 非公開モデルを独自再実装と混同しないため（研究要件の明示的規定にも合致）。
- 影響・トレードオフ: 旧 MVA の正確な ROC は評価できないが、事前選別と単変量カットに対する新手法の設計差を公平に示せる。

## D-001: 既存コロキウム資産の保護とテンプレート構造の導入
- 日付: 2026-12-07
- Status: Accepted
- 背景・問題: 元のコロキウム準備ディレクトリには個人ノート・論文 PDF 等が存在したため、共有用リポジトリを独立構成として切り出した。
- 検討した選択肢:
  - A: 既存ファイルを移動・整理して全面刷新する。
  - B: 既存ファイルを一切改変・移動せず、`wtukeigo/research-project-template` に準拠した `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `README.md`, `configs/`, `docs/`, `src/`, `scripts/`, `tests/`, `results/`, `plots/` を非破壊で追加し、既存 `EXPERIMENT_LOG.md` にも要点を追記する。
- 決定: 選択肢 B を採用する。
- 理由: 既存研究資産の破壊防止と、マルチエージェント再現性の確保を両立するため。
- 影響・トレードオフ: ルート直下に既存資料と新規リポジトリ構造が共存するため、`README.md` に役割分担を明記する。
