"""Journal d'un joueur (27/12, LMU, BMW M4 GT3 au Paul Ricard, course multiclasse d'une heure)."""

from types import SimpleNamespace as V

import telemetry


def _v(tbl, lbl, laps, dist):
    return V(mTimeBehindLeader=tbl, mLapsBehindLeader=lbl, mTotalLaps=laps, mLapDist=dist)


def test_ecart_juste_quand_le_leader_double_une_seule_des_deux_voitures():
    lap, L = 130.0, 5800.0
    moi = _v(40.0, 0, 9, 2900.0)  # même tour que le leader général
    p2 = _v(47.0 - 130.0, 1, 9, 2900.0 - 7 / 130 * L)  # doublé par le leader : l'écart au leader repart de zéro
    g = telemetry.lmu_gap(moi, p2, lap, L)
    assert g is not None and abs(g - 7.0) < 0.5  # avant : rien (« il me faut un tour complet »)
    p2b = _v(47.0 + 130.0, 0, 9, 2900.0 - 7 / 130 * L)  # l'autre sens : avant « 137 secondes »
    assert abs(telemetry.lmu_gap(moi, p2b, lap, L) - 7.0) < 0.5
    normal = _v(47.0, 0, 9, 2900.0 - 7 / 130 * L)
    assert abs(telemetry.lmu_gap(moi, normal, lap, L) - 7.0) < 1e-6  # cas normal : la formule du jeu, précise
    tour = _v(40.0 + 3.0, 1, 8, 2900.0 - 3 / 130 * L)  # un tour et 3 s derrière : vraiment un tour d'écart
    assert abs(telemetry.lmu_gap(moi, tour, lap, L) - 133.0) < 1.0


def test_energie_5_pourcent(monkeypatch):
    import i18n
    import questions as q
    from strategy import Plan
    from telemetry import Snapshot

    i18n.set_lang("fr")
    vu = []
    monkeypatch.setattr(q, "AMOUNT_SET", lambda l, e: vu.append(e) or True)
    s = Snapshot()
    s.on_track, s.session, s.energy, s.fuel_capacity = True, "course", 0.5, 100.0
    r = q.answer("Règle le stand avec 5% d'énergie.", s, Plan())
    assert not vu and "déjà 50 %" in r and "rajoute 5 %" in r
    r = q.answer("Rajoute 5% d'énergie.", s, Plan())
    assert vu and abs(vu[-1] - 0.55) < 1e-6 and "55 %" in r
    vu.clear()
    q.answer("Mets l'énergie à 100 %.", s, Plan())
    assert vu == [1.0]


def test_questions_mal_comprises():
    import i18n
    import questions as q
    from strategy import Plan
    from telemetry import Snapshot

    i18n.set_lang("fr")
    s = Snapshot()
    s.on_track, s.session, s.time_left, s.last_lap, s.track_temp, s.air_temp = True, "course", 480, 130.0, 40.0, 25.0
    assert "piste 40" in q.answer("Temperature de pistes.", s, Plan())  # avant : les températures des pneus
    assert "8 minutes" in q.answer("Combien de temps de course ?", s, Plan())
    assert "pas compris" not in q.answer("Où sont mes concurrents ?", s, Plan()).lower()
    assert "pas encore de temps" not in q.answer("Quelle est ma régularité ?", s, Plan())


def test_briefing_arret_au_dernier_tour():
    import i18n
    import tactics
    from telemetry import Snapshot

    i18n.set_lang("fr")
    t = tactics.FuelBook.__new__(tactics.FuelBook)
    s = Snapshot()
    s.session, s.time_left, s.max_laps, s.game_phase = "course", 120.0, None, 3
    t.need = lambda s: {"laps": 28, "stop": True, "litres": 96, "cap": 95.0, "energy": None}
    t._mine = lambda s: {"race_min": 60, "fpl": 3.4, "avg": 130.0}
    t._stops = lambda s, n: (1, 28)
    t.weather = None
    out = t.briefing(s)
    assert "vers le tour 28" not in out and "sans s'arrêter" in out
