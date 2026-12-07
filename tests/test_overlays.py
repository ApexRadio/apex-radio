"""Overlays en jeu (étape 1) : réglages, phrase radio affichée, données des petites pages."""

from types import SimpleNamespace as NS

import overlays


def test_reglages_bornes():
    c = overlays.clean({"radio": 1, "scale": 9, "alpha": 0.1, "hold": -3, "pos": {"delta": [10, "20"], "x": [1, 2]}})
    assert c["radio"] is True and c["delta"] is False
    assert c["scale"] == 1.6 and c["alpha"] == 0.4 and c["hold"] == 0
    assert c["pos"] == {"delta": [10, 20]}


def test_derniere_phrase():
    radio = [
        {"text": "Toi : essence ?", "me": True, "w": 100.0},
        {"text": "Arrêt dans 3 tours.", "urgent": False, "w": 98.0},
    ]
    r = overlays.last_radio(radio, 100.0, 10)
    assert r == {"text": "Arrêt dans 3 tours.", "urgent": False, "age": 2}
    assert overlays.last_radio(radio, 200.0, 10) is None  # trop vieille
    assert overlays.last_radio(radio, 200.0, 0)["text"] == "Arrêt dans 3 tours."  # « toujours »
    assert overlays.last_radio([], 1.0, 10) is None


def test_donnees():
    snap = NS(on_track=True, lap_time=61.2, best_lap=92.6, last_lap=93.1)
    d = overlays.data(snap, {"delta": -0.21, "delta_ref": "best"}, [], overlays.DEFAULT, now=5.0)
    assert d["delta"] == -0.21 and d["cur"] == 61.2 and d["best"] == 92.6 and d["radio"] is None
