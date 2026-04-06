import os
import sys

# Set dummy API keys BEFORE any backend imports (config.py reads env at import time)
os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")
os.environ.setdefault("POE_API_KEY", "test-poe-key")

# Make backend/ importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from db import Base


@pytest.fixture
def test_image(tmp_path):
    """Create a 100x100 red PNG for use in tests."""
    img = Image.new("RGB", (100, 100), color=(200, 50, 50))
    path = tmp_path / "test.png"
    img.save(str(path))
    return str(path)


@pytest.fixture
def test_mask(tmp_path):
    """Create a 100x100 white PNG mask for use in tests."""
    img = Image.new("RGB", (100, 100), color=(255, 255, 255))
    path = tmp_path / "mask.png"
    img.save(str(path))
    return str(path)
