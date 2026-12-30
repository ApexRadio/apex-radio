"""30/12 : après « Setup mis à jour », l'ingé dit en une phrase ce qu'il a changé."""

import i18n
from setups import changes_said


def _fr(monkeypatch):
    monkeypatch.setattr(i18n, "LANG", "fr", raising=False)


def test_rien_a_dire():
    assert changes_said([]) == ""
    assert changes_said([{"label": ""}]) == ""


def test_un_et_deux_reglages(monkeypatch):
    _fr(monkeypatch)
    assert changes_said([{"label": "Barre antiroulis avant"}]) == "Changé : barre antiroulis avant."
    deux = changes_said([{"label": "Répartition de freinage"}, {"label": "ABS"}])
    assert deux == "Changé : répartition de freinage et ABS."


def test_plusieurs_reglages_on_compte(monkeypatch):
    _fr(monkeypatch)
    ch = [{"label": n} for n in ("Répartition de freinage", "Contrôle de traction", "TC Cut", "TC Slip")]
    assert changes_said(ch) == "Changé : répartition de freinage, contrôle de traction et 2 autres réglages."
    assert changes_said(ch[:3]).endswith("et un autre réglage.")


def test_doublons_ignores(monkeypatch):
    _fr(monkeypatch)
    assert changes_said([{"label": "ABS"}, {"label": "ABS"}]) == "Changé : ABS."
