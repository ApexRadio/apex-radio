"""Assetto Corsa 1 telemetry conversion helpers."""

from ac1 import _lvl, _pct, _session, _tyre_opt, _wear


def test_ac1_percent_and_level_normalization():
    assert _pct(50) == 0.5
    assert _pct(0.5) == 0.5
    assert _pct(-2) == 0
    assert _pct(120) == 1
    assert _lvl(0) == 0
    assert _lvl(40) == 1
    assert _lvl(80) == 2


def test_ac1_session_mapping():
    assert _session(2) == ("course", 10)
    assert _session(1) == ("qualif", 5)
    assert _session(-1)[0] == "essais"


def test_ac1_tyre_temperature_targets():
    assert _tyre_opt("Street", False) == 75
    assert _tyre_opt("Slick", False) == 85
    assert _tyre_opt("Slick", True) == 60


def test_ac1_tyre_wear_is_bounded_and_monotonic():
    fresh = _wear(100)
    worn = _wear(80)
    assert fresh == 1
    assert 0 <= worn < fresh
    assert _wear(-10) >= 0
    assert _wear(150) <= 1
