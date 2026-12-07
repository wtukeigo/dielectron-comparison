# Boosted Dielectron Identification — Public Code & Open Data Comparative Study

CMS の近接電子対（merged dielectron）識別論文（*Phys. Rev. D* **114**, 052004 (2026), DOI: `10.1103/hb72-vjj6`, [arXiv:2604.13320](https://arxiv.org/abs/2604.13320)）を対象に、公開コード（`SanghyunKo/ZprimeTo4l`）・公開学習済みモデル・CERN Open Data（CMS MiniAODSIM / ATLAS `DAOD_PHYSLITE`）のみを用いて、標準電子再構成・旧 CMS 手法・ATLAS 類似手法との性能差および物理的根拠を比較・検証するリポジトリです。

---

## Quick Start for Linux x86_64 / ICEPP Server (Phase 2 CMSSW Pilot)

ICEPP 等の Linux x86_64 サーバー（CVMFS / Apptainer 対応）で CMS 実 MiniAODSIM の動作確認を実行する場合は、まず **[docs/ICEPP_HANDOFF.md](docs/ICEPP_HANDOFF.md)** を参照してください。CMS 証明書・アカウントは不要です。

```bash
git clone https://github.com/wtukeigo/dielectron-comparison.git
cd dielectron-comparison

WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot \
MAX_EVENTS=500 \
NPROC=4 \
bash scripts/cmssw/setup_and_run_pilot.sh
```

完了後に生成される `$WORK_DIR/pilot_output/{pilot_summary.json,pilot_electrons.csv,pilot_cmsrun.log}` を共有していただければ、手元のスタンドアロン推論器と 1 事象ずつ厳密照合できます。

---

## Repository Layout

| Path | Description |
|---|---|
| `configs/study_config.yaml` | Pinned commit, CERN Open Data URIs/DOIs, Run 2 UL working points, signal mass points |
| `docs/ICEPP_HANDOFF.md` | **ICEPP / Linux x86_64 サーバー実行用ハンドオフ手順（日本語）** |
| `docs/feasibility-report.md` | **Phase 1 実現可能性調査**（6 論文＋`ZprimeTo4l` 整合性監査 9 件＋実ファイル XRootD 検査） |
| `docs/research-plan.md` | 研究計画・仮説・評価指標・マイルストーン |
| `docs/references-and-datasets.md` | 一次文献・公開コード・CERN Open Data 出典一覧 |
| `docs/colloquium-results-and-limitations.md` | コロキウム発表向けの結果と限界の日本語解説 |
| `docs/five-method-comparison.md` | **5手法横断比較レポート**（旧CMS 2015・新CMS 2026・ATLAS 2021/2023/2026、2信号領域・背景3種分離） |
| `docs/current-status.md`, `decisions.md`, `experiment-log.md` | 進捗・意思決定ログ（`D-001`〜）・実験ログ（`E-001`〜） |
| `src/cms_merged_bdt.py` | 公開 CMS XML 8 本＋CSV 8 本の厳密スタンドアロン評価器（`ROOT::TMVA::Reader` と $<10^{-6}$ 一致検証済） |
| `tests/test_cms_merged_bdt.py` | 単体テスト＋`ROOT::TMVA::Reader` クロスチェック |
| `scripts/probe_opendata.py` | CMS MiniAODSIM (`recid=69746`) & ATLAS `DAOD_PHYSLITE` (`recid=80012`) XRootD プローブ |
| `scripts/analyze_cms_bdt_models.py` | 公開 CMS XML/CSV モデルの構造・分岐割合・1D/2D 決定境界監査 |
| `scripts/analyze_atlas_physlite.py` | ATLAS Geant4 `DAOD_PHYSLITE` ($H\to\gamma^*\gamma\to e^+e^-\gamma$ vs $W\to e\nu$) 定量解析 |
| `scripts/analyze_cms_signal_kinematics.py` | $pp\to X\to YY\to 4e$ 6 質量点パイロット運動学（各 1,000 事象） |
| `scripts/make_comparison_plots.py` | 学術プロット 5 種（ベクター PDF + 300 dpi PNG）一括生成 |
| `scripts/run_five_method_comparison.py` | 5手法横断比較（低質量・高 $p_T$ $Z$ 2領域＋背景3種、3分割評価） |
| `scripts/make_five_method_plots.py` | 5手法比較の日本語コロキウム図 2 種（`fig6`, `fig7`）生成 |
| `scripts/cmssw/` | Linux x86_64 `CMSSW_10_6_39` ビルド・MiniAODSIM パイロット・FWLite 集計スクリプト |
| `results/` | 検証 JSON・集計 CSV（再現可能な解析結果） |
| `plots/` | 比較プロット 5 種（`fig1`〜`fig5` の `.pdf` / `.png`） |

---

## Standalone Python / ROOT Reproduction (macOS or Linux)

Python 3.12+, ROOT 6 (with PyROOT / TMVA / XRootD), NumPy, SciPy, scikit-learn, Matplotlib, pytest が利用可能な環境で再現できます。

1. **参照コード `SanghyunKo/ZprimeTo4l` の取得（基準コミット固定、`external/` は `.gitignore` 済み）**:
   ```bash
   mkdir -p external
   git clone https://github.com/SanghyunKo/ZprimeTo4l.git external/ZprimeTo4l
   git -C external/ZprimeTo4l checkout 60cf035c16e40d2477dbca5541b693a57da34ead
   ```
2. **CMS 公開 XML/CSV 評価器の検証（ROOT TMVA 厳密照合）**:
   ```bash
   pytest -v tests/test_cms_merged_bdt.py
   ```
3. **Open Data プローブ・モデル監査・ATLAS `DAOD_PHYSLITE` 解析・プロット生成**:
   ```bash
   python scripts/probe_opendata.py
   python scripts/analyze_cms_bdt_models.py
   python scripts/analyze_cms_signal_kinematics.py
   python scripts/analyze_atlas_physlite.py
   python scripts/make_comparison_plots.py
   ```

---

## Summary of Key Figures

| Figure | Description |
|---|---|
| `plots/fig1_cms_bdt_model_audit.{pdf,png}` | Published CMS 20UL18/16 Two-track & Single-track XML split fractions and 1D $E/p$ response |
| `plots/fig2_cms_bdt_decision_surfaces.{pdf,png}` | 2D exact decision boundaries of published CMS 20UL18 BDTs with official 10% FPR contours |
| `plots/fig3_atlas_eff_vs_dr_and_topology.{pdf,png}` | Real ATLAS Geant4 `DAOD_PHYSLITE` ($H\to\gamma^*\gamma\to e^+e^-\gamma$) efficiency vs. $\Delta R(e^+e^-)$ & exclusive topology breakdown |
| `plots/fig4_atlas_eff_kinematics_and_roc.{pdf,png}` | Efficiency vs. $p_T, m_{ee}, z$ and held-out candidate-level approximate PHYSLITE pointing ROC |
| `plots/fig5_phase_space_map.{pdf,png}` | Truth $\Delta R(e^+e^-)$ phase-space overlap between CMS $X\to YY\to 4e$ benchmarks and ATLAS $H\to\gamma^*\gamma$ |
| `plots/fig6_five_method_eff_vs_dr.{pdf,png}` | 5-method combined recovery efficiency vs. truth $\Delta R_{ee}$ (4 matched panels: low-mass & high-$p_T$ $Z$, preselection & 10% FPR surrogate ID) |
| `plots/fig7_five_method_summary_and_bkg.{pdf,png}` | 5-method summary recovery efficiency and background FPR split by species (single $e$, QCD jet, prompt $\gamma$) |
