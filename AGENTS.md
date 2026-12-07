# AGENTS.md

AIエージェント(Codex / Claude Code / Gemini CLI など)共通の作業指示書。
`CLAUDE.md` と `GEMINI.md` はこのファイルを参照するだけなので、**指示の更新は必ずここだけで行う**。

## プロジェクト概要

- プロジェクト名: Boosted Dielectron Identification — Public Code & Open Data Comparative Study (`dielectron-comparison`)
- 目的: CMS の近接電子対（merged dielectron）識別論文（Phys. Rev. D 114, 052004 (2026) / arXiv:2604.13320）を対象に、公開コード（`SanghyunKo/ZprimeTo4l`）・公開モデル・公開データ（CMS Open Data MiniAODSIM / ATLAS Open Data `DAOD_PHYSLITE`）を用いて、標準電子再構成・旧 CMS 手法・ATLAS 類似手法との性能差および物理的根拠を定量的かつ公平に評価する。
- 現在の状況: `docs/current-status.md` を参照

## 作業開始時に読むもの(この順)

1. `docs/current-status.md` — 今どこまで進んでいるか、次に何をするか
2. `docs/ICEPP_HANDOFF.md` — Linux x86_64 / ICEPP サーバーでの CMSSW 実行手順
3. `docs/research-plan.md` — 研究の目的・仮説・評価指標・計画
4. `docs/feasibility-report.md` — Phase 1 の実現可能性調査・コードと論文の整合性監査・実ファイル確認結果
5. `docs/decisions.md` — 過去の意思決定とその理由(覆す前に必ず確認)
6. `docs/experiment-log.md` — 実験の履歴(同じ実験を繰り返さない)

## ディレクトリ構成

| パス | 役割 |
|---|---|
| `src/` | 公開 XML/CSV モデル評価器・解析コア実装 |
| `scripts/` | Open Data プローブ・解析・プロット生成・CMSSW 実行スクリプト |
| `tests/` | 単体テスト・ROOT TMVA クロスチェック |
| `configs/` | データセット URI・コミットハッシュ・Working Point 等の設定 YAML |
| `docs/` | 研究計画・実現可能性報告・ICEPP ハンドオフ・進捗・意思決定・実験ログ |
| `results/` | 検証 JSON・集計 CSV（再現可能な解析結果） |
| `plots/` | 学術発表向けプロット（PDF および 300 dpi PNG） |
| `external/` | Git 管理外の参照リポジトリ（`ZprimeTo4l` 等） |

## 作業ルール

- 事実と仮説・解釈を明確に区別して書く。不明な項目や未実行の確認は「未確認」「未実行」と明記し、数値を捏造・無根拠補完しない。
- 公開実装の再現・独自再実装（Legacy CMS-like preselection 等）・近似解析・文献比較を常に明示的に区別する。
- 候補に対する条件付き ID 効率と、再構成効率を含む全効率（truth 分母）を混同しない。
- 大容量データ（`.root`, `.npz`, `.pt`, `.h5` 等）や `external/`, `CMSSW_*/` は Git にコミットしない（`.gitignore` 参照）。
- 意思決定は `docs/decisions.md` に追記し、実験結果は `docs/experiment-log.md` に再現情報付きで追記する。
- 作業の区切りごとに `docs/current-status.md` を更新する。

## 環境・コマンド

- Python 3.12+, ROOT 6 (PyROOT/TMVA/XRootD), NumPy, SciPy, scikit-learn, Matplotlib, pytest（セットアップ手順は `README.md` 参照）
- CMSSW 環境（Phase 2 実 MiniAODSIM 実行用）: Linux x86_64 + CVMFS `CMSSW_10_6_39`（`cmssw-el7`）または CERN Open Data コンテナ `cmsopendata/cmssw_10_6_30-slc7_amd64_gcc700`
- 単体テスト・TMVA 照合: `pytest -v tests/`
- Open Data 実ファイル確認: `python scripts/probe_opendata.py`
- 公開 XML/CSV モデル監査: `python scripts/analyze_cms_bdt_models.py`
- ATLAS `DAOD_PHYSLITE` 解析: `python scripts/analyze_atlas_physlite.py`
- 比較プロット生成: `python scripts/make_comparison_plots.py`
- Linux x86_64 CMSSW パイロット: `bash scripts/cmssw/setup_and_run_pilot.sh`
