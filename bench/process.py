"""Raw data -> results/experiment.csv, and the data of the submissions published with it.

Source: LERCat Benchmark Data, IEA Wind Task 46 aerodynamic benchmark on the FFA-W3-211 aerofoil
with leading-edge roughness (data.yaml). One Python pickle holds
bench[participant]["Re<re>"][case]["aero_data"] with the arrays aoa, cl, cd, cm.

results/experiment.csv
    The Poul la Cour Wind Tunnel measurements (entry "DTU-PLCT"). A drag of 0 marks an angle
    without a wake-rake value; it is written as nan.
submissions/*.json with a "source" of this DOI
    The participants' polars, rewritten from the entry and for the cases that the file names.

Only the four cases with measurements are used: 211 clean with free transition, 212 clean and
tripped, 221 P40 sandpaper, 222 P400 sandpaper, each at Re = 3.0, 4.5 and 6.0 million.
"""

import json
import pickle

import numpy as np

from .check import SUBMISSIONS
from .fetch import ROOT, fetch

RAW = "LERCat_benchmark_all_data_24-03-2026.pkl"
DOI = "10.11583/DTU.35117467.v1"
OUT = ROOT / "results" / "experiment.csv"
CASES = {
    211: "clean, free transition",
    212: "clean, tripped",
    221: "P40 sandpaper",
    222: "P400 sandpaper",
}
RE = (3.0e6, 4.5e6, 6.0e6)
MEASURED = "DTU-PLCT"


class NumpyOnly(pickle.Unpickler):
    """Unpickler that builds numpy arrays and plain containers, and refuses anything else.

    A pickle can run arbitrary code when it is loaded; this one needs only these five names.
    """

    ALLOW = frozenset({
        ("numpy", "dtype"),
        ("numpy", "ndarray"),
        ("numpy._core.multiarray", "_reconstruct"),
        ("numpy._core.multiarray", "scalar"),
        ("numpy._core.numeric", "_frombuffer"),
    })  # fmt: skip

    def find_class(self, module, name):
        if (module, name) not in self.ALLOW:
            raise pickle.UnpicklingError(f"refusing {module}.{name} in {RAW}")
        return super().find_class(module, name)


def polar(bench: dict, entry: str, re_: float, case: int) -> np.ndarray:
    """Rows (alpha, cl, cd) sorted by angle; empty if the entry has no such polar."""
    d = bench.get(entry, {}).get(f"Re{re_ / 1e6:.2f}e6", {}).get(str(case))
    if d is None:
        return np.empty((0, 3))
    a = d["aero_data"]
    rows = np.column_stack([np.asarray(a[k], dtype=float) for k in ("aoa", "cl", "cd")]).reshape(-1, 3)
    rows[rows[:, 2] <= 0, 2] = np.nan  # no drag value
    return rows[np.argsort(rows[:, 0], kind="stable")]


def dump(submission: dict) -> str:
    """A submission as JSON, one data row per line."""
    head = json.dumps({k: v for k, v in submission.items() if k != "data"}, indent=2, ensure_ascii=False)
    rows = ",\n".join(f"    {json.dumps(row)}" for row in submission["data"])
    return f'{head[:-2]},\n  "data": [\n{rows}\n  ]\n}}\n'


def main() -> None:
    with fetch(RAW).open("rb") as f:
        bench = NumpyOnly(f).load()

    lines = ["case,re,alpha_deg,cl,cd"]
    for case in CASES:
        for re_ in RE:
            lines += [f"{case},{re_ / 1e6:.1f}e6,{a:.3f},{cl:.5f},{cd:.6f}"
                      for a, cl, cd in polar(bench, MEASURED, re_, case)]  # fmt: skip
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(lines) - 1} points")

    for path in sorted(SUBMISSIONS.glob("*.json")):
        submission = json.loads(path.read_text())
        source = submission.get("source")
        if not source or source["doi"] != DOI:
            continue
        submission["data"] = [
            {"case": case, "re": re_, "alpha_deg": round(a, 3), "cl": round(cl, 5), "cd": round(cd, 6)}
            for case in source["cases"]
            for re_ in RE
            for a, cl, cd in polar(bench, source["entry"], re_, case)
            if np.isfinite([a, cl, cd]).all() and cd > 0
        ]
        path.write_text(dump(submission))
        print(f"wrote {path.relative_to(ROOT)}: {len(submission['data'])} points")


def read() -> dict[str, np.ndarray]:
    """results/experiment.csv as columns of floats."""
    names = OUT.open().readline().strip().split(",")
    return dict(zip(names, np.loadtxt(OUT, delimiter=",", skiprows=1, ndmin=2).T))
