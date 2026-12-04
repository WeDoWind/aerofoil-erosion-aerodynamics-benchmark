# Aerofoil erosion aerodynamics benchmark

Lift and drag of the FFA-W3-211 aerofoil, clean and with sandpaper on the leading edge: wind tunnel
measurements against the submitted models.

**[See the live page →](https://wedowind.github.io/aerofoil-erosion-aerodynamics-benchmark/)**

## About the data

The raw data are the LERCat Benchmark Data on DTU Data
([doi:10.11583/DTU.35117467.v1](https://doi.org/10.11583/DTU.35117467.v1), CC BY 4.0), published
with the benchmark paper of Meyer Forsting et al. (2026),
[doi:10.1088/1742-6596/3224/4/042037](https://doi.org/10.1088/1742-6596/3224/4/042037). They hold
the Poul la Cour Wind Tunnel (PLCT) polars and the 2D polars of every participant of the IEA Wind
Task 46 benchmark, at Reynolds numbers of 3.0, 4.5 and 6.0 million. This repository keeps the four
cases with measurements:

| Case | Surface |
| --- | --- |
| 211 | clean, free transition |
| 212 | clean, tripped |
| 221 | P40 sandpaper |
| 222 | P400 sandpaper |

The participants' polars are submissions like any other, for the cases the paper plots for them.
Their files give the set-up the paper reports and a `source` entry, from which `bench process`
writes their data. The dataset also holds the resolved-erosion cases 231, 232 and 234 (3D scans of
eroded leading edges), which have no measurements. They are not on the page yet.

The raw file is a Python pickle. Loading a pickle can run code, so `bench/process.py` reads it
with an unpickler that builds numpy arrays only and refuses everything else.

## Run it locally

```sh
uv run bench check
uv run bench site
uv run python -m http.server -d _site   # then open http://localhost:8000
uv run bench process                    # only after changing the processing; downloads the raw data
```

Nothing leaves your machine, so this is also how to compare a model in private.

## Add your model

Add `submissions/<model>.json` as described in `submission.schema.json`: a name, the code and
version if any, optionally a contact (a person, or a group or organisation), the turbulence and
transition models, the roughness model and its input if you
submit case 221 or 222, the rest of the set-up, and one row of `case`, `re`, `alpha_deg`, `cl` and
`cd` per point. Then open a pull request and go through its short checklist. See
`submissions/ost-openfoam-sst.json` for an example.

The page compares each model with the measured points between −5° and 10° (RMS difference in lift
and in drag) and compares the maximum lift-to-drag ratios.

To see it on your fork's own site first, enable the workflows in the fork's Actions tab, and set
Settings → Pages → Source to "GitHub Actions".

## Licences

The measured data in `results/` and the data of the submissions with a `source` are taken from the
LERCat Benchmark Data (CC BY 4.0; cite the dataset and the paper above). The site build downloads
IronLab (AGPL-3.0) as a pinned release and checks its checksum.
