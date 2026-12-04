"""results/ and submissions/ -> _site/: IronLab figures, metrics tables and the page."""

import hashlib
import os
import shutil
import tarfile
import urllib.request
from html import escape

import numpy as np

from .check import SUBMISSIONS, columns, load
from .fetch import CACHE, ROOT
from .ironlab import Figure
from .process import CASES, RE
from .process import read as read_experiment

SITE = ROOT / "_site"
IRONLAB = "0.18.0"
IRONLAB_SHA256 = "5f7a9528471226bc8eacf8e142c46eb34c2fc2204411a64f50b150f68bf5414f"
GREYS = ("#000000", "#5a5a5a", "#8c8c8c")
DASHES = ("solid", "dashed", "dotted", "dash_dot", "dash_dot_dot", "long_dash")
STYLES = [(grey, dash) for grey in GREYS for dash in DASHES]  # one per model, in name order
WINDOW = (-5.0, 10.0)  # angles (deg) of the RMS differences: attached flow
PANELS = (  # x quantity, y quantity, axis labels, limits
    ("alpha_deg", "cl", r"$\alpha$ (deg)", "$C_l$", (-10, 20), (-0.6, 2.0)),
    ("alpha_deg", "cd", r"$\alpha$ (deg)", "$C_d$", (-10, 15), (0.0, 0.04)),
    ("ld", "cl", "$C_l/C_d$", "$C_l$", (-40, 180), (-0.6, 2.0)),
)


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    (SITE / "figures").mkdir(parents=True)
    experiment = read_experiment()
    submissions = sorted((load(path) for path in SUBMISSIONS.glob("*.json")), key=lambda s: s["model"])
    models = {s["model"]: columns(s) for s in submissions}
    if len(models) > len(STYLES):
        raise ValueError(f"{len(models)} models but {len(STYLES)} line styles: add a grey level")
    styles = dict(zip(models, STYLES))

    sections = []
    for case, name in CASES.items():
        figure(case, experiment, models, styles).save(SITE / "figures" / f"{case}.fig.json")
        sections.append(
            f'<h2 id="case-{case}">Case {case}: {name}</h2>\n'
            f'<ironlab-figure src="figures/{case}.fig.json" name="case-{case}" theme="light" '
            f'alt="Lift, drag and lift-to-drag ratio of case {case} ({name}) at three Reynolds numbers">'
            f"</ironlab-figure>\n{table(case, experiment, models)}"
        )

    page = (ROOT / "site" / "index.html").read_text()
    page = page.replace("<!-- cases -->", "\n".join(sections))
    page = page.replace("<!-- setups -->", setups(submissions))
    if repo := os.environ.get("GITHUB_REPOSITORY"):  # set in GitHub Actions
        page = page.replace("<!-- repo -->", f'Source: <a href="https://github.com/{repo}">{repo}</a>.')
    (SITE / "index.html").write_text(page)
    install_ironlab()
    print(f"built {SITE.relative_to(ROOT)}/")


def select(data: dict, case: int, re_: float) -> dict[str, np.ndarray]:
    """The rows of one polar, sorted by angle, with the lift-to-drag ratio added."""
    m = (data["case"] == case) & np.isclose(data["re"], re_, rtol=0.01)
    order = np.argsort(data["alpha_deg"][m], kind="stable")
    out = {k: v[m][order] for k, v in data.items()}
    out["ld"] = out["cl"] / out["cd"]
    return out


def figure(case: int, experiment: dict, models: dict, styles: dict) -> Figure:
    fig = Figure(rows=len(RE), cols=len(PANELS), width_mm=240, height_mm=62 * len(RE) + 24, legend_panel=True)
    # Every series of a model carries its name: the legend panel shows one entry per name, and a
    # click on the entry hides or shows all series with that name, in every axes.
    grid = []
    for row, re_ in enumerate(RE):
        grid.append([])
        for col, (xq, yq, xl, yl, xlim, ylim) in enumerate(PANELS):
            ax = fig.axes(row, col, title=f"$Re = {re_ / 1e6:.1f}$ million" if col == 0 else None,
                          xlabel=xl if row == len(RE) - 1 else None, ylabel=yl, legend="panel",
                          xlim=xlim, ylim=ylim)  # fmt: skip
            grid[-1].append(ax)
            e = select(experiment, case, re_)
            ok = np.isfinite(e[xq]) & np.isfinite(e[yq])
            ax.series(e[xq][ok], e[yq][ok], label="Measured (PLCT)", dash="none", marker="circle",
                      size=3.5, filled=False)  # fmt: skip
            for name, model in models.items():
                m = select(model, case, re_)
                if len(m["cl"]):
                    grey, dash = styles[name]
                    ax.series(m[xq], m[yq], label=name, color=grey, dash=dash, width=0.9)
    for col in range(len(PANELS)):
        fig.link("x", [grid[row][col] for row in range(len(RE))])
    return fig


def metrics(experiment: dict, model: dict, case: int, re_: float) -> tuple:
    """RMS differences in C_l and C_d from the measured points inside WINDOW that the model's
    angle range covers, and the maximum C_l/C_d relative to the measured maximum."""
    e, m = select(experiment, case, re_), select(model, case, re_)
    if len(m["cl"]) < 2:
        return None, None, None
    a = m["alpha_deg"]
    inside = (e["alpha_deg"] >= max(WINDOW[0], a[0])) & (e["alpha_deg"] <= min(WINDOW[1], a[-1]))
    out = []
    for q in ("cl", "cd"):
        ok = inside & np.isfinite(e[q])
        diff = np.interp(e["alpha_deg"][ok], a, m[q]) - e[q][ok]
        out.append(float(np.sqrt(np.mean(diff**2))) if ok.any() else None)
    ld_e = e["ld"][np.isfinite(e["ld"])]
    out.append(float(m["ld"].max() / ld_e.max() - 1) if len(ld_e) else None)
    return tuple(out)


def table(case: int, experiment: dict, models: dict) -> str:
    fmt = (lambda v: f"{v:.3f}", lambda v: f"{v * 1e4:.1f}", lambda v: f"{v * 100:+.0f} %")
    head1 = "".join(f'<th colspan="3">Re = {r / 1e6:.1f} million</th>' for r in RE)
    head2 = "<th>C<sub>l</sub></th><th>C<sub>d</sub> × 10<sup>4</sup></th><th>max C<sub>l</sub>/C<sub>d</sub></th>"
    rows = []
    for name, model in models.items():
        per_re = [metrics(experiment, model, case, r) for r in RE]
        if all(v is None for t in per_re for v in t):
            continue
        tds = "".join(f"<td>{'–' if v is None else f(v)}</td>" for t in per_re for v, f in zip(t, fmt))
        rows.append(f"<tr><td>{escape(name)}</td>{tds}</tr>")
    return (f'<table><tr><th rowspan="2">Model</th>{head1}</tr><tr>{head2 * len(RE)}</tr>'
            f"{''.join(rows)}</table>")  # fmt: skip


def setups(submissions: list[dict]) -> str:
    """Each model's code, models and setup, as submitted."""
    items = []
    for s in submissions:
        parts = []
        if c := s.get("code"):
            name = f'<a href="{escape(c["url"])}">{escape(c["name"])}</a>' if "url" in c else escape(c["name"])
            parts.append(f"{name} {escape(c['version'])}.")
        parts.append(f"Turbulence: {escape(s['turbulence'])}. Transition: {escape(s['transition'])}.")
        if r := s.get("roughness"):
            parts.append(f"Roughness: {escape(r)}")
        parts.append(escape(s["setup"]))
        if src := s.get("source"):
            doi = escape(src["doi"])
            parts.append(f'Data: <a href="https://doi.org/{doi}">doi:{doi}</a>, entry {escape(src["entry"])}.')
        if c := s.get("contact"):
            who = ", ".join(escape(c[k]) for k in ("name", "organisation") if k in c)
            if "email" in c:
                who += f' (<a href="mailto:{escape(c["email"])}">{escape(c["email"])}</a>)'
            parts.append(f"Contact: {who}.")
        items.append(f"<dt>{escape(s['model'])}</dt><dd>{' '.join(parts)}</dd>")
    return f"<dl>{''.join(items)}</dl>"


def install_ironlab() -> None:
    """Unpack the pinned IronLab web bundle into the site, downloading it once."""
    archive = CACHE / f"ironlab-web-{IRONLAB}.tar.gz"
    if not archive.exists():
        CACHE.mkdir(exist_ok=True)
        url = f"https://github.com/thclark/ironlab/releases/download/{IRONLAB}/{archive.name}"
        urllib.request.urlretrieve(url, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != IRONLAB_SHA256:
        archive.unlink()
        raise ValueError(f"{archive.name}: sha256 does not match")
    with tarfile.open(archive) as tar:
        tar.extractall(SITE / "ironlab", filter="data")
