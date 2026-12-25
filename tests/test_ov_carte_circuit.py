"""L'overlay « carte » doit savoir quand le circuit change (signalé par Laurent le 25/12 : il restait sur l'ancien)."""

import threading
from types import SimpleNamespace

import app
import trackmap


def _state(mp):
    return SimpleNamespace(lock=threading.Lock(), payload=b"{}", ov=None, map=mp)


def test_ov_donne_circuit_et_version_de_carte():
    mp = trackmap.TrackMap()
    mp._load("Le Mans")
    d1 = app.ov_data(_state(mp))
    assert d1["mapt"] == "Le Mans"
    mp._load("Spa")
    d2 = app.ov_data(_state(mp))
    assert d2["mapt"] == "Spa" and d2["mapv"] != d1["mapv"]


def test_ov_sans_carte():
    d = app.ov_data(SimpleNamespace(lock=threading.Lock(), payload=b"{}", ov=None))
    assert "mapt" not in d


def test_page_overlay_recharge_le_trace():
    html = open("ui/ov.html", encoding="utf-8").read()
    assert "d.mapt !== mapTrk" in html and "d.mapv !== mapVer" in html
