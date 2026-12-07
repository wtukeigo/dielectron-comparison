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

## Step 3: 結果の共有

完走すると `$WORK_DIR/pilot_output/` に以下の 3 つの軽量ファイルが生成されます：

1. `pilot_summary.json` — 事象数、EB 電子数、`HasTrk` / `NoneEt2` カテゴリ内訳、20UL16 WP（`0.606` / `0.667`）通過率
2. `pilot_electrons.csv` — 各 EB 電子の入力変数（6 + 5 変数）と CMSSW `GBRForest` BDT スコア（手元のスタンドアロン Python 実装 `src/cms_merged_bdt.py` と 1 事象ずつ厳密照合するため）
3. `pilot_cmsrun.log` — ビルド・実行ログ（エラーや GlobalTag 警告の有無確認用）

この 3 ファイル（合計数百 KB 程度）を共有いただければ、そのまま本リポジトリの `results/` へ取り込んで検証・図表化できます。

---

## （任意・余力がある場合）追加実験案

- **背景統計の拡大**: `MAX_EVENTS=5000` に変えて実行（数分程度）。
- **エラーが出た場合**: `ZprimeTo4l` の `EgammaAnalysis/ElectronTools` や `EgammaPostRecoTools` ビルドで特定ファイルが失敗した場合は、`pilot_cmsrun.log` または標準エラー出力をそのまま送っていただければこちらでパッチを用意します。
- **Phase 3（信号 MC $pp \to X \to YY \to 4e$ パイロット生成）**: Phase 2 の `cmsRun` 完走が確認できた段階で、別途最小の PYTHIA8 + CMSSW 生成 cfg（各質量点 500〜1,000 事象）を追加する予定です。
