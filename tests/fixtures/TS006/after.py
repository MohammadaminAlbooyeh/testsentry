import pytest


def test_ratio():
    assert ratio() == pytest.approx(0.5, rel=0.1)
