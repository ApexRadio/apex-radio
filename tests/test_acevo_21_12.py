"""Essai AC EVO du 21/12 (Brands Hatch Indy) : « Tour invalidé » sur la grille, « combien de toi ? » pas compris."""

from types import SimpleNamespace

import i18n
import laptimes
import questions
from questions import Plan
from telemetry import Snapshot


def _lt():
    lt = laptimes.LapTimes.__new__(laptimes.LapTimes)
    lt._invalid = False
    lt._told = False
    lt._lap_t0 = -100.0
    lt._tl_t = -1e9
    lt.beh = None
    return lt


def _snap(phase):
    return SimpleNamespace(lap_invalid=True, in_pits=False, session="course", game_phase=phase, tl_steps=0, cars=[])


def test_pas_de_tour_invalide_avant_le_feu_vert():
    said = []
    _lt()._now_invalid(_snap(4), lambda *a, **k: said.append(a))
    assert said == []


def test_tour_invalide_apres_le_feu_vert():
    said = []
    _lt()._now_invalid(_snap(5), lambda *a, **k: said.append(a))
    assert said


def test_combien_de_toi_compris_comme_les_tours():
    i18n.set_lang("fr")
    s = Snapshot()
    s.connected, s.on_track, s.session = True, True, "course"
    s.max_laps, s.laps_done = 4, 1
    assert "3 tours" in questions.answer("Combien de toi ?", s, Plan())
