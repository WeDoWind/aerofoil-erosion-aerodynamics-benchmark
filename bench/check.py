"""Check every submission against submission.schema.json."""

import json
import os
import sys
from pathlib import Path

import numpy as np
from jsonschema import Draft202012Validator

from .fetch import ROOT

SUBMISSIONS = ROOT / "submissions"
SCHEMA = ROOT / "submission.schema.json"
SHOWN = 5  # problems reported per file


def load(path: Path) -> dict:
    """A submission as parsed JSON. NaN and Infinity are refused: they are not JSON."""

    def refuse(constant: str):
        raise ValueError(f"{constant} is not a JSON number")

    return json.loads(path.read_text(), parse_constant=refuse)


def columns(submission: dict) -> dict[str, np.ndarray]:
    """The rows of a submission's data as columns of floats."""
    rows = submission["data"]
    return {key: np.array([row[key] for row in rows], dtype=float) for key in rows[0]}


def problems(path: Path, validator: Draft202012Validator) -> list[str]:
    try:
        submission = load(path)
    except ValueError as e:
        return [f"not valid JSON: {e}"]
    found = [f"{e.json_path}: {e.message}" for e in validator.iter_errors(submission)]
    if not found:
        keys = [(row["case"], row["re"], row["alpha_deg"]) for row in submission["data"]]
        if len(set(keys)) != len(keys):
            found.append("repeated (case, re, alpha_deg) rows")
    if len(found) > SHOWN:
        found[SHOWN:] = [f"and {len(found) - SHOWN} more"]
    return found


def main() -> None:
    schema = json.loads(SCHEMA.read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    failed, models = False, {}
    for path in sorted(SUBMISSIONS.glob("*.json")):
        found = problems(path, validator)
        if not found and (model := load(path)["model"]) in models:
            found = [f'model "{model}" is already the name in {models[model]}']
        elif not found:
            models[model] = path.name
        print(f"{path.name}: {'; '.join(found) or 'ok'}")
        if found and os.environ.get("GITHUB_ACTIONS"):  # annotate the pull request
            print(f"::error file={path.relative_to(ROOT)}::{'; '.join(found)}")
        failed |= bool(found)
    if failed:
        sys.exit(1)
