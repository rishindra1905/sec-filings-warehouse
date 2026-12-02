import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def submissions() -> dict:
    return json.loads((FIXTURES / "submissions" / "CIK0000900001.json").read_text())


@pytest.fixture
def company_facts() -> dict:
    return json.loads((FIXTURES / "companyfacts" / "CIK0000900003.json").read_text())
