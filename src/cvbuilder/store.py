"""Find the data directory and load YAML files into validated models."""

import os
from pathlib import Path

import yaml

from cvbuilder.models import FactBase
from cvbuilder.spec import CvSpec

PERSONAL_DIR = Path("personal")
EXAMPLES_DIR = Path("examples")


def data_dir() -> Path:
    """Where the data lives: $CV_DATA_DIR, else personal/ if it has a fact base, else examples/."""
    if env_dir := os.environ.get("CV_DATA_DIR"):
        return Path(env_dir)
    if (PERSONAL_DIR / "facts.yaml").exists():
        return PERSONAL_DIR
    return EXAMPLES_DIR


def read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_facts(path: Path | None = None) -> FactBase:
    return FactBase.model_validate(read_yaml(path or data_dir() / "facts.yaml"))


def load_spec(path: Path) -> CvSpec:
    return CvSpec.model_validate(read_yaml(path))


def output_path(spec_path: Path, folder: Path) -> Path:
    """Where the PDF goes. `applications/acme/cv.yaml` becomes `acme.pdf`, not one more `cv.pdf`."""
    name = spec_path.stem
    if name.split(".")[0] == "cv":
        name = spec_path.resolve().parent.name + name.removeprefix("cv")
    return folder / "output" / f"{name}.pdf"


def data_dir_of(spec_path: Path) -> Path:
    """The folder with the fact base a spec belongs to: the nearest parent with facts.yaml."""
    for parent in spec_path.resolve().parents:
        if (parent / "facts.yaml").exists():
            return parent
    raise FileNotFoundError(f"no facts.yaml found in the folders above {spec_path}")
