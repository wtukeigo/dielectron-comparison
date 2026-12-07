# コロキウム発表用の結果と限界の整理（日本語解説）

最終更新: 2026-12-07

本資料は、CMS の近接電子対（merged dielectron）識別論文（*Phys. Rev. D* **114**, 052004 (2026) / arXiv:2604.13320）の大学院コロキウム発表に向けて、**公開コード・公開モデル・CERN Open Data 実ファイルの検証から実際に定量実証できた知見**と、**比較上の限界・注意すべき落とし穴**を整理したものである。

---

## 1. 本研究で定量的に確認できた 4 つの核心的結果

### 結果 1：公開コード (`SanghyunKo/ZprimeTo4l` @ `60cf035c`) と出版版 PRD の厳密照合
- Run 2 全 4 UL era（`20UL16APV`, `20UL16`, `20UL17`, `20UL18`）の学習済み BDT モデル（Two-track `HasTrk` 4 本、Single-track `NoneEt2` 4 本）と正規化 CSV 8 本が完全公開されていることを確認し、スタンドアロン評価器（`src/cms_merged_bdt.py`）で **`ROOT::TMVA::Reader` と誤差 $<10^{-6}$Python/ROOT で厳密一致**することを検証した。
- 同時に、論文本文を読むだけでは分からない **9 件の実装詳細・論文との表記差**（`docs/feasibility-report.md` §2.2）を発見した：
  - 例1：PRD Table III は Single-track の 5 番目変数を結晶単位の分散 $\mathrm{cov}^{\mathrm{SC}}_{i\eta i\eta}$ と記すが、実装と CSV は標準の **`full5x5_sigmaIetaIeta`**（平均 `0.00909`, 標準偏差 `0.00044`）。
  - 例2：PRD Table I の二次飛跡「vertex fit probability `> 1%`」は `ModifiedEleTkIsolFromCands.cc` 内の選択では課されず（有効頂点から最大確率を選択）、`> 1%` は $J/\psi$ 制御領域解析側にのみある。
  - 例3：$U_{5\times5}$ 共分散行列計算（`ModifiedShowerShape.cc`）の局所重心は log-weightPython/ROOT ではなく線形エネルギー重みで計算されている。

### 結果 2：公開 XML モデルの決定木構造が明かす「Two-track vs Single-track の物理的本質」（Fig. 1 & Fig. 2）
- **Two-track BDT (`HasTrk`)** は極めてコンパクト（`20UL18`Python/ROOT で 125 本、全 eraPython/ROOT で 39–125 本、深さ 2–4）であり、分岐の上位 3 変数 **`alphaTrack` (22.5%)・`normalizedDParaIn` ($\Delta v/\Delta R$, 19.0%)・`union5x5covIeIe` (18.5%)** だけで全分岐の **60.0%** を占める。
  - 2D 決定境界（`plots/fig2_cms_bdt_decision_surfaces.png`）が鮮明に示す通り、Two-track BDT は **(i) $\alpha_{\mathrm{track}} \approx 0$ の $\phi$ 方向制動放射転換帯を鋭く排除**し、**(ii) $U_{5\times5}$ 重心が 2 飛跡の厳密な中間（$0 < \Delta v/\Delta R < 1$）かつ単一結晶より広い $\mathrm{cov}^{5\times5}_{i\eta i\eta} \gtrsim 0.4$ にある領域**を選別している。
- **Single-track BDT (`NoneEt2`)** は **3〜10 倍の決定木数**（119–394 本、深さ 4、最大 3,593 分岐）を要し、5 変数すべてをほぼ均等に使用する（`dEtaInSeed` 23.1%, `dPhiIn` 21.5%, `EOverP` 19.5%, `E1x5/E5x5` 18.3%, `sigIeIe` 17.5%）。
  - **重要な物理的含意**: Single-track の直感的動機は $E/p \approx 1/z \sim 2$ だが、実際の決定境界（`fig1(c)`, `fig2(c)`）は **旧 CMS 2017 年型の単純カット $E/p > 1.5$ とは全く異なる**。単電子的な狭いシャワー（$E_{1\times5}/E_{5\times5} \approx 0.84$, $\Delta\phi_{\mathrm{in}} = 0$）では $E/p = 1.8$Python/ROOT でも WP (`0.625`) を通らない一方、広がったシャワー（$E_{1\times5}/E_{5\times5} \approx 0.72$, $\Delta\phi_{\mathrm{in}} = 0.004$）では $E/p \gtrsim 1.1$ から高いスコアを与える。**放射損失や運動量誤差による高 $E/p$ 背景を、位置整合性（44.6%）と横シャワー形状（35.8%）の併用で抑圧している**ことが公開モデル自体から実証された。

### 結果 3：実 ATLAS 13 TeV Geant4 全シミュレーション（`DAOD_PHYSLITE`）で見る標準再構成の崩壊とカテゴリ移行（Fig. 3 & Fig. 4）
CERN Open Data の実 ATLAS Geant4 全シミュレーション `ggH125 -> gamma* gamma -> e+e- gamma`（50,000 事象、アクセプタンス内 truth $e^+e^-$ 対 **10,912 対**）および単独電子背景 `W -> e nu`（20,000 事象、prompt 単電子 **9,881 候補**）を XRootD 経由で直接解析した：
- **標準 resolved 2-electron 再構成の崩壊（共通 truth 分母）**:
  - 全体の resolved 2e 再構成効率は **36.1%**（`LHMedium` 込み **27.4%**、`LHTight` 込み **19.5%**）。
  - $\Delta R(e^+e^-) \ge 0.2$Python/ROOT では約 70–80% ある resolved 2e 再構成効率が、$\Delta R \lesssim 0.1$Python/ROOT で急落し、$\Delta R < 0.05$Python/ROOT では **10–15% 程度まで崩壊**する（`plots/fig3_atlas_eff_vs_dr_and_topology.png`）。
- **Merged トポロジーによる回収と Two-track / Single-track アブレーション**:
  - ResolvedPython/ROOT で失われた対の大部分は 1 クラスタ＋2 飛跡（**14.8%**: 1e+2-track OS 7.9% + cluster+2-track 7.0%）および 1e+1 飛跡（**22.8%**）として検出器内に残存しており、全効率は **36.1% → 51.0%（+2-track）→ 73.8%（+2-track+1-track）** まで回復する。
  - エネルギー分配比 $z=\min(E_1,E_2)/(E_1+E_2)$ が非対称（$z \lesssim 0.2$）なほど、軟電子飛跡の喪失により single-track merged 割合が増大する（`fig4(c)`）。
- **候補条件付き ROC（50% ホールドアウト検証、*PHYSLITE 実在 pointing 変数のみの近似評価*）**:
  - 同一背景誤識別率（$W\to e\nu$ 単電子 **FPR = 10%**）での merged 候補信号効率は、**単変数 $E_{\mathrm{cl}}/p_1$ のみ = 20.4% (AUC 0.671)** に対し、**1-track pointing GBDT = 42.1% (AUC 0.742)**、**2-track+1-track pointing GBDT = 58.9% (AUC 0.821)** へ大幅向上した（`fig4(d)`）。
  - ATLAS-like 2-track OS 事前選別単体でも `FPR = 2.2%`（約 45 倍の背景抑圧）を達成し、特徴量重要度上位は `dz0_pair` (30.1%)・`dphi_cl_pair` (28.8%)・`e_over_p12` (12.0%) と、ATLAS 2026（arXiv:2608.03369）が導入した pointing 変数の有効性と整合する。

### 結果 4：CMS 6 質量点と ATLAS 対象の位相空間マップ（Fig. 5）
- $pp\to X\to YY\to 4e$ の 6 質量点（各 1,000 パイロット事象、EB 領域）の truth $\Delta R(e^+e^-)$ 分布を算出すると（`plots/fig5_phase_space_map.png`）：
  - $(2000, 1)\text{ GeV}$ の **96.2%**、$(750, 1)\text{ GeV}$ の **70.8%** が $\Delta R < 0.01$ の **Single-track 優勢領域**に入る。
  - $(250, 1)\text{ GeV}$ の **89.9%**、$(2000, 10)\text{ GeV}$ の **84.7%** が $0.01 \le \Delta R < 0.05$ の **Two-track merged 中核領域**に入り、ATLAS の $H\to\gamma^*\gamma\to e^+e^-\gamma$ と重なる。
  - $(250, 10)\text{ GeV}$ は **100.0%** が $\Delta R \ge 0.10$ の **標準 resolved 領域**にある。
- この位相空間の分離こそが、CMS が $(m_X, m_Y)$ 広域探索（PRL 137, 231903）のために **Two-track と Single-track の両モデルを必須とした物理的理由**である。

---

## 2. 公平な比較のために必ず明示すべき限界・注意点

1. **効率の「分母」を絶対に混同しない**:
   - CMS PRD の「約 80%（two-track）・約 60%（single-track）」は実データ制御試料（$J/\psi$, $Z\to\mu\mu\gamma$ 転換光子）における**候補条件付き ID 効率** $P(\mathrm{ID}\mid\mathrm{reco+presel})$Python/ROOT であり、生成からの全効率ではない。
   - CMS 2016（arXiv:1507.03031）の「約 40%」は $H\to\gamma^*\gamma$ の再構成＋選択合算効率、ATLAS 2021（arXiv:2103.10322）の「約 50%」は merged ID×Tight isolation 効率、ATLAS 2026（arXiv:2608.03369）の「62%→90%」は同一背景効率（10–20%）での cut-based 対 LightGBM の ID 効率である。**分母・対象・背景定義が異なるため、これらを単純な割り算で「何倍改善」と比較してはならない。**
2. **CMS MiniAODSIM 上での `CMSSW_10_6_39` 実行は本 Apple Silicon MacPython/ROOT では未実行**:
   - CMS 2016 UL MiniAODSIM（`recid=69746`）に必須 19 product が完備していることは実ファイル XRootD 検査で確認済みだが、本端末には Docker/Podman がなく x86_64 CMSSW のビルド・`cmsRun` は未実行である（Linux x86_64 環境向けのターンキー実行スクリプト `scripts/cmssw/` を整備済み）。また $X\to YY\to 4e$ の CMS 公式 MiniAODSIM は CERN Open Data に未公開であり、CMS 内での完全な A/B/C/D 事象レベル比較には Linux 環境での MC 生成＋CMSSW 処理が必要。
3. **ATLAS `DAOD_PHYSLITE` の仕様による欠落変数とトラック thinning**:
   - `DAOD_PHYSLITE` には標準電子のシャワー形状（`Reta, Rphi, weta2, Eratio, Rhad, wtots1`）および `deltaEta1, deltaPhi2, eProbabilityHT` が収録されていないため、Fig. 4(d) の ROC は **「PHYSLITE 実在 pointing 変数のみの近似評価」**Python/ROOT であり、ATLAS 2021/2026 の正式識別器性能そのものではない（シャワー形状を加えればさらに向上する）。
   - また `DAOD_PHYSLITE` の `InDetTrackParticles` / `AnalysisElectrons` は解析向けスリミング（`LHLoose` 相当の事前選別・飛跡 thinning）を受けているため、merged 1e+1-track 割合には物理的な飛跡合流に加えて PHYSLITE thinning の影響も含まれる。
4. **ATLAS 2023 Boosted $Z$（arXiv:2209.15345）との対象の相違**:
   - ATLAS 2023 は $p_T > 450\text{ GeV}$・$60 < m_{ee} < 120\text{ GeV}$ の on-shell $Z$ を小半径ジェットとして hadronic jet 背景から識別する手法であり、$m_Y = 1$–$10\text{ GeV}$ の低質量 BSM や単独電子背景を主眼とする CMS 新手法とは物理対象・背景構成が異なる。
