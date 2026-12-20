"""20/12 (un pilote) : chute d'images/s à chaque phrase. Le calcul de la voix doit rester sur peu de cœurs."""

import pytest

import voice


def test_reglages_legers():
    pytest.importorskip("onnxruntime")
    so = voice.light_options()
    assert so.intra_op_num_threads == 2 and so.inter_op_num_threads == 1
    assert so.get_session_config_entry("session.intra_op.allow_spinning") == "0"
