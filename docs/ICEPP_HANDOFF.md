# ICEPP サーバー実行ハンドオフ手順（Phase 2 / Phase 3）

このドキュメントは、ICEPP 等の Linux x86_64 環境（CVMFS / Apptainer 対応）で **CMS Merged Dielectron ID (`SanghyunKo/ZprimeTo4l`) の実 MiniAODSIM 動作確認（Phase 2）** を実行していただくための最小手順です。

- **CMS のアカウントやグリッド証明書は不要**です（公開 GitHub HTTPS ＋ CERN Open Data `eospublic.cern.ch` の匿名 XRootD のみ使用）。
- **想定所要時間**: 約 10〜15 分（ビルド 5〜10 分 ＋ 500 事象パイロット 1〜3 分）。
- **想定ディスク消費**: 作業ディレクトリ（`$WORK_DIR`）に約 1〜2 GB（出力 ROOT は数十 MB、共有ファイルは数 KB〜数百 KB）。

---

## Step 1: リポジトリの取得と環境確認（1 分）

```bash
git clone https://github.com/wtukeigo/dielectron-comparison.git
cd dielectron-comparison

# 実行環境の簡易チェック（x86_64, CVMFS CMS, cmssw-el7 または apptainer）
uname -m
ls /cvmfs/cms.cern.ch/cmsset_default.sh /cvmfs/cms.cern.ch/common/cmssw-el7 2>&1 || true
which apptainer singularity docker 2>&1 || true
```

---

## Step 2: Phase 2 パイロット実行（500 事象、推奨）

`CMSSW_10_6_39` は SLC7 (`slc7_amd64_gcc700`) 向けリリースです。ホストが EL8/EL9 の場合、以下のスクリプトは `/cvmfs/cms.cern.ch/common/cmssw-el7` または CVMFS 上の `el7` Apptainer イメージを自動検出してコンテナ内で実行します。

```bash
# 作業領域は十分な空きのある scratch / work ディレクトリを指定してください
WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot \
MAX_EVENTS=500 \
NPROC=4 \
bash scripts/cmssw/setup_and_run_pilot.sh
```

### もし `/cvmfs/cms.cern.ch` がマウントされていない場合（Apptainer 単体フォールバック）

CERN Open Data 公式の SLC7 + `CMSSW_10_6_30` イメージを ApptainerPython/ROOT で直接起動して実行できます（初回のみイメージ取得に数分・~15 GB のキャッシュが必要なので `APPTAINER_CACHEDIR` を scratch へ指定推奨）：

```bash
export APPTAINER_CACHEDIR=/tmp/$USER/apptainer_cache
apptainer exec -B "$PWD" -B "/tmp/$USER" \
  docker://cmsopendata/cmssw_10_6_30-slc7_amd64_gcc700:latest \
  bash -c "cd $PWD && WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot MAX_EVENTS=500 bash scripts/cmssw/setup_and_run_pilot.sh"
```

---

## Step 3: 高統計・高 $E_T$ 実行（20,000〜30,000 事象、推奨）

500 事象の動作確認が終わった後、`HasTrk`（Two-track カテゴリ）および $E_T \ge 200$ GeV 領域での 10% FPR 動作点を実測するために、**高 $H_T$ ビンの `WJetsToLNu_HT-600To800`（`recid=69730`、1 ファイル 46,247 事象）**で 30,000 事象実行します。

- すでにビルド済みの `WORK_DIR` をそのまま指定すれば、`CMSSW_10_6_39` と `ZprimeTo4l` のビルドはスキップされます。
- 想定所要時間: 初期条件 DB 読込 約 7 分 ＋ イベントループ（30,000 事象 @ ~150 事象/秒）約 3〜4 分 ＝ **計 10〜12 分程度**。
- 出力 EDM ROOT は必須 4 ブランチのみに絞っているため、30,000 事象でも数十〜百 MB 程度、共有用 zip は数 MB 以下です。

```bash
git pull

# 既存ビルド済みの WORK_DIR を指定するとビルドをスキップできます
WORK_DIR=/tmp/$USER/cmssw_dielectron_pilot \
SAMPLE=wjets_ht600to800 \
MAX_EVENTS=30000 \
bash scripts/cmssw/setup_and_run_pilot.sh
```

完了すると `$WORK_DIR/pilot_output_wjets_ht600to800_30000/dielectron_wjets_ht600to800_30000.zip`（`pilot_summary.json`, `pilot_electrons.csv`, `pilot_cmsrun.log` の 3 点入り）が自動生成されるので、その zip ファイル 1 つを共有してください。

- ※ もし `SAMPLE=wjets_ht600to800` ではなく inclusive 版で 30,000 事象を回す場合は `SAMPLE=wjets_inclusive`、中間 $H_T$ ビンなら `SAMPLE=wjets_ht400to600` を指定できます（全事象処理は `MAX_EVENTS=-1`）。
- ※ `inspect_pilot_output.py` は `CMSSW_10_6_X` 既定の Python 2.7 (`python`) と Python 3 の両対応に修正済みで、`_numEvent<N>.root` 出力名の自動検出と `prunedGenParticles` に対する truth matching も自動で実行されます。

---

## Step 4: 結果の共有

完走すると `$WORK_DIR/pilot_output_<RUN_TAG>/` に以下の 3 つの軽量ファイルと、それらをまとめた zip アーカイブが生成されます：

1. `pilot_summary.json` — 事象数、EB 電子数、`HasTrk` / `NoneEt2` カテゴリ内訳、truth-matched prompt / $E_T \ge 200$ GeV / `ModHEEP` 別の 20UL16 WP 通過率
2. `pilot_electrons.csv` — 各 EB 電子の入力変数（6 + 5 変数）、truth matching 情報、および CMSSW `GBRForest` BDT スコア
3. `pilot_cmsrun.log` — 実行ログ（エラーや GlobalTag 警告の有無確認用）

自動生成された `dielectron_<RUN_TAG>.zip` を共有いただければ、そのままローカル側で厳密照合・プロット化できます。

---

## Step 5: 本番キャンペーン — CMS Geant4 FullSim 信号 MC 生成＋背景 3 種＋5手法一括抽出

実 CMS 検出器（`CMSSW_10_6_39`, Geant4 FullSim `NoPileUp`）上で **公式 `ZprimeTo4l` 実装（M2a/M2b）と他 4 手法を同一の生成電子対分母で高統計比較する**ためのターンキースクリプト `scripts/cmssw/run_icepp_cms_campaign.sh` を用意しました。

- すべての信号サンプルは CMSSW 内蔵の `Pythia8GeneratorFilter`（`TuneCP5`）を使用するため、**外部グリッドパックや追加ダウンロードは一切不要**です。
- 中間の大容量 ROOT（`GEN-SIM`, `RAW`, `MINIAODSIM`）は CSV/JSON 抽出直後に自動削除するため、**ディスク消費はピーク時でも 2〜3 GB 程度**に収まります。
- 既存のビルド済み `WORK_DIR` をそのまま指定すればビルドはスキップされます。

### 5.1 まず 2 分のスモークテスト（必須推奨）

最初に各 20 事象だけ流して、エラー 0 での完走と 1 事象あたりの実行秒数を確認します：

```bash
cd dielectron-comparison
git pull

WORK_DIR=<前回と同じ作業ディレクトリ> \
MODE=smoke \
NPROC=8 \
bash scripts/cmssw/run_icepp_cms_campaign.sh
```

完了後に作成される `cms_campaign_smoke_fullsim.zip` がエラー 0 であれば、そのまま本番統計へ進めます。

### 5.2 本番 A：公式 CMS 2016 UL 背景 3 種（シミュレーション不要、計 25〜30 分）

CERN Open Data の公式 CMS Geant4 FullSim MiniAODSIM から、単電子（`WJetsToLNu_HT-600To800` 30,000 事象）・QCD ジェット（`QCD_HT500to700` 20,000 事象）・即発光子（`GJets_HT-600ToInf` 20,000 事象）の 3 種を XRootD ストリーミングで一括評価します：

```bash
WORK_DIR=<前回と同じ作業ディレクトリ> \
MODE=bkg \
NPROC=8 \
bash scripts/cmssw/run_icepp_cms_campaign.sh
```

出力アーカイブ: `$WORK_DIR/cms_campaign_bkg_fullsim/cms_campaign_bkg_fullsim.zip`

### 5.3 本番 B：CMS Geant4 FullSim 信号 MC 生成（統計的に十分な推奨設定）

- **低質量〜超ブースト $pp\to X\to YY\to 4e$（CMS PRD Fig. 4 の全 6 質量点）**: 各 **2,000 事象**（1 事象あたり 2 対 → **計 24,000 電子対、バレル内 ~18,000 対**、各 $\Delta R$ ビン誤差 $\pm 0.5\text{--}1.5\%$）
- **高 $p_T$ オンシェル $Z\to e^+e^-$ + jet**: `Zee_pT400` **3,000 事象** ＋ `Zee_pT800` **2,000 事象**（**計 5,000 事象、$p_{T,Z}=450\text{--}2000$ GeV**）

一括実行（8 スレッドで約 3〜5 時間見込み、夜間バックグラウンド実行向き）：
```bash
WORK_DIR=<前回と同じ作業ディレクトリ> \
MODE=signal \
SIM_MODE=fullsim \
N_SIG_EVENTS=2000 \
N_ZEE400_EVENTS=3000 \
N_ZEE800_EVENTS=2000 \
NPROC=8 \
bash scripts/cmssw/run_icepp_cms_campaign.sh
```

複数ジョブ・複数端末で並列分割して短縮したい場合は、`SAMPLES` で質量点を分けて同時実行できます（例：4 並列なら約 1 時間）：
```bash
WORK_DIR=<作業Dir> MODE=signal SAMPLES="mX250_mY1 mX250_mY10" NPROC=4 bash scripts/cmssw/run_icepp_cms_campaign.sh
WORK_DIR=<作業Dir> MODE=signal SAMPLES="mX750_mY1 mX750_mY10" NPROC=4 bash scripts/cmssw/run_icepp_cms_campaign.sh
WORK_DIR=<作業Dir> MODE=signal SAMPLES="mX2000_mY1 mX2000_mY10" NPROC=4 bash scripts/cmssw/run_icepp_cms_campaign.sh
WORK_DIR=<作業Dir> MODE=signal SAMPLES="Zee_pT400 Zee_pT800" NPROC=4 bash scripts/cmssw/run_icepp_cms_campaign.sh
```

- ※ もし CPU 時間の制約で FullSim が長すぎる場合、`SIM_MODE=fastsim` にすると約 10 倍高速に完走しますが、ECAL 結晶 $U_{5\times5}$ シャワー形状と近接飛跡再構成の再現性のため **第一候補は `SIM_MODE=fullsim`（Geant4 FullSim NoPileUp）** です。

完了後に自動作成される `cms_campaign_bkg_fullsim.zip` と `cms_campaign_signal_fullsim.zip`（各数 MB 程度）を共有いただければ、ローカル側で CMS 実機 5 手法比較図・PRD Fig. 4 再現図・ATLAS vs CMS 対照表まで一気に仕上げます。

---

## （任意・余力がある場合）トラブル時の確認

- **背景統計の拡大**: `MAX_EVENTS=5000` に変えて実行（数分程度）。
- **エラーが出た場合**: `ZprimeTo4l` の `EgammaAnalysis/ElectronTools` や `EgammaPostRecoTools` ビルドで特定ファイルが失敗した場合は、`pilot_cmsrun.log` または標準エラー出力をそのまま送っていただければこちらでパッチを用意します。
- **Phase 3（信号 MC $pp \to X \to YY \to 4e$ パイロット生成）**: Phase 2 の `cmsRun` 完走が確認できた段階で、別途最小の PYTHIA8 + CMSSW 生成 cfg（各質量点 500〜1,000 事象）を追加する予定です。
