"""Download the raw files listed in data.yaml from DTU Data (figshare), once, and check their md5.

DTU Data (data.dtu.dk) runs on figshare, so the public figshare API lists the files of a pinned
version: https://api.figshare.com/v2/articles/<id>/versions/<n>. The id and the version come
from the version DOI, e.g. 10.11583/DTU.35117467.v1. A version may hold two files of the same
name; the md5 in data.yaml picks the right one.
"""

import hashlib
import json
import re
import shutil
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
API = "https://api.figshare.com/v2"
TIMEOUT = 60  # s without a response or without data before a request fails


def figshare_version(doi: str) -> tuple[int, int]:
    """Article id and version of a figshare version DOI."""
    m = re.search(r"\.(\d+)\.v(\d+)$", doi)
    if not m:
        raise ValueError(f"{doi} is not a figshare version DOI (…<id>.v<n>)")
    return int(m[1]), int(m[2])


def download_url(doi: str, name: str, md5: str) -> str:
    article, version = figshare_version(doi)
    with urllib.request.urlopen(f"{API}/articles/{article}/versions/{version}", timeout=TIMEOUT) as r:
        files = json.load(r)["files"]
    for f in files:
        if f["name"] == name and md5 in (f.get("computed_md5"), f.get("supplied_md5")):
            return f["download_url"]
    raise KeyError(f"{name} with md5 {md5} is not in {doi}")


def fetch(name: str) -> Path:
    """Local path of a raw file listed in data.yaml, downloaded on first use."""
    for dataset in yaml.safe_load((ROOT / "data.yaml").read_text()).values():
        if name in dataset["files"]:
            break
    else:
        raise KeyError(f"{name} is not listed in data.yaml")
    md5 = dataset["files"][name]
    path = CACHE / md5 / name
    if path.exists():
        return path

    url = download_url(dataset["doi"], name, md5)
    print(f"downloading {url} ({name})")
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(name + ".part")
    with urllib.request.urlopen(url, timeout=TIMEOUT) as r, part.open("wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    with part.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != md5:
            part.unlink()
            raise ValueError(f"{name}: md5 does not match data.yaml")
    part.rename(path)
    return path
