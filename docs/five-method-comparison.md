# 5手法による近接電子対（Boosted / Merged Dielectron）識別比較レポート

最終更新: 2026-12-07  
対象リポジトリ: `wtukeigo/dielectron-comparison`

本資料は、大学院コロキウムにおいて **「同じ生成電子対（truth dielectron）のうち、5つの代表手法それぞれでどれだけ回収できるか」** を、分母・選別段階・再現可能性の境界・背景種別誤識別率を明示して示すための定量比較および実現可能性監査のまとめである。

---

## 1. 比較対象の 5 手法と実現可能性・再現段階の分類

各手法について、一次論文の該当節、公開コード・モデル重み、動作点、入力変数、および手元で確認済みの公開データブランチ（CMS 2016 UL MiniAODSIM 19/19 product、ATLAS 13 TeV `DAOD_PHYSLITE` 1,431 ブランチ）を照合した結果を以下に示す。

| ID | 手法・一次文献 | 公開コード / モデル重み / 動作点 | 実測データ上で到達できた再現段階 | 不足する入力・実行制約 | 論文掲載値（参考・元の分母） |
|---|---|---|---|---|---|
| **M1** | **旧 CMS 2015**<br>$H\to\gamma^*\gamma\to ee\gamma$ merged-electron ID<br>[arXiv:1507.03031](https://arxiv.org/abs/1507.03031) (§3, §5) | コード非公開 / MVA 重み非公開 / 動作点非公開（§3, §5 に事前選別と入力の概念記述のみ） | **論文記載の事前選別を再実装（ATLAS PHYSLITE 移植）＋公開変数だけを使った代理モデル**<br>※ 正式 MVA は **文献値のみ** | 横方向シャワー形状変数群・パイルアップ $\rho$・MVA 重み・8 TeV CMS 信号 MC が欠落 | 結合再構成＋選択効率 **$\sim 40\%$**（8 TeV $H\to\gamma^*\gamma\to ee\gamma$, $m_H=125$ GeV、§3；同 $p_T$ 単電子は $\sim 88\%$） |
| **M2a / M2b** | **新 CMS 2026**<br>Highly boosted dielectron ID<br>[arXiv:2604.13320](https://arxiv.org/abs/2604.13320) (`SanghyunKo/ZprimeTo4l` @ `60cf035c`)<br>・**M2a**: Two-track のみ (`HasTrk`)<br>・**M2b**: Two-track + Single-track 併用 (`HasTrk + NoneEt2`) | **コード公開** / **Run 2 全 4 UL era XML 8 本＋CSV 8 本公開** / **WP 公開**（`20UL16`: `HasTrk>0.606`, `NoneEt2>0.667`, 10% 単電子背景 FPR） | ① **CMS 背景側（`WJetsToLNu` MiniAODSIM）**: **公開実装を実行**（ICEPP `CMSSW_10_6_39` 500 事象完了・ローカル評価器と最大差 $2.84\times 10^{-8}$ 一致；3万事象 `WJetsToLNu_HT-600To800` 実行中）<br>② **CMS 信号側**: **未測定**（公開信号 MiniAODSIM なし）<br>③ **共通 ATLAS PHYSLITE 信号・背景上**: **論文記載の事前選別を再実装（移植）＋公開変数だけを使った代理モデル**（M2a / M2b 分離評価） | CMS 信号 MC（$pp\to X\to YY\to 4e$ あるいは $H\to\gamma^*\gamma$ MiniAODSIM）が CERN Open Data 未公開。ATLAS PHYSLITE には ECAL 結晶単位 $U_{5\times5}$ 共分散（`alphaCalo`, `union5x5covIeIe`, `normalizedDParaIn`）と `full5x5_sigIeIe`, `E1x5/E5x5` がないため公開 XML の直接入力は不可 | PRD Fig. 4（$m_X=250,750,2000$ GeV, $m_Y=1,10$ GeV 等重み）：$\Delta R\approx 0.01\text{--}0.05$ で Two-track が $\sim 55\text{--}75\%$、$\Delta R<0.01$ で Single-track が回収し全効率 $\sim 60\text{--}75\%$ を維持。候補条件付き ID 効率（データ制御領域）：Two-track $\sim 80\%$、Single-track $\sim 60\%$（各 10% 単電子 FPR） |
| **M3** | **ATLAS 2021**<br>$H\to\gamma^*\gamma\to ee\gamma$ merged-$ee$<br>[arXiv:2103.10322](https://arxiv.org/abs/2103.10322) (§4, Fig. 2) | コード非公開 / MVA 重み非公開 / 動作点非公開（§4 に事前選別と入力カテゴリ明記） | **論文記載の事前選別を再実装＋公開変数だけを使った代理モデル**<br>※ 正式 MVA は **入力不足** | `DAOD_PHYSLITE` に電子シャワー形状（`Reta, Rphi, weta2, Eratio, Rhad, wtots1`）および `eProbabilityHT` が非収録、かつ MVA 重み非公開 | **原論文 §4**: MVA 識別＋Tight 孤立化の結合効率 **$\sim 50\%$**（$H\to\gamma^*\gamma\to ee\gamma$、$Z\to\ell\ell\gamma$ 転換光子 $r_{\mathrm{conv}}<160$ mm 較正）<br>※ **後続 2026 論文 (§4.1) の要約との相違注意（§1.1 参照）** |
| **M4** | **ATLAS 2023**<br>高 $p_T$ $Z\to ee$ タガー<br>[arXiv:2209.15345](https://arxiv.org/abs/2209.15345) (Appendix A.1, Fig. 14) | コード非公開 / BDT 重み非公開 / $p_T$ 依存 $f_{\mathrm{jet}}^{\mathrm{EM}}$・BDT 閾値関数非公開（App. A.1 に事前選別と 11 入力変数・$m_{\mathrm{cls}}$ 式を明記） | **論文記載の事前選別を再実装＋公開変数だけを使った代理モデル**（**11 変数中 10 変数が PHYSLITE に直接実在**）<br>・高 $p_T$ $Z\to ee$ で適用範囲内評価<br>・低質量 $H\to\gamma^*\gamma$ で適用範囲外診断（質量/$p_T$ 窓脱落と非質量識別失敗を分離） | 11 変数中 `n_constituent^jet` のみ PHYSLITE 欠落。$p_T$ 依存 $f_{\mathrm{jet}}^{\mathrm{EM}}$ カット式と BDT 重み・$p_T$ 依存 BDT 閾値関数が非公開（代理実装では $f_{\mathrm{jet}}^{\mathrm{EM}}>0.5$ 固定＋3分割較正 BDT を使用） | Fig. 14(a)（$p_{T,Z}^{\mathrm{true}}>450$ GeV, $66<m_Z^{\mathrm{true}}<116$ GeV）：標準電子＋merged-$ee$ 結合効率 **$\sim 80\%$**（$p_{T,Z}=1.5\text{--}3$ TeV では標準電子 $\sim 10\%$ に対し merged-$ee$ が $\sim 62\text{--}65\%$ を回収）。Fig. 14(b): $\epsilon_{\mathrm{sig}}=80\%$ で背景除去率 $1/\epsilon_{\mathrm{bkg}}\approx 40$ |
| **M5** | **ATLAS 2026**<br>$H\to\gamma^*\gamma\to ee\gamma$ LightGBM ID<br>[arXiv:2608.03369](https://arxiv.org/abs/2608.03369) (§4.1–4.2) | コード非公開 / LightGBM 重み非公開 / 動作点非公開（§4.1 に事前選別と 5 pointing 変数を明記） | **論文記載の事前選別を再実装＋公開変数だけを使った代理モデル**（LightGBM 相当の `HistGradientBoostingClassifier`）<br>※ 正式 LightGBM は **入力不足** | `DAOD_PHYSLITE` に標準電子シャワー形状が非収録、LightGBM 重み非公開。layer-1/2 飛跡外挿角は `eta_sampl[1]` / `ETA2CALOFRAME` / `PHI2CALOFRAME` と頂点飛跡角から近似計算 | §4.1: 旧 Run-2 識別と同一背景効率（10–20%, $p_T$ 依存）で信号 ID 効率 **約 62% → 90%** に向上（全事象選別効率は $2m_\ell<m_{\ell\ell}<90$ GeV 分母で 12.5%） |

### 1.1 ATLAS 2021 年版（`arXiv:2103.10322`）の原論文記述と 2026 年版要約の相違点

後続の ATLAS 2026 論文（`arXiv:2608.03369` §4.1, p.7）では Run-2 解析 `[15]`（2021 年版）の識別器を *"the cut-based identification algorithm used in the Run-2 analysis [15]"*（信号効率 ~62%, 背景効率 10–20%）と簡略参照しているが、**原論文 `arXiv:2103.10322` §4（p.5–6）の原文記述は以下の通り明確に異なる**：

1. **原論文の事前選別条件（実装済み）**:
   - クラスタ: トポロジカル EM クラスタ $p_T > 20$ GeV, $|\eta| < 2.37$（クラック $1.37 < |\eta| < 1.52$ 除外）
   - 飛跡: クラスタに結合する **逆符号 2 本の ID 飛跡**、各 **$p_T > 5$ GeV**, $|\eta| < 2.5$, Si ヒット $\ge 7$, 最内ピクセル層（IBL）ヒット $\ge 1$, $|\Delta z_0 \sin\theta| < 0.5$ mm, $|d_0|/\sigma_{d_0} < 5$
   - 転換光子棄却（Conversion veto）: $r_{\mathrm{conv}} > 20$ mm の転換頂点に一致し、かつその運動量が最良幾何一致飛跡よりクラスタエネルギーに近く一致する候補を棄却（`DAOD_PHYSLITE` の `GSFConversionVerticesAuxDyn.{x,y,px,py,pz}` により実装）
2. **原論文の最終識別・孤立化（原文記載 vs 実装限界）**:
   - 原論文 §4（p.6）は明確に **「shower shape 変数・TRT 情報・クラスタおよび ID 飛跡の運動学を入力とする多変量識別器（MVA discriminator）」＋「Tight 孤立化（isolation）」** により結合効率 $\sim 50\%$ と記述している（cut-based ではない）。
   - 本研究の M3 実装では、事前選別と転換光子棄却を原論文通り完全再実装した上で、最終識別は PHYSLITE に実在する **TRT ヒット数・クラスタ/飛跡運動学・`f1`・孤立化変数（`topoetcone20`, `ptvarcone30`）** を用いた 3 分割代理 GBDT として評価し、欠落しているシャワー形状変数群と `eProbabilityHT` を明示した。
3. **2026 年版（`2608.03369` §4.1）との事前選別差（実測で分離）**:
   - 2026 年版では飛跡の $p_T$ 下限が **5 GeV → 0.5 GeV** へ大幅に緩和され、3 本以上の逆符号飛跡がある場合は「2 飛跡ベクトル和 $p_T$ が最大の対」を選ぶ規則が明記された。本比較では M3（$p_T > 5$ GeV + conversion veto）と M5（$p_T > 0.5$ GeV + max di-track $p_T$）の差として、この事前選別緩和の効果も定量分離している。

---

## 2. 共通試料・移植選別の変数対応表および位相空間設計

### 2.1 なぜ同一 ATLAS `DAOD_PHYSLITE` 実 Geant4 試料を共通土台に選んだか

- 理想は同一の生成粒子（LHE/HepMC）を CMS（CMSSW Geant4）と ATLAS（Athena Geant4）の両検出器シミュレーションに通すことだが、現環境（macOS arm64、Docker/Athena なし）および CERN Open Data 公開状況では **CMS 公開信号 MiniAODSIM（$H\to\gamma^*\gamma\to ee\gamma$, $X\to YY\to 4e$, 高 $p_T$ $Z\to ee$）が存在しない**一方、**ATLAS `DAOD_PHYSLITE` には低質量信号・高 $p_T$ オンシェル $Z$ 信号・3 種背景（単独電子・QCD ジェット・即発光子）がすべて実 Geant4 全シミュレーションで公開されている**。
- そこで本研究では：
  1. **CMS 公開実装の実機評価**: ICEPP サーバー上の `CMSSW_10_6_39` により CMS 公開 `ZprimeTo4l` を実 CMS `WJetsToLNu` MiniAODSIM 背景上で実行・厳密照合（`E-005` 500 事象完了、3万事象 `WJetsToLNu_HT-600To800` 進行中）。
  2. **5 手法の共通生成電子対分母比較**: 同一の ATLAS 13 TeV Geant4 `DAOD_PHYSLITE` の **2 つの信号領域（低質量 vs 高 $p_T$ オンシェル $Z$）** 上で、ATLAS 3 手法（M3, M4, M5）と **明示ラベル付きの CMS 移植選別（M1, M2a, M2b）** を共通の生成電子対分母・同一 $\Delta R_{ee}$ ビン・同一 3 分割検証（Train 50% / 閾値較正 25% / Held-out Test 25%）で比較する。

### 2.2 移植選別および ATLAS 3 手法の変数対応表（`DAOD_PHYSLITE` ブランチとの 1 対 1 対応）

| 手法 | 元論文の条件・入力変数 | `DAOD_PHYSLITE` での対応変数・条件 | 欠落・近似事項 |
|---|---|---|---|
| **M1: 旧 CMS 2015**<br>（ATLAS PHYSLITE 移植） | SC $p_T>30$ GeV, $\|\eta\|<1.44$<br>2 GSF tracks, pixel missing hits $\le 1$<br>$\|d_0\|<0.2$ mm, $\|\Delta z\|<1$ mm<br>$p_{T,1}+p_{T,2}>44$ GeV, $m_{ee}<1.5$ GeV<br>MVA（横シャワー形状, $\rho$, SC/track 運動学） | `egammaClusters` ($p_T>30, \|\eta\|<1.44$)<br>2 逆符号 `GSFTrackParticles` ($\Delta R<0.4$)<br>`numberOfInnermostPixelLayerHits >= 1`<br>`abs(d0) < 0.2`, `abs(z0+vz-zPV) < 1.0`<br>$p_{T,1}+p_{T,2}>44$ GeV, 2 飛跡不変質量 $<1.5$ GeV<br>代理 GBDT: `e_over_p12, deta_l2_pair, dphi_l2_pair, dr_t12, pt_asym, m_trk12, cl_pt, f1` | ECAL 横方向シャワー形状・パイルアップ $\rho$ 欠落。pixel missing hits $\le 1$ を `ibl >= 1` で代理。 |
| **M2a: 新 CMS 2026 Two-track**<br>（ATLAS PHYSLITE 移植） | Barrel `slimmedElectron` ($\|\eta\|<1.4442$)<br>2nd track (GSF 優先→KF): $p_T>10$ GeV, $\Delta R<0.4$, $\|\Delta z\|<0.1$ cm, valid hits $\ge 8$, pixel $\ge 1$, vertex prob 最大<br>`HasTrk` 6 変数（`alphaCalo, union5x5covIeIe, union5x5dEtaIn, union5x5dPhiIn, alphaTrack, normalizedDParaIn`） | `AnalysisElectrons` ($\|\eta\|<1.4442, E_T\ge 20$ GeV) + 最寄り primary GSF<br>2nd track (`GSF`→重複除外 `InDet`): $p_T>10$, $0.005\le \Delta R<0.4$, $\|\Delta z_0\|<1.0$ mm, `si_hits>=8`, `pix>=1`, 最小 $\|\Delta z_0\|$ 選択<br>代理 GBDT: `alpha_track`, `deta_cl_t1`, `dphi_cl_t1`, `deta_l2_pair`, `dphi_l2_pair`, `e_over_p12`, `dr_t12`, `f1` | ECAL 結晶単位 $U_{5\times5}$ 変数（`alphaCalo`, `union5x5covIeIe`, `normalizedDParaIn`）と `KalmanVertexFitter` 確率が欠落。**CMS 公開 XML は直接流さず、移植代理モデルとして区別**。 |
| **M2b: 新 CMS 2026 Single-track**<br>（ATLAS PHYSLITE 移植） | M2a 非該当の barrel 電子かつ $\Delta p_T/p_T < 0.5$<br>`NoneEt2` 5 変数（`full5x5_sigIeIe, E1x5/E5x5, dEtaInSeed, dPhiIn, EOverP`） | M2a 非該当かつ `sqrt(covDiag[4])/|qOverP| < 0.5`<br>代理 GBDT: `e_over_p1`, `deta_cl_t1`, `dphi_cl_t1`, `f1`, `dpt_over_pt`, `topoetcone20/pT` | `full5x5_sigIeIe` と `E1x5/E5x5` が欠落。CMS 実機公開実装は `E-005` で別途評価。 |
| **M3: ATLAS 2021**<br>（原論文事前選別＋代理） | §4 事前選別（クラスタ $p_T>20$, $\|\eta\|<2.37$ クラック除外; 2 OS 飛跡 $p_T>5$, $\|\eta\|<2.5$, Si $\ge 7$, IBL $\ge 1$, $\|\Delta z_0\sin\theta\|<0.5$ mm, $\|d_0\|/\sigma_{d_0}<5$, $r_{\mathrm{conv}}>20$ mm veto）<br>MVA（shower shapes + TRT + 運動学）＋Tight 孤立化 | 事前選別・conversion veto は `egammaClusters`, `GSF/InDetTrackParticles`, `PrimaryVertices`, `GSFConversionVertices` で完全再実装<br>代理 GBDT: `e_over_p12, e_over_p1, deta_l2_pair, dphi_l2_pair, dr_t12, dz0_pair, trt_sum, f1, topoetcone20/pT, ptvarcone30/pT, cl_pt` | シャワー形状変数群と `eProbabilityHT` が PHYSLITE 欠落（TRT ヒット数のみ利用）。 |
| **M4: ATLAS 2023 App. A.1**<br>（小半径ジェット事前選別＋10/11 変数代理） | $p_T^{\mathrm{jet}}>450$, $\|\eta_{\mathrm{jet}}\|<2.47$, $60<m_{\mathrm{jet}}<120$, $p_T$ 依存 $f_{\mathrm{jet}}^{\mathrm{EM}}$, $1\le N_{\mathrm{jet}}^{\mathrm{track}}\le 7$, $n_{\mathrm{GSF}}(p_T>50)\ge 1$, $N_{\mathrm{PFO}}-n_{\mathrm{GSF}}<2$, $n_{e/\gamma\text{ cl}}(p_T>25)\ge 1$, $m_{\mathrm{cls}}=\frac{1}{2}\overline{\Delta R}\,p_T^{\mathrm{jet}}/\sqrt{z(1-z)}>60$<br>BDT 11 変数 | `AnalysisJets`: `pt, eta, m, EMFrac (>0.5 固定代理), max(EnergyPerSampling)/sum, NumTrkPt500[pv], Width*pt/m`, `GSFTrackParticles` ($p_T>50$, $\Delta R<0.4$, 本数・電荷和), `NumTrkPt1000[pv]-n_GSF < 2`, `egammaClusters` ($p_T>25$, $\Delta R<0.4$), $m_{\mathrm{cls}}$ 式をそのまま計算（**11 変数中 10 変数実在**） | `n_constituent^jet` 欠落。$p_T$ 依存 $f_{\mathrm{jet}}^{\mathrm{EM}}$ 閾値式と BDT 重み・$p_T$ 依存 BDT 閾値関数非公開。$N_{\mathrm{PFO}}(p_T>1)$ は `NumTrkPt1000[pv]` で代理。 |
| **M5: ATLAS 2026 LightGBM**<br>（事前選別＋5 pointing 代理） | §4.1–4.2 事前選別（クラスタ $p_T>20$, $\|\eta\|<2.37$ クラック除外; 2 OS 飛跡 **$p_T>0.5$**, Si $\ge 7$, IBL $\ge 1$, $\|\Delta z_0\sin\theta\|<0.5$, $\|d_0\|/\sigma_{d_0}<5$, 最大 di-track $p_T$ 対）<br>LightGBM（shower shapes + 5 pointing 変数）＋Tight 孤立化 | 事前選別を完全再実装<br>代理 `HistGradientBoostingClassifier`（LightGBM 相当のヒストグラム GBDT）: 5 pointing 変数（`e_over_p12`, `deta_l1_lead` [`eta_sampl[1]`], `deta_l2_pair`, `dphi_l2_pair`, `dz0_pair`）＋`f1`, `topoetcone20/pT`, `ptvarcone30/pT` | 標準電子シャワー形状変数群と LightGBM モデル重み非公開。layer-1/2 外挿角はクラスタ位置と頂点飛跡角の差で近似。 |

---

## 3. 信号領域 1：低質量領域 ($H\to\gamma^*\gamma\to e^+e^-\gamma$, $m_{ee}<30$ GeV) の定量比較

- **信号試料**: ATLAS 13 TeV Geant4 `DAOD_PHYSLITE` `ggH125_gamstargam`（CERN Open Data `recid=80012`, DOI `10.7483/OPENDATA.ATLAS.Z2J9.709J`、50,000 事象処理）
- **共通生成電子対分母**: $0.05 < m_{ee}^{\mathrm{true}} < 30$ GeV、$p_{T,ee}^{\mathrm{true}} > 20$ GeV、両電子が EM 検出器アクセプタンス（$|\eta|<2.37$、クラック $1.37<|\eta|<1.52$ 除外）内 → **全分母 $N_{\mathrm{full}} = 14,373$ 対**（3 分割の **Held-out 25% テスト分母 $N_{\mathrm{test}} = 3,594$ 対**）
- **生成運動学（10% / 中央値 / 90% 分位）**: $\Delta R_{ee}^{\mathrm{true}} = 0.0039 / 0.055 / 0.710$、$p_{T,ee}^{\mathrm{true}} = 33.3 / 56.0 / 89.4$ GeV、$m_{ee}^{\mathrm{true}} = 0.084 / 1.02 / 13.2$ GeV、エネルギー分配 $z = 0.036 / 0.207 / 0.436$
- **基準**: 標準 2 電子再構成 `ATLAS Resolved 2e (LHMedium)` = **$2,846 / 14,373 = 19.8\%\ (+0.3/-0.3\%)$**（Test: $716 / 3,594 = 19.9\%\ (+0.7/-0.7\%)$、再構成に対する条件付き ID 効率 $716/963 = 74.4\%$）
- **重複除外規則**: 全手法の merged 効率は `Resolved 2e (LHMedium)` 非通過事象に限定した **排他追加回収** であり、`結合効率 = Resolved 2e + 排他 Merged` が重複ゼロで成立する。代理モデルは Train 50% / 閾値較正 25%（単独電子 $W\to e\nu$ で候補条件付き 10% FPR に較正）/ Held-out Test 25% で厳密分離。

### 表 3.1 低質量領域（$H\to\gamma^*\gamma\to e^+e^-\gamma$）における 5 手法比較（根拠 CSV: `results/five_method_summary.csv`）

| 手法 | 再現できた段階 | 段階 | 通過数／分母（排他追加） | 排他追加効率（68% CP 区間） | 候補条件付き ID 効率 (Test) | 結合効率: Resolved + Merged (Test, 68% CP) | Test ROC AUC | 備考・未測定理由 |
|---|---|---|---|---|---|---|---|---|
| **M0: 標準 2 電子** | 公開実装（PHYSLITE 公式フラグ） | 基準 Resolved 2e (`LHMedium`) | 2,846 / 14,373 (Full)<br>716 / 3,594 (Test) | **19.8%** (+0.3/−0.3)<br>**19.9%** (+0.7/−0.7) | 716 / 963 (**74.4%**) | **19.9%** (+0.7/−0.7) | — | 全手法の共通基準 |
| **M1: 旧 CMS 2015** [移植] | 論文事前選別を再実装（移植） | 排他事前選別<br>最終代理 ID | 625 / 14,373 (Full)<br>151 / 3,594 (Test)<br>*代理ID未学習* | **+4.3%** (+0.2/−0.2)<br>**+4.2%** (+0.4/−0.3)<br>*未学習（背景極小）* | — | **24.1%** (+0.7/−0.7) [事前選別]<br>*正式 MVA: 入力不足* | — | 事前選別のみで背景残存 8/8,611 (<0.1%) のため代理 BDT 未学習（$|\eta|<1.44, p_T>30, m_{ee}<1.5$）。文献値: 結合 ~40% |
| **M2a: 新 CMS 2026 Two-track のみ** [移植] | 論文事前選別（移植）＋公開変数代理モデル | 排他事前選別<br>最終代理 ID (10% FPR) | 1,053 / 14,373 (Full)<br>**90 / 3,594** (Test) | **+7.3%** (+0.2/−0.2)<br>**+2.5%** (+0.3/−0.3) | 90 / 262 (**34.4%**) | 27.2% [事前選別]<br>**22.4%** (+0.7/−0.7) [代理ID] | **0.790** | Barrel $\|\eta\|<1.4442$ 制限あり。ECAL $U_{5\times5}$ 結晶変数欠落。CMS 公開 XML 信号評価は**未測定**（信号 MiniAODSIM なし） |
| **M2b: 新 CMS 2026 Two+Single 併用** [移植] | 論文事前選別（移植）＋公開変数代理モデル | 排他事前選別<br>最終代理 ID (10% FPR) | 5,042 / 14,373 (Full)<br>**343 / 3,594** (Test) | **+35.1%** (+0.4/−0.4)<br>**+9.5%** (+0.5/−0.5) | 343 / 1,282 (**26.8%**) | 55.6% [事前選別]<br>**29.5%** (+0.8/−0.8) [代理ID] | 0.671 (1trk部) | **Single-track (`NoneEt2` 相当) 併用により事前選別 +27.8%、代理 ID でも +7.0%（253/3,594）上積み**。`sigIeIe`/`E1x5oE5x5` 欠落 |
| **M3: ATLAS 2021** | 原論文 §4 事前選別＋公開変数代理モデル | 排他事前選別<br>最終代理 ID (10% FPR) | 1,253 / 14,373 (Full)<br>**229 / 3,594** (Test) | **+8.7%** (+0.2/−0.2)<br>**+6.4%** (+0.4/−0.4) | 229 / 290 (**79.0%**) | 28.0% [事前選別]<br>**26.3%** (+0.8/−0.7) [代理ID] | **0.933** | 原論文 §4 準拠（$p_T>5$, conv veto + TRT/運動学代理）。shower shape & `eProbabilityHT` 欠落（正式 MVA は**入力不足**）。文献値: ~50% |
| **M4: ATLAS 2023 App. A.1** | 小半径ジェット完全事前選別 | 排他事前選別<br>最終代理 ID | **0 / 14,373** (Full)<br>**0 / 3,594** (Test) | **+0.0%** (+0.0/−0.0)<br>**+0.0%** (+0.1/−0.0) | — | **19.9%** (+0.7/−0.7)<br>**（適用範囲外）** | — | **適用範囲外試験**: 固有のオンシェル $Z$ 窓（$p_T>450, 60<m_{\mathrm{jet}}<120, m_{\mathrm{cls}}>60$）により 100% 脱落（下表 3.2 で原因分離） |
| **M5: ATLAS 2026 LightGBM 相当** | 論文事前選別（$p_T>0.5$）＋5 pointing 代理 HistGBDT | 排他事前選別<br>最終代理 ID (10% FPR) | 2,909 / 14,373 (Full)<br>**158 / 3,594** (Test) | **+20.2%** (+0.3/−0.3)<br>**+4.4%** (+0.4/−0.3) | 158 / 675 (**23.4%**) | 38.7% [事前選別]<br>**24.3%** (+0.7/−0.7) [代理ID] | **0.822** | 飛跡 $p_T>0.5$ GeV 緩和で事前選別候補は M3 の **2.3 倍**（8.7%→20.2%）。ただし PHYSLITE ではシャワー形状欠落のため 10% 単電子 FPR での条件付き効率は低下（正式 LightGBM は**入力不足**）。文献値: ~90% (at 10–20% bkg) |

### 表 3.2 適用範囲外診断：ATLAS 2023 App. A.1（M4）の低質量信号での脱落原因分離

非 Resolved 2e の低質量信号対 **$N = 11,527$ 対** に対して、ATLAS 2023 Appendix A.1 の各段階を分解した結果（`results/five_method_meta.json`）：

| 選別段階 | 通過数 / 11,527 | 割合 | 解釈 |
|---|---|---|---|
| 小半径ジェット（$R=0.4$, $\|\eta\|<2.47$）が $\Delta R<0.2$ に存在 | **11,253 / 11,527** | **97.6%** | 低質量 merged $ee$ でも小半径ジェット自体はほぼ確実に形成される |
| 固有運動学・質量窓①：$p_T^{\mathrm{jet}} > 450$ GeV | **3 / 11,527** | **0.03%** | $H\to\gamma^*\gamma$ の $p_T \sim 56$ GeV に対して完全な適用範囲外 |
| 固有運動学・質量窓②：$60 < m_{\mathrm{jet}} < 120$ GeV | **0 / 11,527** | **0.00%** | オンシェル $Z$ 質量窓により **100% 脱落** |
| 固有運動学・質量窓③：$m_{\mathrm{cls}} > 60$ GeV | **2 / 11,527** | **0.02%** | 2 体クラスター質量窓でもほぼ 100% 脱落 |
| **完全 Appendix A.1 事前選別** | **0 / 11,527** | **0.00%** | **100% が固有の $Z$ 質量・$p_T$ 窓による脱落** |
| **診断：質量・$p_T$ 窓を外した非質量選別**（$f_{\mathrm{EM}}>0.5, 1\le N_{\mathrm{trk}}\le 7$, GSF $p_T>5$, $N_{\mathrm{PFO}}-n_{\mathrm{GSF}}<2$, $e/\gamma$ cluster $p_T>15$） | **5,903 / 11,527**（全分母比 **+41.1%**） | **51.2%** | 窓を外せば過半数が候補化し、10 変数代理 BDT（10% 単電子 FPR）でも条件付き **51.8%**（760/1,468, AUC **0.815**、結合 **41.1%**）を識別可能 |

### 表 3.3 幾何アクセプタンス統一チェック（低質量・バレル共通領域 $\|\eta_{ee}\|<1.44, p_{T,ee}>30$ GeV, $N=9,832$）

CMS 系の $\|\eta\|<1.44$ 制限による幾何差を除いた同一バレル分母（$N=9,832$ 対、基準 Resolved 2e = $2,189/9,832 = 22.3\%$）での排他事前選別追加回収：
- **M1 (旧 CMS 2015)**: `+625` (**+6.4%**)
- **M3 (ATLAS 2021)**: `+1,010` (**+10.3%**)
- **M2a (新 CMS 2026 Two-track のみ)**: `+1,046` (**+10.6%**) — バレル内に揃えると M3（ATLAS 2021）とほぼ同等の 2-track 候補回収率を示す
- **M5 (ATLAS 2026, $p_T>0.5$ GeV)**: `+2,132` (**+21.7%**) — 軟飛跡回収で 2-track 候補を倍増
- **M2b (新 CMS 2026 Two+Single 併用)**: **`+4,791` (+48.7%)** — 2 本目の飛跡が失われた対を Single-track で大幅に拾い上げる
- **M4 (ATLAS 2023 完全)**: `+0` (**+0.0%**, 適用範囲外)

---

## 4. 信号領域 2：高 $p_T$ オンシェル $Z\to e^+e^-$ 領域 ($p_{T,Z}^{\mathrm{true}}>450$ GeV, $66<m_{ee}^{\mathrm{true}}<116$ GeV) の定量比較

- **信号試料**: ATLAS 13 TeV Geant4 `DAOD_PHYSLITE` `Sh_2211_Zee_maxHTpTV2_CVetoBVeto`（`recid=80010`, 3 ファイル 150,000 事象スキャン）
- **共通生成電子対分母**: $66 < m_{ee}^{\mathrm{true}} < 116$ GeV、$p_{T,ee}^{\mathrm{true}} > 450$ GeV（ATLAS 2023 Fig. 14(a) と同一定義）、両電子および対が EM アクセプタンス内 → **全分母 $N_{\mathrm{full}} = 742$ 対**（**Held-out 25% テスト分母 $N_{\mathrm{test}} = 186$ 対**）
- **生成運動学（10% / 中央値 / 90% 分位）**: $\Delta R_{ee}^{\mathrm{true}} = 0.268 / 0.414 / 0.879$、$p_{T,ee}^{\mathrm{true}} = 463.6 / 549.4 / 821.8$ GeV、$m_{ee}^{\mathrm{true}} = 83.8 / 90.8 / 95.0$ GeV、$z = 0.041 / 0.203 / 0.430$
- **基準**: 標準 2 電子再構成 `ATLAS Resolved 2e (pT>25 GeV, LHMedium)` = **$530 / 742 = 71.4\%\ (+1.7/-1.8\%)$**（Test: $131 / 186 = 70.4\%\ (+3.5/-3.7\%)$、条件付き ID 効率 $131/142 = 92.3\%$）— ATLAS 2023 Fig. 14(a) の $p_{T,Z}\approx 500\text{--}800$ GeV 帯（~67–70%）と整合。

### 表 4.1 高 $p_T$ オンシェル $Z\to e^+e^-$ 領域における 5 手法比較（根拠 CSV: `results/five_method_summary.csv`）

| 手法 | 再現できた段階 | 段階 | 通過数／分母（排他追加） | 排他追加効率（68% CP 区間） | 候補条件付き ID 効率 (Test) | 結合効率: Resolved + Merged (Test, 68% CP) | Test ROC AUC | 備考・未測定理由 |
|---|---|---|---|---|---|---|---|---|
| **M0: 標準 2 電子** | 公開実装（PHYSLITE 公式フラグ） | 基準 Resolved 2e (`pT>25, LHMedium`) | 530 / 742 (Full)<br>131 / 186 (Test) | **71.4%** (+1.7/−1.8)<br>**70.4%** (+3.5/−3.7) | 131 / 142 (**92.3%**) | **70.4%** (+3.5/−3.7) | — | ATLAS 2023 §4 基準と整合 |
| **M1: 旧 CMS 2015** [移植] | 論文事前選別を再実装（移植） | 排他事前選別<br>（診断: $m_{ee}<1.5$ 解除） | **7 / 742** (Full)<br>19 / 742 (窓解除) | **+0.9%** (+0.5/−0.3)<br>+2.6% (+0.7/−0.6) | — | **71.0%** (+3.5/−3.7)<br>**（適用範囲外）** | — | 低質量専用窓 $m_{ee}<1.5$ GeV によりオンシェル $Z$ ではほぼ脱落（解除しても 2.6% 止まり） |
| **M2a: 新 CMS 2026 Two-track のみ** [移植] | 論文事前選別（移植）＋公開変数代理モデル | 排他事前選別<br>最終代理 ID (10% FPR) | 50 / 742 (Full)<br>**13 / 186** (Test) | **+6.7%** (+1.1/−0.9)<br>**+7.0%** (+2.4/−1.9) | 13 / 14 (**92.9%**) | 78.0% [事前選別]<br>**77.4%** (+3.2/−3.5) [代理ID] | **0.940** | $\Delta R \in [0.15, 0.35]$ で強く回収（バレル 647 対では 50/647 = +7.7%）。CMS 公開 XML 信号は**未測定** |
| **M2b: 新 CMS 2026 Two+Single 併用** [移植] | 論文事前選別（移植）＋公開変数代理モデル | 排他事前選別<br>最終代理 ID (10% FPR) | 140 / 742 (Full)<br>**22 / 186** (Test) | **+18.9%** (+1.5/−1.5)<br>**+11.8%** (+2.9/−2.4) | 22 / 37 (**59.5%**) | 90.3% [事前選別]<br>**82.3%** (+2.9/−3.3) [代理ID] | 0.773 (1trk部) | **5 手法中最高の結合回収効率（82.3%）**。高非対称崩壊（$z<0.1$）で 2 本目の電子を失った $Z$ を Single-track が追加回収（+4.8%） |
| **M3: ATLAS 2021** | 原論文 §4 事前選別 | 排他事前選別<br>最終代理 ID | 30 / 742 (Full)<br>10 / 186 (Test) | **+4.0%** (+0.9/−0.7)<br>**+5.4%** (+2.2/−1.6) | — | **75.8%** (+3.3/−3.6) [事前選別のみ]<br>*代理ID未学習* | — | Train 分割の信号候補が 15 件 (<20) のため代理 BDT 未学習（事前選別効率のみ報告） |
| **M4: ATLAS 2023 App. A.1** | 小半径ジェット完全事前選別（10/11 変数実在） | 排他事前選別<br>最終代理 ID | **25 / 742** (Full)<br>6 / 186 (Test) | **+3.4%** (+0.8/−0.7)<br>**+3.2%** (+1.9/−1.3) | — | **73.7%** (+3.4/−3.6) [事前選別のみ]<br>*代理BDT未学習* | — | **適用範囲内**: $\Delta R\in[0.20,0.30]$ では結合効率を **82–85%→94–95% (+9.5–11.8%)** へ押し上げ、**同時に全高 $p_T$ 背景の 99.99%（7,450/7,451）を事前選別のみで除去**（残存背景 1 件のため二次代理 BDT 未学習）。文献値: 結合 ~80% ($p_{T,Z}>450$ GeV, 1–3 TeV 優勢) |
| **M5: ATLAS 2026 LightGBM 相当** | 論文事前選別（$p_T>0.5$）＋5 pointing 代理 HistGBDT | 排他事前選別<br>最終代理 ID (10% FPR) | 56 / 742 (Full)<br>**11 / 186** (Test) | **+7.5%** (+1.1/−1.0)<br>**+5.9%** (+2.3/−1.7) | 11 / 16 (**68.8%**) | 79.0% [事前選別]<br>**76.3%** (+3.2/−3.5) [代理ID] | **0.943** | 低質量向け手法だが高 $p_T$ $Z$ の $\Delta R < 0.4$ 領域でも 2-track 候補を安定回収（AUC 0.943） |

---

## 5. 背景種別ごとの誤識別率（単電子・QCD ジェット・即発光子を厳密分離）

根拠 CSV: `results/five_method_background_fpr.csv`（すべて Held-out 25% テスト分割、同一の背景種別ごとの全候補分母で計算）

### 表 5.1 ATLAS `DAOD_PHYSLITE` 上の背景種別誤識別率（事前選別通過率 / 最終代理 ID 全候補 FPR）

| 領域 | 手法 | 単独電子 ($W\to e\nu$)<br>事前選別 → 最終 FPR | QCD ジェット (JZ2 / JZ5)<br>事前選別 → 最終 FPR | 即発光子 ($\gamma$+jets)<br>事前選別 → 最終 FPR |
|---|---|---|---|---|
| **低質量** | **M1: 旧 CMS 2015** [移植] | 0.19% (4/2,061) → *事前選別のみ* | 0.03% (1/3,646) → *事前選別のみ* | 0.10% (3/2,904) → *事前選別のみ* |
| **低質量** | **M2a: 新 CMS 2026 Two-track** [移植] | 0.87% (18/2,061) → **0.000%** (0/2,061) | 0.11% (4/3,646) → **0.055%** (2/3,646) | 0.03% (1/2,904) → **0.000%** (0/2,904) |
| **低質量** | **M2b: 新 CMS 2026 併用** [移植] | 57.6% (1,188/2,061) → **5.10%** (条件付き 8.84%) | 0.14% (5/3,646) → **0.055%** (2/3,646) | 1.24% (36/2,904) → **0.138%** (4/2,904) |
| **低質量** | **M3: ATLAS 2021** [代理] | 1.50% (31/2,061) → **0.194%** (条件付き 12.9%) | 0.27% (10/3,646) → **0.027%** (1/3,646) | 1.07% (31/2,904) → **0.000%** (0/2,904) |
| **低質量** | **M4: ATLAS 2023 App. A.1** | 0.00% (0/2,061) → **0.000%** | 0.00% (0/3,646) → **0.000%** | 0.00% (0/2,904) → **0.000%** |
| **低質量** | **M5: ATLAS 2026** [代理] | 5.48% (113/2,061) → **0.485%** (条件付き 8.85%) | 0.82% (30/3,646) → **0.000%** (0/3,646) | 4.27% (124/2,904) → **0.103%** (3/2,904) |
| **高 $p_T$ $Z$** | **M1: 旧 CMS 2015** [移植] | 0.91% (3/329) → *事前選別のみ* | 3.36% (126/3,750) → *事前選別のみ* | 0.77% (26/3,372) → *事前選別のみ* |
| **高 $p_T$ $Z$** | **M2a: 新 CMS 2026 Two-track** [移植] | 3.04% (10/329) → **1.82%** (6/329) | 3.76% (141/3,750) → **0.213%** (8/3,750) | 0.27% (9/3,372) → **0.059%** (2/3,372) |
| **高 $p_T$ $Z$** | **M2b: 新 CMS 2026 併用** [移植] | 69.6% (229/329) → **9.42%** (条件付き 13.5%) | 3.87% (145/3,750) → **0.213%** (8/3,750) | 1.90% (64/3,372) → **0.297%** (10/3,372) |
| **高 $p_T$ $Z$** | **M3: ATLAS 2021** | 3.65% (12/329) → *事前選別のみ* | 5.23% (196/3,750) → *事前選別のみ* | 3.74% (126/3,372) → *事前選別のみ* |
| **高 $p_T$ $Z$** | **M4: ATLAS 2023 App. A.1** | **0.00% (0/329)** → *事前選別で完全除去* | **0.00% (0/3,750)** → *事前選別で完全除去* | **0.03% (1/3,372)** → *事前選別で 99.97% 除去* |
| **高 $p_T$ $Z$** | **M5: ATLAS 2026** [代理] | 12.2% (40/329) → **9.12%** (30/329) | 10.9% (409/3,750) → **1.01%** (38/3,750) | 9.28% (313/3,372) → **0.415%** (14/3,372) |

### 表 5.2 CMS 実機公開実装（`ZprimeTo4l` @ `CMSSW_10_6_39`, ICEPP 実測 `E-005`）の背景誤識別率

| 手法・試料 | 再現段階 | 対象分母 | 通過数／分母 | 誤識別率 (68% CP) | 検証状況 |
|---|---|---|---|---|---|
| **M2 (CMS 2026 公開実装)**<br>CMS 2016 UL `WJetsToLNu` MiniAODSIM (`recid=69746`, 500 事象) | **公開実装を実行** (`CMSSW_10_6_39` + `ZprimeTo4l` @ `60cf035c`) | 全バレル電子 ($E_T\ge 20$ GeV): `NoneEt2` 57 個 (`HasTrk` 0 個)<br>うち `HEEP` 通過 23 個<br>うち $E_T\ge 200$ GeV: 0 個 | `16 / 57` (全 EB)<br>`4 / 23` (`passHEEP`)<br>`0 / 0` ($E_T\ge 200$) | **28.1%** (+6.6/−5.9)<br>**17.4%** (+10.3/−7.3)<br>*未測定（高 $H_T$ 3万事象実行中）* | 全 57 個で CMSSW C++ と `src/cms_merged_bdt.py` が **最大差 $2.84\times 10^{-8}$**、VID 判定 **57/57 一致**。高 $E_T$・`HasTrk` は ICEPP で `WJetsToLNu_HT-600To800` 30,000 事象を実行依頼中 |

---

## 6. コロキウム向けの図表・核心メッセージと、残る空欄を埋めるために必要なもの

### 6.1 作成した日本語図表（PDF＋300 dpi PNG、目視 QA 済）
- **`plots/fig6_five_method_eff_vs_dr.{pdf,png}`**: 横軸を $\Delta R_{ee}^{\mathrm{true}}$、縦軸を結合回収効率（Resolved + 排他 Merged）とし、**2 信号領域 × 2 選別段階（事前選別 vs 10% FPR 最終代理 ID）の 4 パネル**で試料・選別段階を厳密に揃えた比較図。
- **`plots/fig7_five_method_summary_and_bkg.{pdf,png}`**: 左パネルに 2 信号領域の結合回収効率（Resolved 基準＋排他 Merged 上積み、事前選別のみ・適用範囲外を明確に区別）、右パネルに背景 3 種（単独電子・QCD ジェット・即発光子）ごとの誤識別率を対数表示したサマリー図。

### 6.2 物理的な核心メッセージ（4 点）
1. **なぜ 5 手法で回収率が大きく変わるか**: 決定的な差は **(i) 2 本目の飛跡が失われた対を Single-track で拾うか（M2b のみ）**、**(ii) 軟飛跡 $p_T$ 下限（M3: 5 GeV → M5: 0.5 GeV で事前選別候補 2.3 倍）**、**(iii) 対象質量窓（M1 の $m_{ee}<1.5$ GeV、M4 の $60<m_{\mathrm{jet}}<120$ GeV）** の 3 設計軸にある。
2. **Two-track vs Single-track のトレードオフ（M2a vs M2b）**: Single-track の追加は低質量・高 $p_T$ $Z$ の双方で回収効率を大幅に引き上げる（低質量: +2.5% → +9.5%、高 $p_T$ $Z$: +7.0% → +11.8%）が、同時に **単独電子（$W\to e\nu$）の事前選別通過率が 1–3% → 58–70% へ急増する**ため、最終誤識別率を抑えるには Single-track 専用の精密 BDT（CMS 2026 の `NoneEt2`）が不可欠となる。
3. **ATLAS 2023（M4）の適用範囲外診断**: 低質量信号で M4 が 0% になるのは小半径ジェットが形成されないからではなく（97.6% で形成）、**オンシェル $Z$ 専用の質量・$p_T$ 窓（$p_T>450, 60<m<120, m_{\mathrm{cls}}>60$）による 100% 脱落**である。一方、適用範囲内の高 $p_T$ オンシェル $Z$ では $\Delta R\in[0.20, 0.30]$ で +10–12% を回収しつつ全背景 3 種を **99.99% 除去**する。
4. **ATLAS `DAOD_PHYSLITE` でのシャワー形状欠落の影響**: M5（ATLAS 2026）は事前選別で M3（ATLAS 2021）の 2.3 倍の候補を拾うが、PHYSLITE にはシャワー形状変数がないため 10% 単電子 FPR 較正下での条件付き代理 ID 効率は 23.4% に留まる（原論文の LightGBM 90% には標準シャワー形状変数が不可欠であることを定量的に裏付けている）。

### 6.3 残りの空欄（`未測定` / `入力不足`）を完全に埋めるために必要なもの

| 空欄・制約セル | 区分 | 完全に埋めるために必要な具体的試料・入力・モデル |
|---|---|---|
| **CMS 2026 (`ZprimeTo4l`) の実 CMS 信号効率**（低質量 $H\to\gamma^*\gamma$ / $X\to YY\to 4e$ および高 $p_T$ $Z\to ee$） | `未測定` | ICEPP Linux サーバー上の `CMSSW_10_6_39` で PYTHIA8 + Geant4 FullSim/FastSim により共通 LHE 信号（$H\to\gamma^*\gamma\to ee\gamma$, $X\to YY\to 4e$, 高 $p_T$ $Z\to ee$ 各 1,000〜5,000 事象）の MiniAODSIM を生成し、`run_pilot_miniaod_cfg.py` を適用する。 |
| **CMS 2026 の高 $E_T$（$\ge 200$ GeV）・`HasTrk` 背景誤識別率** | `実行中` | ICEPP サーバーで依頼中の `WJetsToLNu_HT-600To800`（`recid=69730`）30,000 事象 `setup_and_run_pilot.sh` の出力 zip を取り込んで集計する。 |
| **ATLAS 2021 / 2026 の正式 MVA / LightGBM 識別効率** | `入力不足` | ① 電子シャワー形状変数（`Reta, Rphi, weta2, Eratio, Rhad, wtots1, deltaEta1, deltaPhi2, eProbabilityHT`）を保持する `DAOD_EGAM` / full `AOD` 試料、② ATLAS 内部の学習済み MVA / LightGBM モデル重み（現在非公開）。 |
| **ATLAS 2023 App. A.1 の正式 BDT 識別効率**（特に $p_{T,Z} = 1\text{--}3$ TeV 帯） | `入力不足` | ① `n_constituent^jet` を保持する `DAOD_PHYS` / `AOD` 試料、② 非公開の $p_T$ 依存 $f_{\mathrm{jet}}^{\mathrm{EM}}$ / BDT 閾値関数と BDT 重み、③ 1–3 TeV 領域を高統計含む boosted $Z\to ee$ MC（例: $Z'/G^* \to ZZ/ZH$）。 |
| **旧 CMS 2015 の正式 MVA 識別効率** | `入力不足` | Run 1 8 TeV 相当の横方向シャワー形状＋$\rho$ を用いた旧 MVA モデル重み（非公開）。 |

---

## 7. 再実行手順（完全再現コマンド）

標準解析環境（Python 3.12.16, ROOT 6.40.04 XRootD, NumPy, SciPy, pandas, scikit-learn, Matplotlib）を使用：

```bash
# 1. 5手法比較の抽出・3分割学習・評価（CERN Open Data XRootD ストリーミング、約 9–10 分）
python -u scripts/run_five_method_comparison.py

# 2. 統計境界・重複除外の自動監査と数値サマリ出力（数秒）
python scripts/audit_five_method_outputs.py

# 3. コロキウム向け日本語プロット 2 種（PDF + 300 dpi PNG）の生成（約 10 秒）
python scripts/make_five_method_plots.py
```

**生成される根拠ファイル**:
- `results/five_method_summary.csv` — 全手法・全段階・両領域の `k/N`, 効率, 68% Clopper-Pearson 区間, 条件付き ID 効率, 結合効率, ROC AUC
- `results/five_method_eff_vs_dr.csv` — $\Delta R_{ee}^{\mathrm{true}}$ ビン別の事前選別・最終代理 ID 結合効率と誤差
- `results/five_method_background_fpr.csv` — 単電子・QCD ジェット・即発光子別の事前選別率・条件付き FPR・全候補 FPR
- `results/five_method_meta.json` — 試料統計・生成運動学分位点・ATLAS 2023 適用範囲外分解・バレル統一診断
- `plots/fig6_five_method_eff_vs_dr.{pdf,png}`, `plots/fig7_five_method_summary_and_bkg.{pdf,png}`

