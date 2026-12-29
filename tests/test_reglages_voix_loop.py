"""29/12 : dans loop(), une variable locale « L » cachait la fonction L() : chaque réglage à la voix plantait
(TypeError: 'dict' object is not callable, vu chez Laurent sur « mets le spotter à la voix »)."""

import app
import reglagesvoix


def test_loop_ne_cache_pas_L():
    code = app.loop.__code__
    assert "L" not in code.co_varnames + code.co_cellvars


def test_spotter_a_la_voie():
    # Whisper écrit souvent « voie » pour « voix »
    assert reglagesvoix.parse("mets le spotter a la voie") == ("spotter_son", "voix")
    assert reglagesvoix.parse("mets le spotter a la voix") == ("spotter_son", "voix")
    assert reglagesvoix.parse("spotter en bips") == ("spotter_son", "bips")
