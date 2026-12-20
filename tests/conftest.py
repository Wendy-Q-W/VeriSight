import copy
import json
from pathlib import Path
import pytest
from verisight.compiler import build, parse

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/product-label-review"


@pytest.fixture
def example():
    return EXAMPLE


@pytest.fixture
def task(example):
    return json.loads((example / "task.json").read_text())


@pytest.fixture
def policy(example):
    return parse((example / "rules/rules.yaml").read_bytes()).model_dump(mode="json")


@pytest.fixture
def artifact(tmp_path, example):
    root = tmp_path / "artifacts"
    value = build((example / "rules/rules.yaml").read_bytes(), root)
    return root, value


@pytest.fixture
def change():
    return copy.deepcopy
