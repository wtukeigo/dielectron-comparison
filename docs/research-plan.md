# Research Plan: Boosted Dielectron Identification Comparative Study

最終更新: 2026-12-07

## 1. 背景と動機

LHC における軽い新粒子 $Y \to e^+e^-$ が重い共鳴粒子 $X \to YY \to 4e$ などから高いローレンツ因子（$\gamma_L > 20$）で生成されると、2 つの電子の開き角 $\Delta R(e^+e^-) \approx 2 m_Y / p_{T,Y}$ が CMS ECAL のモリエール半径（$\sim 0.017$ rad）と同等以下になり、標準の電子再構成・識別が破綻する。CMS は *Phys. Rev. D* **114**, 052004 (2026)（arXiv:2604.13320）で、2 本の飛跡が残る場合（two-track）と 1 本しか残らない場合（single-track）に識別器を分離し、$U_{5\times5}$ 結合クラスタ幾何量および $E/p$ 等を用いる専用 BDT 手法を発表した。

本研究では、大学院コロキウム発表に向けて、公開コード・公開モデル・公開データのみを用いて、CMS 新手法による改善とその物理的根拠を、標準電子再構成・旧 CMS 手法・ATLAS 類似手法と比較し、可能な範囲で定量的・公平に検証する。

## 2. 目的とリサーチクエスチョン

- **目的**: 論文全体の完全再現ではなく、CMS 新手法が「どの失敗モードを・どの物理情報で・どれだけ回復しているか」を公開一次資料と実データ解析から定量化し、他手法との比較の成立範囲と限界を明確にする。
- **RQ1（実現可能性とコード整合性）**: 公開リポジトリ `SanghyunKo/ZprimeTo4l`（コミット `60cf035c`）の実装・学習済み XML/CSV は出版版 PRD とどこまで一致し、CMS MiniAODSIM / ATLAS `DAOD_PHYSLITE` 公開データで何が再現可能か？
- **RQ2（CMS 新手法の物理的動作機構）**: 公開学習済み Two-track (`HasTrk`) および Single-track (`NoneEt2`) BDT は実際にどの変数にどの程度依存し、旧手法（例：$E/p>1.5$ 単変量カットや 2-GSF 事前選別）と決定境界がどう異なるか？
- **RQ3（再構成崩壊とカテゴリ移行の定量化）**: 真の近接 $e^+e^-$ 対（低 $\Delta R$）で標準 resolved electron 再構成が崩壊する領域において、2-track merged と 1-track merged がどの割合で発生し、ATLAS Geant4 全シミュレーション（`DAOD_PHYSLITE` `ggH125_gamstargam`）と CMS Fig. 4Python/ROOT で共通・相違する物理構造は何か？
- **RQ4（公平な性能比較と限界）**: 検出器・背景定義・運動学領域・効率分母（条件付き ID 効率 vs. 再構成込み全効率）の違いを明示した上で、どこまでが実証可能な比較で、どこからが文献比較・今後の課題（Linux CMSSW FullSim 等）か？

## 3. 仮説

- **H1**: 公開 XML/CSV モデルは `ROOT::TMVA::Reader` および `MergedMvaEstimator.cc` の数式と数値的に厳密一致（誤差 $< 10^{-6}$）してスタンドアロン再現できる。
- **H2**: Two-track BDT は少数木（$\sim 40$–$125$ 本）で $\alpha_{\mathrm{track}}$, $\Delta v/\Delta R$, $\mathrm{cov}^{5\times5}_{i\eta i\eta}$ に強く依存して対称 2 粒子幾何を捉える一方、Single-track BDT はより多木（$\sim 120$–$394$ 本）を用い、$E/p$ 単体ではなく $\Delta\eta_{\mathrm{in}}^{\mathrm{seed}}, \Delta\phi_{\mathrm{in}}, E_{1\times5}/E_{5\times5}, \sigma_{i\eta i\eta}$ との非線形結合で背景を抑圧する。
- **H3**: 実 ATLAS Geant4 全シミュレーション（`H -> gamma* gamma -> e+e- gamma`）において、標準 resolved 2-electron 再構成効率は $\Delta R(e^+e^-) \lesssim 0.1$Python/ROOT で急落するが、1 クラスタ＋2 飛跡（two-track merged）および 1 クラスタ＋1 飛跡（single-track merged）の候補は $\Delta R \sim 0.01$–$0.05$ 領域の大部分を保持しており、CMS Fig. 4 と同一の物理的崩壊・回復構造を示す。

## 4. 手法

- **データ（全て CERN Open Data 公開実ファイル）**:
  - CMS 2016 UL MiniAODSIM (`recid=69746`, `WJetsToLNu`, 91,035 events/file, GlobalTag `106X_mcRun2_asymptotic_v17`) — Event product 検証 & Linux CMSSW パイロット入力。
  - ATLAS 13 TeV `DAOD_PHYSLITE` 信号 MC (`recid=80012`, `ggH125_gamstargam`, 50,000 events) — $H\to\gamma^*\gamma\to e^+e^-\gamma$ 実 Geant4 シミュレーション。
  - ATLAS 13 TeV `DAOD_PHYSLITE` 単独電子背景 MC（$W\to e\nu$ / $Z\to ee$ / $t\bar{t}$、確認済み公開レコードから XRootD 取得）。
- **モデル・解析手法**:
  - **CMS 新手法（公開 XML+CSV）**: `src/cms_merged_bdt.py` による全 4 UL era (`20UL16APV/16/17/18`) の厳密推論器・分岐監査・1D/2D 決定境界解析、および Linux x86_64 `CMSSW_10_6_39` ターンキー実行スクリプト。
  - **CMS 信号ベンチマーク運動学**: $pp\to X\to YY\to 4e$ ($m_X=250,750,2000$ GeV, $m_Y=1,10$ GeV) の二体崩壊運動学および CMS Fig. 4 基準値との対照。
  - **ATLAS 実 Geant4 比較解析**: 共通 truth-level 分母（$|\eta|<2.37$ crack 除外、$p_{T,e1}+p_{T,e2}$ / $p_{T,ee}$ 条件明記）上で、(1) 標準 resolved 2-electron（Reco / LHLoose / LHMedium / LHTight）、(2) ATLAS-like 2-track merged preselection（2103.10322 / 2608.03369 準拠）、(3) 2-track + 1-track merged topology（ablation）、(4) pointing 変数ベース ROC 比較（`E/|p1+p2|` 単変量 vs. pointing 多変量代理モデル、明示的に「近似実装」と区別）を評価。
- **ベースライン**:
  - 標準電子再構成（CMS Fig. 4 灰色曲線 / ATLAS `AnalysisElectrons` resolved 2-electron + LHMedium）
  - 旧 CMS 手法（公開条件のみによる Legacy CMS-like preselection / $E/p>1.5$ 単変量基準）

## 5. 評価

- **評価指標**: $\Delta R(ee)$, $p_T(ee)$, $m_{ee}$, エネルギー分配比 $z=\min(E_1,E_2)/(E_1+E_2)$ に対する全効率（truth 分母）および候補条件付き効率、Two-track / Single-track 構成比、ROC 曲線・AUC、同一背景誤識別率（例: FPR = 10%）での信号効率、選別段階別 cutflow。
- **データ分割とリーク対策**: 公開済み CMS モデルは推論専用（再学習なし）。ATLAS `DAOD_PHYSLITE` 上の代理 pointing モデル評価を行う場合は事象インデックスで厳密に train/test 分割（例: 50/50 固定シード `20261207`）し、テストセットのみで ROC・効率を報告する。
- **統計的不確かさ**: 効率には二項誤差（Clopper–Pearson 68% CL 信頼区間）を付与する。
- **成功基準**:
  1. Phase 1 実現可能性調査と 6 論文＋公開コードの照合完了。
  2. CMS 公開 XML/CSV 推論器の `ROOT::TMVA::Reader` との一致（$<10^{-6}$）および全 4 era 監査完了。
  3. 実 ATLAS Geant4 `DAOD_PHYSLITE` 上での truth-matched 効率曲線・カテゴリ比・cutflow・ROC 算出完了。
  4. Linux x86_64 CMSSW パイロット一式の整備と、制約・限界を明記したコロキウム向け図表・解説の完成。

## 6. 計画・マイルストーン

| フェーズ | 内容 | 状態 |
|---|---|---|
| Phase 1 | 6 論文＋`ZprimeTo4l` 監査、CMS MiniAODSIM / ATLAS `DAOD_PHYSLITE` 実ファイル確認、`docs/feasibility-report.md` | 完了 |
| Phase 2 | 公開 XML/CSV 厳密推論・TMVA 検証・特徴量感度解析＋CMSSW_10_6_39 ターンキー実行準備 | 進行中 |
| Phase 3–5 | ATLAS Geant4 `DAOD_PHYSLITE` 信号/背景解析、CMS 公開モデル構造解析との対照、学術プロット・CSV 出力 | 未着手 |
| まとめ | 成果物一式・コロキウム向け日本語解説・ログ最終化 | 未着手 |

## 7. リスクと未解決事項

- ローカル端末（Apple Silicon M5）に Docker/Podman/Colima が未導入のため、`CMSSW_10_6_39` ビルドおよび MiniAODSIM 上での `cmsRun` 実測は Linux x86_64 環境へ移行後に実施する必要がある。
- CMS 信号 MC ($pp\to X\to YY\to 4e$) の MiniAODSIM は CERN Open Data に未公開であり、CMSSW 上で完全再現するには MC 生成（PYTHIA8 + Geant4）が必要。
- ATLAS `DAOD_PHYSLITE` にはシャワー形状変数 (`Reta`, `Rphi`, `weta2`, `Eratio`, `Rhad`, `wtots1`) が収録されていないため、ATLAS 2021/2026 の正式識別器そのものは再現不能であり、事前選別・pointing 変数・文献比較として厳密に区別する。

## 8. 参考文献

- **CMS 新手法（査読済・出版版 PDF 確認）**: CMS Collaboration, *Highly boosted dielectron identification in proton-proton collisions at $\sqrt{s}=13$ TeV*, Phys. Rev. D **114**, 052004 (2026), DOI: `10.1103/hb72-vjj6`, arXiv:2604.13320.
- **CMS 関連探索（査読済・出版版 PDF 確認）**: CMS Collaboration, *Search for Heavy Resonances Decaying into Four-Lepton Final States via Light Bosons in Proton-Proton Collisions at $\sqrt{s}=13$ TeV*, Phys. Rev. Lett. **137**, 231903 (2026), DOI: `10.1103/vkyn-sp78`, arXiv:2604.14236.
- **CMS 旧手法（査読済・arXiv PDF 確認）**: CMS Collaboration, *Search for a Higgs boson decaying into $\gamma^*\gamma\to\ell\ell\gamma$ with low dilepton mass in pp collisions at $\sqrt{s}=8$ TeV*, Phys. Lett. B **753**, 341 (2016), arXiv:1507.03031 (CMS-HIG-14-003).
- **ATLAS 低質量 merged $ee$（査読済・arXiv PDF 確認）**: ATLAS Collaboration, *Evidence for Higgs boson decays to a low-mass dilepton system and a photon in pp collisions at $\sqrt{s}=13$ TeV with the ATLAS detector*, Phys. Lett. B **819**, 136412 (2021), arXiv:2103.10322.
- **ATLAS 高運動量 $Z$ tagger（査読済・arXiv PDF 確認）**: ATLAS Collaboration, *A search for new resonances in multiple final states with a high transverse momentum $Z$ boson in $\sqrt{s}=13$ TeV pp collisions with the ATLAS detector*, JHEP **06** (2023) 036, arXiv:2209.15345.
- **ATLAS 2026 関連研究（査読前プレプリント・arXiv PDF 確認）**: ATLAS Collaboration, *Measurement of the Higgs boson decay to a low-mass dilepton system and a photon in pp collisions at $\sqrt{s}=13$ and $13.6$ TeV with the ATLAS detector*, arXiv:2608.03369v1 (CERN-EP-2026-223, JHEP 投稿中).
- **CMS 公開コード**: `https://github.com/SanghyunKo/ZprimeTo4l` (commit `60cf035c16e40d2477dbca5541b693a57da34ead`).
