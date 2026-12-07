"""Exact standalone evaluator for the published CMS Merged Electron BDT models.

Implements the exact preprocessing (StandardScaler from CSV) and tree traversal
(TMVA XML exported by xgboost2tmva.py + sigmoid response) used in
SanghyunKo/ZprimeTo4l (commit 60cf035c16e40d2477dbca5541b693a57da34ead):
  - MergedLepton/src/MergedMvaEstimator.cc
  - MergedLepton/python/Identification/mergedElectronID_20UL*_cff.py
  - MergedLepton/plugins/cuts/GsfEleDPtOverPtCut.cc
"""

from __future__ import annotations

import math
import pathlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np

# Exact era-by-era working points from MergedLepton/python/Identification/mergedElectronID_20UL*_cff.py
# Chosen in CMS PRD 114, 052004 (2026) to retain ~10% prompt single-electron background efficiency.
WORKING_POINTS: Dict[str, Dict[str, float]] = {
    "20UL16APV": {"HasTrk": 0.583, "NoneEt2": 0.674},
    "20UL16": {"HasTrk": 0.606, "NoneEt2": 0.667},
    "20UL17": {"HasTrk": 0.580, "NoneEt2": 0.632},
    "20UL18": {"HasTrk": 0.595, "NoneEt2": 0.625},
}

# Exact feature order from MergedLepton/interface/MergedMvaEstimator.h & MergedMvaEstimator.cc
TWO_TRACK_FEATURES: Tuple[str, ...] = (
    "alphaCalo",
    "union5x5covIeIe",
    "union5x5dEtaIn",
    "union5x5dPhiIn",
    "alphaTrack",
    "normalizedDParaIn",
)

SINGLE_TRACK_FEATURES: Tuple[str, ...] = (
    "full5x5_sigIeIe",
    "full5x5_E1x5oE5x5",
    "dEtaInSeed",
    "dPhiIn",
    "EOverP",
)


@dataclass(frozen=True)
class _TreeArrays:
    """Compact array representation of a single TMVA decision tree."""

    ivar: np.ndarray  # int32: feature index (>=0) or -1 for leaf
    cut: np.ndarray  # float64: split threshold (x < cut -> left, else right)
    left: np.ndarray  # int32: left child index
    right: np.ndarray  # int32: right child index
    res: np.ndarray  # float64: leaf value


def _parse_tmva_tree(tree_elem: ET.Element) -> _TreeArrays:
    ivars: List[int] = []
    cuts: List[float] = []
    lefts: List[int] = []
    rights: List[int] = []
    ress: List[float] = []

    def visit(node: ET.Element) -> int:
        idx = len(ivars)
        ivar = int(node.attrib["IVar"])
        cut = float(node.attrib["Cut"])
        res = float(node.attrib["res"])
        ivars.append(ivar)
        cuts.append(cut)
        lefts.append(-1)
        rights.append(-1)
        ress.append(res)
        if ivar >= 0:
            children = list(node)
            left_child = None
            right_child = None
            for ch in children:
                pos = ch.attrib.get("pos")
                if pos == "l":
                    left_child = ch
                elif pos == "r":
                    right_child = ch
            if left_child is None or right_child is None:
                raise ValueError(f"Internal node missing l/r child at depth {node.attrib.get('depth')}")
            lefts[idx] = visit(left_child)
            rights[idx] = visit(right_child)
        return idx

    root_node = tree_elem.find("Node")
    if root_node is None:
        raise ValueError("BinaryTree element has no root Node")
    visit(root_node)
    return _TreeArrays(
        ivar=np.asarray(ivars, dtype=np.int32),
        cut=np.asarray(cuts, dtype=np.float64),
        left=np.asarray(lefts, dtype=np.int32),
        right=np.asarray(rights, dtype=np.int32),
        res=np.asarray(ress, dtype=np.float64),
    )


class MergedMvaModel:
    """Standalone exact evaluator for a CMS MergedMvaEstimator (XML + CSV pair)."""

    def __init__(self, xml_path: str | pathlib.Path, csv_path: str | pathlib.Path) -> None:
        self.xml_path = pathlib.Path(xml_path)
        self.csv_path = pathlib.Path(csv_path)

        # Load standardization parameters identically to MergedMvaEstimator.cc
        lines = [ln.strip() for ln in self.csv_path.read_text().splitlines() if ln.strip()]
        if len(lines) < 2:
            raise ValueError(f"Expected 2 lines (mean, std) in {self.csv_path}")
        self.mean = np.asarray([float(x) for x in lines[0].split()], dtype=np.float64)
        self.std = np.asarray([float(x) for x in lines[1].split()], dtype=np.float64)
        if self.mean.shape != self.std.shape:
            raise ValueError(f"Mismatched mean/std shapes in {self.csv_path}")

        # Parse TMVA XML exported by xgboost2tmva.py
        root = ET.parse(self.xml_path).getroot()
        variables = root.find("Variables")
        if variables is None:
            raise ValueError(f"Missing <Variables> in {self.xml_path}")
        self.n_vars = int(variables.attrib["NVar"])
        if self.n_vars != self.mean.shape[0]:
            raise ValueError(
                f"XML NVar={self.n_vars} does not match CSV length={self.mean.shape[0]}"
            )

        weights = root.find("Weights")
        if weights is None:
            raise ValueError(f"Missing <Weights> in {self.xml_path}")
        self.trees: List[_TreeArrays] = [
            _parse_tmva_tree(bt) for bt in weights.findall("BinaryTree")
        ]
        self.boost_weights = np.asarray(
            [float(bt.attrib.get("boostWeight", "1.0")) for bt in weights.findall("BinaryTree")],
            dtype=np.float64,
        )

    @property
    def n_trees(self) -> int:
        return len(self.trees)

    def standardize(self, x: np.ndarray) -> np.ndarray:
        """Apply StandardScaler identically to MergedMvaEstimator.cc (float32 cast as in C++)."""
        arr = np.asarray(x, dtype=np.float64)
        if arr.ndim == 1:
            arr = arr[None, :]
        if arr.shape[1] != self.n_vars:
            raise ValueError(f"Expected {self.n_vars} features, got {arr.shape[1]}")
        # MergedMvaEstimator.cc stores standardized features in float var[nvar]
        return ((arr - self.mean) / self.std).astype(np.float32)

    def predict_raw(self, x: np.ndarray) -> np.ndarray:
        """Return GBRForest::GetResponse(var) raw margin (sum of tree leaf weights)."""
        z = self.standardize(x)
        n = z.shape[0]
        raw = np.zeros(n, dtype=np.float64)
        for tree, bw in zip(self.trees, self.boost_weights):
            node = np.zeros(n, dtype=np.int32)
            ivar = tree.ivar
            cut = tree.cut
            left = tree.left
            right = tree.right
            res = tree.res
            while True:
                cur_ivar = ivar[node]
                active = cur_ivar >= 0
                if not np.any(active):
                    break
                act_idx = np.nonzero(active)[0]
                act_node = node[act_idx]
                vals = z[act_idx, cur_ivar[act_idx]]
                # xgboost2tmva.py maps xgboost's [var < cut] yes->l, no->r (cType=1)
                go_left = vals < cut[act_node]
                node[act_idx] = np.where(go_left, left[act_node], right[act_node])
            raw += bw * res[node]
        return raw

    def predict_score(self, x: np.ndarray) -> np.ndarray:
        """Return sigmoid(rawScore), identical to MergedMvaEstimator::computeMva."""
        raw = self.predict_raw(x)
        return 1.0 / (1.0 + np.exp(-np.clip(raw, -500.0, 500.0)))


def load_cms_models(
    era: str = "20UL16",
    data_dir: str | pathlib.Path = "external/ZprimeTo4l/MergedLepton/data",
) -> Tuple[MergedMvaModel, MergedMvaModel, Dict[str, float]]:
    """Load (two_track_model, single_track_model, working_points) for a Run 2 UL era."""
    if era not in WORKING_POINTS:
        raise ValueError(f"Unknown era {era!r}; expected one of {sorted(WORKING_POINTS)}")
    base = pathlib.Path(data_dir)
    two_trk = MergedMvaModel(
        base / f"HasTrk_EB_{era}.xml",
        base / f"HasTrk_EB_{era}.csv",
    )
    one_trk = MergedMvaModel(
        base / f"NoneEt2_EB_{era}.xml",
        base / f"NoneEt2_EB_{era}.csv",
    )
    return two_trk, one_trk, WORKING_POINTS[era]


def delta_phi(phi1: float, phi2: float) -> float:
    """Signed deltaPhi(phi1 - phi2) wrapped into (-pi, pi]."""
    d = phi1 - phi2
    while d > math.pi:
        d -= 2.0 * math.pi
    while d <= -math.pi:
        d += 2.0 * math.pi
    return d
