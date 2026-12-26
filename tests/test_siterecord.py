"""Record de la catégorie sur le site Apex, dit à la radio (26/12)."""

import time
from types import SimpleNamespace

import pytest

import siteapex
import siterecord


def snap(session="essais", track="Circuit de la Sarthe", cls="Hypercar", model="Peugeot 9X8 2024"):
    return SimpleNamespace(session=session, track=track, car_class=cls, car_model=model, car="Peugeot TotalEnergies #93")


@pytest.fixture
def site(monkeypatch):
    calls = []
    top = {"ms": 205000, "pseudo": "Max"}

    def fake_call(method, path, body=None, token=None, timeout=10):
        calls.append(path)
        lignes = [{"pseudo": top["pseudo"], "temps_ms": top["ms"]}] if top["ms"] else []
        return 200, {"ok": True, "groupe": "Hypercar", "lignes": lignes}

    monkeypatch.setattr(siteapex, "_call", fake_call)
    monkeypatch.setattr(siteapex, "linked", lambda: True)
    monkeypatch.setattr(siteapex, "_load", lambda: {"pseudo": "lolotuner"})
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": True})
    siterecord._best.clear()
    yield SimpleNamespace(calls=calls, top=top)
    siterecord._best.clear()


def wait_read():
    for _ in range(100):
        if all(v.get("lu") for v in siterecord._best.values()) and siterecord._best:
            return
        time.sleep(0.01)


def test_cle_comme_le_classement():
    assert siterecord.cle(snap()) == ("lmu", "Circuit de la Sarthe", "Hypercar")
    # AC EVO : pas de catégorie, le groupe est la voiture
    assert siterecord.cle(snap(track="Monza (AC EVO)", cls="AC EVO", model="BMW M4 GT3")) == ("acevo", "Monza", "BMW M4 GT3")


def test_record_annonce_avec_le_pseudo_battu(site):
    assert siterecord.on_lap(snap(), 206.0) is None  # premier tour : le meilleur temps du site est lu en fond
    wait_read()
    assert site.calls and "groupe=Hypercar" in site.calls[0]
    assert siterecord.on_lap(snap(), 205.5) is None  # plus lent que le record du site
    msg = siterecord.on_lap(snap(), 204.8)
    assert msg and "Max" in msg
    assert siterecord.on_lap(snap(), 204.5) is None  # c'est maintenant toi le record : pas d'annonce en double


def test_silence_en_course_et_sans_partage(site, monkeypatch):
    siterecord.on_lap(snap(), 206.0)
    wait_read()
    assert siterecord.on_lap(snap(session="course"), 204.0) is None  # jamais en course
    siterecord._best.clear()
    monkeypatch.setattr(siteapex, "CFG", {"site_tours": False})
    assert siterecord.on_lap(snap(), 200.0) is None and not siterecord._best  # case décochée : rien, pas même une lecture


def test_ton_propre_record_et_classement_vide(site):
    site.top.update(pseudo="lolotuner")
    siterecord.on_lap(snap(), 206.0)
    wait_read()
    assert siterecord.on_lap(snap(), 204.0) is None  # tu bats ton propre record : le record perso est déjà dit
    siterecord._best.clear()
    site.top.update(ms=None)
    siterecord.on_lap(snap(), 206.0)
    wait_read()
    assert siterecord.on_lap(snap(), 204.0) is None  # personne sur le site : pas de « record » au premier chrono


def test_la_phrase_du_crochet_est_dite(tmp_path, monkeypatch):
    """laptimes dit la phrase rendue par un crochet de tour (ici : le record du site)."""
    import laptimes
    from telemetry import Snapshot

    monkeypatch.setattr(laptimes, "RECORDS", tmp_path / "records.json")
    monkeypatch.setattr(laptimes, "TRACES", tmp_path / "traces")
    monkeypatch.setattr(laptimes, "LAP_HOOKS", [lambda s, lap, sec: "Record du site Apex dans ta catégorie !"])
    monkeypatch.setattr(laptimes, "RECORD_HOOKS", [])
    lt = laptimes.LapTimes()
    s = Snapshot()
    s.track, s.car, s.car_model, s.car_class, s.session = "Fuji Speedway", "Peugeot #93", "Peugeot 9x8", "Hyper", "essais"
    s.laps_done, s.last_lap, s.sectors = 3, 97.12, [35.2, 26.5, 35.42]
    lt._mixed = False
    said = []
    lt._lap_done(s, lambda _k, msg, **k: said.append(msg))
    assert "Record du site Apex dans ta catégorie !" in said
