"""Petits correctifs d'avant 1.5.4 (journal Indianapolis 08/12)."""

import time

import alerts
import evenements
from i18n import set_lang


def setup_function():
    set_lang("fr")
    alerts.RACE.update(start=None, t0=None)


def test_finish_line_follows_the_race():
    alerts.RACE.update(start=13, t0=time.monotonic())
    assert "3 places de gagnées" in alerts.finish_line(10)
    assert "meilleure course" in alerts.finish_line(16)
    assert "Victoire" in alerts.finish_line(1)
    alerts.RACE.update(start=13, t0=time.monotonic())
    evenements.noter("tete_a_queue")
    evenements.noter("sortie_piste")
    assert "compliquée" in alerts.finish_line(16)


def test_finish_line_without_grid():
    alerts.RACE.update(start=0, t0=None)
    assert alerts.finish_line(5) == "Drapeau à damier ! Tu finis P5. Bien joué."


def test_alone_in_class_no_sentence():
    assert alerts.car_sentence("Innovative", "Hendrick Motorsport 2023 #24:LM", alone=True) == ""


def test_overlay_tyres_no_minus_273():
    from types import SimpleNamespace

    import overlays

    t = overlays.tyres(SimpleNamespace(tyre_temp=[-273.15] * 4, tyre_zones=[[-273.15] * 3] * 4))
    assert t["temp"] == [0, 0, 0, 0] and t["zones"][0] == [0, 0, 0]
