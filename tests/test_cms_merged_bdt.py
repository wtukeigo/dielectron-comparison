"""Unit tests verifying exact agreement of standalone MergedMvaModel with ROOT TMVA."""

from __future__ import annotations

import math
import os
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from cms_merged_bdt import WORKING_POINTS, load_cms_models

DATA_DIR = pathlib.Path(os.environ.get("ZPRIME_DATA_DIR", "external/ZprimeTo4l/MergedLepton/data"))


def _require_zprime_data() -> pathlib.Path:
    if not (DATA_DIR / "HasTrk_EB_20UL18.xml").exists():
        pytest.skip(
            f"ZprimeTo4l XML/CSV models not found at {DATA_DIR}. "
            "Clone https://github.com/SanghyunKo/ZprimeTo4l into external/ZprimeTo4l "
            "at commit 60cf035c16e40d2477dbca5541b693a57da34ead (see README.md)."
        )
    return DATA_DIR


def test_load_all_eras_and_finite_scores() -> None:
    data_dir = _require_zprime_data()
    rng = np.random.default_rng(42)
    for era in WORKING_POINTS:
        two_trk, one_trk, wp = load_cms_models(era=era, data_dir=data_dir)
        assert two_trk.n_vars == 6
        assert one_trk.n_vars == 5
        assert two_trk.n_trees > 0
        assert one_trk.n_trees > 0
        assert 0.5 < wp["HasTrk"] < 0.7
        assert 0.5 < wp["NoneEt2"] < 0.7

        x2 = two_trk.mean + rng.normal(0.0, 1.0, size=(32, 6)) * two_trk.std
        s2 = two_trk.predict_score(x2)
        assert s2.shape == (32,)
        assert np.all(np.isfinite(s2))
        assert np.all((s2 > 0.0) & (s2 < 1.0))

        x1 = one_trk.mean + rng.normal(0.0, 1.0, size=(32, 5)) * one_trk.std
        s1 = one_trk.predict_score(x1)
        assert s1.shape == (32,)
        assert np.all(np.isfinite(s1))
        assert np.all((s1 > 0.0) & (s1 < 1.0))


def test_cross_check_against_root_tmva_reader() -> None:
    """Cross-check exact tree responses against ROOT::TMVA::Reader if PyROOT is available."""
    data_dir = _require_zprime_data()
    try:
        from array import array
        import ROOT
    except ImportError:
        pytest.skip("PyROOT not available in this environment")

    ROOT.TMVA.Tools.Instance()
    rng = np.random.default_rng(12345)

    for era in ("20UL16", "20UL18"):
        two_trk, one_trk, _ = load_cms_models(era=era, data_dir=data_dir)
        for model in (two_trk, one_trk):
            reader = ROOT.TMVA.Reader("!Color:Silent")
            bufs = [array("f", [0.0]) for _ in range(model.n_vars)]
            for i in range(model.n_vars):
                reader.AddVariable(f"f{i}", bufs[i])
            reader.BookMVA("BDT", str(model.xml_path))

            x = model.mean + rng.normal(0.0, 1.0, size=(50, model.n_vars)) * model.std
            z = model.standardize(x)
            raw_py = model.predict_raw(x)
            score_py = model.predict_score(x)

            # TMVA Grad BDT returns tanh(raw) = 2/(1 + exp(-2*raw)) - 1,
            # while CMSSW GBRForest returns raw and MergedMvaEstimator applies sigmoid(raw).
            max_diff = 0.0
            for row_i in range(x.shape[0]):
                for j in range(model.n_vars):
                    bufs[j][0] = float(z[row_i, j])
                tmva_out = float(reader.EvaluateMVA("BDT"))
                expected_tmva = math.tanh(float(raw_py[row_i]))
                max_diff = max(max_diff, abs(tmva_out - expected_tmva))
                recovered_raw = math.atanh(max(-0.9999999, min(0.9999999, tmva_out)))
                recovered_score = 1.0 / (1.0 + math.exp(-recovered_raw))
                assert abs(recovered_score - float(score_py[row_i])) < 1e-6

            assert max_diff < 1e-6, f"Max diff vs TMVA::Reader was {max_diff} for {model.xml_path}"
